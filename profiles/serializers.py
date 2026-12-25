from django.utils import timezone
from rest_framework import serializers

from .images import InvalidImage, process_photo
from .models import MAX_AGE, MAX_INTERESTS, MIN_AGE, Interest, Photo, Profile, calculate_age


class InterestSerializer(serializers.ModelSerializer):
    class Meta:
        model = Interest
        fields = ["id", "name", "emoji"]


class PhotoSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(read_only=True)  # full URL to the processed photo

    class Meta:
        model = Photo
        fields = ["id", "image", "position", "created_at"]


class PhotoUploadSerializer(serializers.Serializer):
    image = serializers.FileField()

    def validate_image(self, file):
        try:
            return process_photo(file)
        except InvalidImage as exc:
            raise serializers.ValidationError(str(exc))


class PhotoReorderSerializer(serializers.Serializer):
    order = serializers.ListField(child=serializers.UUIDField(), allow_empty=False)


class ProfileSerializer(serializers.ModelSerializer):
    age = serializers.IntegerField(read_only=True)
    is_complete = serializers.BooleanField(read_only=True)
    # Send interests by name: ["Travel", "Cooking"]
    interests = serializers.SlugRelatedField(
        many=True, slug_field="name", queryset=Interest.objects.all(), required=False
    )
    photos = serializers.SerializerMethodField()
    phone = serializers.CharField(source="user.phone", read_only=True)

    class Meta:
        model = Profile
        fields = [
            # basics
            "first_name", "date_of_birth", "age", "gender", "show_gender", "interested_in", "looking_for",
            # about
            "bio", "job_title", "company", "education", "school", "height_cm", "interests",
            # lifestyle
            "drinking", "smoking", "workout", "kids",
            # location (set through /api/profile/me/location/)
            "city", "latitude", "longitude", "location_updated_at",
            # preferences
            "pref_min_age", "pref_max_age", "pref_max_distance_km",
            # read-only
            "phone", "photos", "is_complete", "created_at", "updated_at",
        ]
        read_only_fields = ["latitude", "longitude", "location_updated_at", "created_at", "updated_at"]

    def get_photos(self, profile):
        photos = profile.user.photos.all()
        return PhotoSerializer(photos, many=True, context=self.context).data

    # --- field checks --------------------------------------------------
    def validate_first_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("First name is required.")
        return value

    def validate_date_of_birth(self, value):
        if self.instance is not None and value != self.instance.date_of_birth:
            raise serializers.ValidationError("Date of birth can't be changed. Contact support if it's wrong.")
        if value > timezone.localdate():
            raise serializers.ValidationError("Date of birth can't be in the future.")
        age = calculate_age(value)
        if age < MIN_AGE:
            raise serializers.ValidationError(f"You must be at least {MIN_AGE} to use Kindle.")
        if age > MAX_AGE:
            raise serializers.ValidationError("Enter a valid date of birth.")
        return value

    def validate_interests(self, value):
        if len(value) > MAX_INTERESTS:
            raise serializers.ValidationError(f"Choose up to {MAX_INTERESTS} interests.")
        return value

    # --- checks across fields ------------------------------------------
    def validate(self, attrs):
        min_age = attrs.get("pref_min_age", getattr(self.instance, "pref_min_age", MIN_AGE))
        max_age = attrs.get("pref_max_age", getattr(self.instance, "pref_max_age", 40))
        if min_age > max_age:
            raise serializers.ValidationError({"pref_max_age": "Maximum age must be at least the minimum age."})
        return attrs


class LocationSerializer(serializers.Serializer):
    """What the app sends from the phone's GPS."""

    latitude = serializers.FloatField(min_value=-90, max_value=90)
    longitude = serializers.FloatField(min_value=-180, max_value=180)
    city = serializers.CharField(max_length=100, required=False, allow_blank=True)


class PublicProfileSerializer(serializers.ModelSerializer):
    """
    What OTHER users see. No date of birth, phone, email or coordinates:
    only age and a rounded distance.
    """

    age = serializers.IntegerField(read_only=True)
    interests = serializers.SlugRelatedField(many=True, slug_field="name", read_only=True)
    photos = serializers.SerializerMethodField()
    distance_km = serializers.SerializerMethodField()
    gender = serializers.SerializerMethodField()
    id = serializers.UUIDField(source="user_id", read_only=True)

    class Meta:
        model = Profile
        fields = [
            "id", "first_name", "age", "gender", "looking_for", "bio", "job_title", "company",
            "education", "school", "height_cm", "interests", "drinking", "smoking", "workout", "kids",
            "city", "distance_km", "photos",
        ]

    def get_photos(self, profile):
        return PhotoSerializer(profile.user.photos.all(), many=True, context=self.context).data

    def get_distance_km(self, profile):
        from .geo import friendly_distance

        distance = getattr(profile, "distance", None)
        return friendly_distance(distance) if distance is not None else None

    def get_gender(self, profile):
        return profile.gender if profile.show_gender else None
