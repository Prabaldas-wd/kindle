import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Swipe(models.Model):
    """One person's decision about another. Final: it is never edited or repeated."""

    class Direction(models.TextChoices):
        LIKE = "like", "Like (swipe right)"
        PASS = "pass", "Pass (swipe left)"

    swiper = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="swipes_made")
    target = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="swipes_received")
    direction = models.CharField(max_length=4, choices=Direction.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["swiper", "target"], name="one_swipe_per_pair"),
            models.CheckConstraint(condition=~Q(swiper=F("target")), name="no_self_swipe"),
        ]
        indexes = [models.Index(fields=["target", "direction"], name="swipe_target_dir_idx")]

    def __str__(self):
        return f"{self.swiper_id} {self.direction} {self.target_id}"


class Match(models.Model):
    """Two people who liked each other. user_a always has the smaller id, so a pair is stored once."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_a = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_as_a")
    user_b = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="matches_as_b")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user_a", "user_b"], name="one_match_per_pair"),
            models.CheckConstraint(condition=Q(user_a__lt=F("user_b")), name="match_users_ordered"),
        ]

    def __str__(self):
        return f"Match {self.user_a_id} + {self.user_b_id}"

    def other_user_id(self, user_id):
        return self.user_b_id if self.user_a_id == user_id else self.user_a_id

    def includes(self, user_id) -> bool:
        return user_id in (self.user_a_id, self.user_b_id)
