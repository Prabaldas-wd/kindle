from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from profiles.images import InvalidImage, process_photo
from profiles.models import MAX_INTERESTS, MIN_AGE, Interest, Photo, Profile, calculate_age

from .models import User


class UserSerializers(serializers.ModelSerializer):
    """What the API returns about a user. Never includes the password."""

    class Meta:
        model = User
        fields = ["id", "email", "email_verified", "phone", "phone_verified", "date_joined"]
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    """Creates the account AND the dating profile in one request (photo optional)."""

    # --- account (saved on User) ---
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    # --- profile (saved on Profile) ---
    first_name = serializers.CharField(max_length=50)
    date_of_birth = serializers.DateField()
    gender = serializers.ChoiceField(choices=Profile.Gender.choices)
    interested_in = serializers.ChoiceField(choices=Profile.InterestedIn.choices)
    looking_for = serializers.ChoiceField(choices=Profile.LookingFor.choices)
    occupation = serializers.CharField(max_length=80, required=False, allow_blank=True)
    # hobbies + interests together, by name: ["Travel", "Cricket"]
    interests = serializers.ListField(
        child=serializers.CharField(max_length=50), required=False, max_length=MAX_INTERESTS
    )
    profile_photo = serializers.ImageField(required=False, allow_null=True)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_first_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("First name is required.")
        return value

    def validate_date_of_birth(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Date of birth can't be in the future.")
        if calculate_age(value) < MIN_AGE:
            raise serializers.ValidationError(f"You must be at least {MIN_AGE} to use Kindle.")
        return value

    def validate_interests(self, names):
        found = list(Interest.objects.filter(name__in=names))
        unknown = set(names) - {i.name for i in found}
        if unknown:
            raise serializers.ValidationError(f"Unknown interests: {', '.join(sorted(unknown))}")
        return found  # Interest objects, ready to save

    def validate_profile_photo(self, file):
        if file is None:
            return None
        try:
            file.seek(0)
            return process_photo(file)  # rotate, resize, strip GPS data
        except InvalidImage as exc:
            raise serializers.ValidationError(str(exc))

    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs["password"], user=User(email=attrs["email"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        interests = validated_data.pop("interests", [])
        photo = validated_data.pop("profile_photo", None)
        email = validated_data.pop("email")
        password = validated_data.pop("password")
        occupation = validated_data.pop("occupation", "")

        with transaction.atomic():  # all saved together, or nothing is
            user = User.objects.create_user(email=email, password=password)
            profile = Profile.objects.create(user=user, job_title=occupation, **validated_data)
            profile.interests.set(interests)
            if photo:
                Photo.objects.create(user=user, image=photo, position=0)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            username=attrs["email"].strip().lower(),  # "username" = USERNAME_FIELD, i.e. email
            password=attrs["password"],
        )
        # Same message for "no such email" and "wrong password", so nobody can
        # use the login form to find out who has an account.
        if user is None:
            raise serializers.ValidationError("Incorrect email or password.", code="invalid_credentials")
        attrs["user"] = user
        return attrs


class LogoutSerializers(serializers.Serializer):
    refresh = serializers.CharField()