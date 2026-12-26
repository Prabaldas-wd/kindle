from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny

from matches.models import Swipe

from .geo import bounding_box, distance_km_expression, round_coordinate
from .models import MAX_INTERESTS, MAX_PHOTOS, MIN_PHOTOS, Interest, Photo, Profile, calculate_age
from .serializers import (
    InterestSerializer,
    LocationSerializer,
    PublicProfileSerializer,
    PhotoReorderSerializer,
    PhotoSerializer,
    PhotoUploadSerializer,
    ProfileSerializer,
)


def choices(text_choices):
    return [{"value": value, "label": label} for value, label in text_choices.choices]


class ProfileOptionsView(APIView):
    """GET /api/profile/options/ - every dropdown option, so the app never hard-codes them."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "gender": choices(Profile.Gender),
                "interested_in": choices(Profile.InterestedIn),
                "looking_for": choices(Profile.LookingFor),
                "education": choices(Profile.Education),
                "drinking": choices(Profile.Frequency),
                "smoking": choices(Profile.Frequency),
                "workout": choices(Profile.Frequency),
                "kids": choices(Profile.Kids),
                "interests": InterestSerializer(Interest.objects.all(), many=True).data,
                "limits": {"max_interests": MAX_INTERESTS, "min_photos": MIN_PHOTOS, "max_photos": MAX_PHOTOS},
            }
        )


class MyProfileView(APIView):
    """
    GET   /api/profile/me/  -> my profile (404 until created)
    POST  /api/profile/me/  -> create it once (basics required, 18+ checked)
    PATCH /api/profile/me/  -> change any fields except date of birth
    """
    print("In profile view")

    def get(self, request):
        profile = Profile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Profile not created yet."}, status=status.HTTP_404_NOT_FOUND)
        return Response(ProfileSerializer(profile, context={"request": request}).data)

    def post(self, request):
        if Profile.objects.filter(user=request.user).exists():
            return Response({"detail": "Profile already exists. Use PATCH."}, status=status.HTTP_409_CONFLICT)
        serializer = ProfileSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        profile = serializer.save(user=request.user)
        return Response(ProfileSerializer(profile, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def patch(self, request):
        profile = Profile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Profile not created yet."}, status=status.HTTP_404_NOT_FOUND)
        serializer = ProfileSerializer(profile, data=request.data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class MyPhotosView(APIView):
    """
    GET  /api/profile/me/photos/  -> my photos in order
    POST /api/profile/me/photos/  -> upload one photo (multipart form, field "image")
    """

    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        return Response(PhotoSerializer(request.user.photos.all(), many=True, context={"request": request}).data)

    def post(self, request):
        serializer = PhotoUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            count = Photo.objects.select_for_update().filter(user=request.user).count()
            if count >= MAX_PHOTOS:
                return Response({"detail": f"You can have up to {MAX_PHOTOS} photos."}, status=status.HTTP_400_BAD_REQUEST)
            photo = Photo.objects.create(user=request.user, image=serializer.validated_data["image"], position=count)
        return Response(PhotoSerializer(photo, context={"request": request}).data, status=status.HTTP_201_CREATED)


class MyPhotoDetailView(APIView):
    """DELETE /api/profile/me/photos/<id>/"""

    def delete(self, request, photo_id):
        photo = Photo.objects.filter(user=request.user, id=photo_id).first()
        if photo is None:
            return Response({"detail": "Photo not found."}, status=status.HTTP_404_NOT_FOUND)
        with transaction.atomic():
            photo.delete()
            # close the gap: positions become 0, 1, 2...
            for index, remaining in enumerate(request.user.photos.all()):
                if remaining.position != index:
                    remaining.position = index
                    remaining.save(update_fields=["position"])
        photo.image.delete(save=False)  # remove the file from storage
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReorderPhotosView(APIView):
    """POST /api/profile/me/photos/reorder/  {"order": [id, id, ...]} - first id becomes the main photo."""

    def post(self, request):
        serializer = PhotoReorderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.validated_data["order"]
        photos = {p.id: p for p in request.user.photos.all()}
        if len(order) != len(set(order)) or set(order) != set(photos):
            return Response({"detail": "Send every one of your photo ids exactly once."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            for index, photo_id in enumerate(order):
                Photo.objects.filter(id=photo_id).update(position=index)
        return Response(PhotoSerializer(request.user.photos.all(), many=True, context={"request": request}).data)


class MyLocationView(APIView):
    """
    PUT /api/profile/me/location/  {"latitude": 12.9716, "longitude": 77.5946, "city": "Bengaluru"}
    The app calls this when it opens (and when the user moves to a new city).
    """

    def put(self, request):
        profile = Profile.objects.filter(user=request.user).first()
        if profile is None:
            return Response({"detail": "Create your profile first."}, status=status.HTTP_404_NOT_FOUND)
        serializer = LocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        profile.latitude = round_coordinate(data["latitude"])
        profile.longitude = round_coordinate(data["longitude"])
        if "city" in data:
            profile.city = data["city"].strip()
        profile.location_updated_at = timezone.now()
        profile.save(update_fields=["latitude", "longitude", "city", "location_updated_at", "updated_at"])
        return Response(
            {
                "city": profile.city,
                "latitude": profile.latitude,
                "longitude": profile.longitude,
                "location_updated_at": profile.location_updated_at,
            }
        )


# Which genders each "interested_in" value wants to see
GENDERS_FOR = {
    Profile.InterestedIn.WOMEN: [Profile.Gender.WOMAN],
    Profile.InterestedIn.MEN: [Profile.Gender.MAN],
    Profile.InterestedIn.EVERYONE: [g for g, _ in Profile.Gender.choices],
}

# Which "interested_in" values would want to see someone of this gender
WANTED_BY = {
    Profile.Gender.WOMAN: [Profile.InterestedIn.WOMEN, Profile.InterestedIn.EVERYONE],
    Profile.Gender.MAN: [Profile.InterestedIn.MEN, Profile.InterestedIn.EVERYONE],
    Profile.Gender.NON_BINARY: [Profile.InterestedIn.EVERYONE],
    Profile.Gender.OTHER: [Profile.InterestedIn.EVERYONE],
}


def birth_date_range(min_age: int, max_age: int):
    """Dates of birth for people aged min_age..max_age today."""
    today = timezone.localdate()

    def years_before(years):
        try:
            return today.replace(year=today.year - years)
        except ValueError:  # 29 February
            return today.replace(year=today.year - years, day=28)

    oldest = years_before(max_age + 1) + timedelta(days=1)  # one day too young to be max_age+1
    youngest = years_before(min_age)
    return oldest, youngest


class NearbyProfilesView(APIView):
    """
    GET /api/profile/nearby/?page=1
    People within my max distance, nearest first, where BOTH sides match:
    I want their gender and they want mine, and each is inside the other's age range.
    """

    page_size = 20

    def get(self, request):
        me = Profile.objects.filter(user=request.user).first()
        if me is None:
            return Response({"detail": "Create your profile first."}, status=status.HTTP_404_NOT_FOUND)
        if me.latitude is None:
            return Response({"detail": "Share your location first.", "code": "location_required"},
                            status=status.HTTP_400_BAD_REQUEST)

        lat, lng = float(me.latitude), float(me.longitude)
        radius = me.pref_max_distance_km
        min_lat, max_lat, min_lng, max_lng = bounding_box(lat, lng, radius)
        oldest, youngest = birth_date_range(me.pref_min_age, me.pref_max_age)
        my_age = calculate_age(me.date_of_birth)

        candidates = (
            Profile.objects.exclude(user=request.user)
            .exclude(user__in=Swipe.objects.filter(swiper=request.user).values("target"))  # already swiped
            .filter(user__is_active=True)
            # 1. roughly nearby (fast, uses the index)
            .filter(latitude__range=(min_lat, max_lat), longitude__range=(min_lng, max_lng))
            # 2. both sides want each other's gender
            .filter(gender__in=GENDERS_FOR[me.interested_in], interested_in__in=WANTED_BY[me.gender])
            # 3. both sides are inside each other's age range
            .filter(date_of_birth__range=(oldest, youngest), pref_min_age__lte=my_age, pref_max_age__gte=my_age)
            # 4. exact distance, then keep only those within my radius
            .annotate(distance=distance_km_expression(lat, lng))
            .filter(distance__lte=radius)
            .order_by("distance")
            .select_related("user")
            .prefetch_related("interests", "user__photos")
        )

        try:
            page = max(1, int(request.query_params.get("page", 1)))
        except ValueError:
            page = 1
        start = (page - 1) * self.page_size
        results = list(candidates[start : start + self.page_size + 1])
        has_more = len(results) > self.page_size
        results = results[: self.page_size]

        return Response(
            {
                "page": page,
                "has_more": has_more,
                "results": PublicProfileSerializer(results, many=True, context={"request": request}).data,
            }
        )
