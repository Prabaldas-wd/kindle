from rest_framework import serializers

from profiles.models import Profile


class SwipeSerializer(serializers.Serializer):
    user_id = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=["like", "pass"])


def other_person(match, me, request) -> dict:
    """The card shown in the matches list: just enough to recognise the person."""
    other = match.user_b if match.user_a_id == me.id else match.user_a
    profile = Profile.objects.filter(user=other).first() if not hasattr(other, "profile") else other.profile
    photos = list(other.photos.all())
    photo = request.build_absolute_uri(photos[0].image.url) if photos else None
    return {
        "id": str(other.id),
        "first_name": profile.first_name if profile else "",
        "age": profile.age if profile else None,
        "photo": photo,
    }


def match_data(match, me, request) -> dict:
    """One match, as returned by the API. Uses the last_* / unread_count annotations when present."""
    last_at = getattr(match, "last_at", None)
    last_message = None
    if last_at is not None:
        last_message = {
            "body": match.last_body,
            "sender_id": str(match.last_sender_id),
            "created_at": last_at,
        }
    return {
        "id": str(match.id),
        "created_at": match.created_at,
        "other": other_person(match, me, request),
        "last_message": last_message,
        "unread_count": getattr(match, "unread_count", 0) or 0,
    }


class MatchSerializer(serializers.Serializer):
    """Output-only wrapper so the view can say `MatchSerializer(match, context=...)`."""

    def to_representation(self, match):
        request = self.context["request"]
        return match_data(match, request.user, request)
