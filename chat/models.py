from django.conf import settings
from django.db import models

MAX_MESSAGE_LENGTH = 1000


class Message(models.Model):
    match = models.ForeignKey("matches.Match", on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    body = models.TextField(max_length=MAX_MESSAGE_LENGTH)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["match", "id"], name="message_match_id_idx")]

    def __str__(self):
        return f"{self.sender_id}: {self.body[:30]}"
