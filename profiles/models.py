import uuid
from datetime import date

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

MIN_AGE = 18
MAX_AGE = 100
MIN_PHOTOS = 2  # needed before the profile counts as complete
MAX_PHOTOS = 6
MAX_INTERESTS = 10


def calculate_age(dob: date, today: date | None = None) -> int:
    today = today or timezone.localdate()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


class Interest(models.Model):
    """A tag such as 'Travel' or 'Cooking'. Covers both hobbies and interests."""

    name = models.CharField(max_length=50, unique=True)
    emoji = models.CharField(max_length=8, blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Profile(models.Model):
    class Gender(models.TextChoices):
        WOMAN = "woman", "Woman"
        MAN = "man", "Man"
        NON_BINARY = "non_binary", "Non-binary"
        OTHER = "other", "Other"

    class InterestedIn(models.TextChoices):
        WOMEN = "women", "Women"
        MEN = "men", "Men"
        EVERYONE = "everyone", "Everyone"

    class LookingFor(models.TextChoices):
        LONG_TERM = "long_term", "Long-term partner"
        LONG_TERM_OPEN = "long_term_open", "Long-term, open to short"
        SHORT_TERM_OPEN = "short_term_open", "Short-term, open to long"
        SHORT_TERM = "short_term", "Short-term fun"
        FRIENDS = "friends", "New friends"
        FIGURING_OUT = "figuring_out", "Still figuring it out"

    class Education(models.TextChoices):
        HIGH_SCHOOL = "high_school", "High school"
        DIPLOMA = "diploma", "Diploma"
        BACHELORS = "bachelors", "Bachelor's"
        MASTERS = "masters", "Master's"
        PHD = "phd", "PhD"
        OTHER = "other", "Other"

    class Frequency(models.TextChoices):
        NEVER = "never", "Never"
        SOMETIMES = "sometimes", "Sometimes / socially"
        OFTEN = "often", "Often"
        PREFER_NOT = "prefer_not", "Prefer not to say"

    class Kids(models.TextChoices):
        WANT = "want", "Want children"
        DONT_WANT = "dont_want", "Don't want children"
        HAVE_WANT_MORE = "have_want_more", "Have children, want more"
        HAVE_DONE = "have_done", "Have children, don't want more"
        NOT_SURE = "not_sure", "Not sure yet"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, primary_key=True, related_name="profile"
    )

    # --- Basics (required) ---
    first_name = models.CharField(max_length=50)
    date_of_birth = models.DateField(help_text="Locked after sign-up; age is calculated from it.")
    gender = models.CharField(max_length=20, choices=Gender.choices)
    show_gender = models.BooleanField(default=True, help_text="Show gender on the profile card")
    interested_in = models.CharField(max_length=20, choices=InterestedIn.choices)
    looking_for = models.CharField(max_length=20, choices=LookingFor.choices)

    # --- About me (optional) ---
    bio = models.TextField(max_length=500, blank=True, default="")
    job_title = models.CharField(max_length=80, blank=True, default="")
    company = models.CharField(max_length=80, blank=True, default="")
    education = models.CharField(max_length=20, choices=Education.choices, blank=True, default="")
    school = models.CharField(max_length=100, blank=True, default="")
    height_cm = models.PositiveSmallIntegerField(
        null=True, blank=True, validators=[MinValueValidator(90), MaxValueValidator(250)]
    )
    interests = models.ManyToManyField(Interest, blank=True, related_name="profiles")

    # --- Lifestyle (optional) ---
    drinking = models.CharField(max_length=20, choices=Frequency.choices, blank=True, default="")
    smoking = models.CharField(max_length=20, choices=Frequency.choices, blank=True, default="")
    workout = models.CharField(max_length=20, choices=Frequency.choices, blank=True, default="")
    kids = models.CharField(max_length=20, choices=Kids.choices, blank=True, default="")

    # --- Location (for "people near me") ---
    # Stored rounded to ~100 m (3 decimals) and NEVER shown to other users:
    # they only see a distance like "3 km away".
    city = models.CharField(max_length=100, blank=True, default="")
    latitude = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    longitude = models.DecimalField(max_digits=8, decimal_places=5, null=True, blank=True)
    location_updated_at = models.DateTimeField(null=True, blank=True)

    # --- Who they want to see ---
    pref_min_age = models.PositiveSmallIntegerField(
        default=MIN_AGE, validators=[MinValueValidator(MIN_AGE), MaxValueValidator(MAX_AGE)]
    )
    pref_max_age = models.PositiveSmallIntegerField(
        default=40, validators=[MinValueValidator(MIN_AGE), MaxValueValidator(MAX_AGE)]
    )
    pref_max_distance_km = models.PositiveSmallIntegerField(
        default=50, validators=[MinValueValidator(1), MaxValueValidator(500)]
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            # speeds up "who is inside this map area" when finding people nearby
            models.Index(fields=["latitude", "longitude"], name="profile_location_idx"),
        ]

    def __str__(self):
        return f"{self.first_name} ({self.user_id})"

    @property
    def age(self) -> int:
        return calculate_age(self.date_of_birth)

    @property
    def is_complete(self) -> bool:
        """Ready to be shown to other people: basics filled in and enough photos."""
        return self.user.photos.count() >= MIN_PHOTOS


def photo_path(instance, filename):
    # Random file names: never reveal the user's original file name.
    return f"photos/{instance.user_id}/{uuid.uuid4().hex}.jpg"


class Photo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to=photo_path)
    position = models.PositiveSmallIntegerField(default=0, help_text="0 = main profile photo")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "created_at"]

    def __str__(self):
        return f"Photo {self.position} of {self.user_id}"
