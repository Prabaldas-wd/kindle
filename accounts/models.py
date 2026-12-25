import uuid
from django.db import models
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone
from enum import Enum

class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email=None, phone=None, password=None, **extra_fields):
        email = self.normalize_email(email).lower() if email else None
        user = self.model(email=email, phone=phone or None, **extra_fields)
        if password:
            user.set_password(password) 
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user
    
    def create_user(self, email=None, phone=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, phone, password, **extra_fields)

    def create_superuser(self, email, password, **extra_fields):
        """Used by `python manage.py createsuperuser` (admins sign in with email)."""
        if not email:
            raise ValueError("Superusers need an email address.")
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("email_verified", True)
        return self._create_user(email, None, password, **extra_fields)

    def get_by_natural_key(self, username):
        # Lets email login be case-insensitive (emails are stored lowercase).
        return self.get(email=(username or "").strip().lower())
    
class Gender(models.TextChoices):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"
    PREFER_NOT_TO_SAY = "prefer_not_to_say" 


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    phone_verified = models.BooleanField(default=False)
    is_active=models.BooleanField(default=True)
    is_staff=models.BooleanField(default=False)
    date_joined=models.DateTimeField(default=timezone.now)
    date_of_birth=models.DateField(null=True, blank=True)
    gender=models.CharField(null=True, blank=True, choices=Gender.choices)
    occupation=models.CharField(null=True, default=True)
    hobbies=models.CharField(null=True, default=True)
    interest=models.CharField(null=True, default=True)
    profile_photo=models.ImageField(upload_to='profile_photo/', blank=True, null=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email or self.phone or str(self.id)


