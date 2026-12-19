
from django.contrib.auth import authenticate, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from .models import User
from rest_framework import serializers

class UserSerializers(serializers.ModelSerializer):
    """What the api returns about a user"""

    class Meta:
        model = User
        fields = ['id', 'email', 'email_verified', 'phone', 'phone_verified', 'date_joined']
        read_only_fields = fields

class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=True, max_length=128)

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email
    
    def validate(self, attrs):
        try:
            password_validation.validate_password(attrs["password"], user=User(email=attrs["email"]))
        except DjangoValidationError as exec:
            raise serializers.ValidationError({"password": list(exec.messages)})
        return attrs
    
    def create(self, validated_data):
        return User.objects.create_user(email=validated_data["email"], password=validated_data["password"])
    
class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request = self.context.get("request"),
            username=attrs["email"].strip().lower(),
            password=attrs["password"]
        )

        if user is None:
            raise serializers.ValidationError("Incorrect email or password", code="invalid_credentials")
        attrs["user"]=user
        return attrs
    
class LogoutSerializers(serializers.Serializer):
    refresh = serializers.CharField()