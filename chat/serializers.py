from rest_framework import serializers

from .models import MAX_MESSAGE_LENGTH, Message


class MessageSerializer(serializers.ModelSerializer):
    sender_id = serializers.UUIDField(read_only=True)
    match_id = serializers.UUIDField(read_only=True)

    class Meta:
        model = Message
        fields = ["id", "match_id", "sender_id", "body", "created_at", "read_at"]
        read_only_fields = fields


class SendMessageSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=MAX_MESSAGE_LENGTH, trim_whitespace=True)
