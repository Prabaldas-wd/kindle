from django.shortcuts import render
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from .serializers import RegisterSerializer, UserSerializers, LoginSerializer, LogoutSerializers
from rest_framework_simplejwt.tokens import RefreshToken

def tokens_for(user):
    """ Create a new access + refresh token pair for this user"""
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh)
    }

class RegisterView(APIView):
    """ POST /api/auth/register/ """

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "register"

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        return Response(
            {
                "user": UserSerializers(user).data,
                "tokens": tokens_for(user)
            },
            status=status.HTTP_201_CREATED
        )


class LoginView(APIView):
    """POST /api/auth/login """
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    print("In login view")

    def post(self,request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response({
            "user": UserSerializers(user).data,
            "tokens": tokens_for(user)
        })
    
class MeView(APIView):
    """ GET /api/auth/me/ """

    def get(self, request):
        print("REquest:", request.user)
        return Response(UserSerializers(request.user).data)
    
class LogoutView(APIView):
    def post(self, request):
        serializer = LogoutSerializers(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            pass
        return Response(status=status.HTTP_204_NO_CONTENT)


