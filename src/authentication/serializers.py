from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True, required=True, validators=[validate_password]
    )

    class Meta:
        model = User
        fields = ("username", "password")

    def create(self, validated_data):
        try:
            user = User.objects.create_user(
                username=validated_data["username"], password=validated_data["password"]
            )
            return user
        except IntegrityError:
            raise serializers.ValidationError({"error": "Username already exists"})


class UserLoginSerializer(serializers.Serializer):
    username = serializers.CharField(required=True)
    password = serializers.CharField(required=True, write_only=True)
