from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from matches.models import Match

from .events import notify_users
from .models import Message
from .serializers import MessageSerializer, SendMessageSerializer

PAGE_SIZE = 30


def get_my_match(user, match_id) -> Match:
    """404 (not 403) for matches that aren't mine, so ids can't be probed."""
    match = get_object_or_404(Match, id=match_id)
    if not match.includes(user.id):
        raise Http404
    return match


class MessagesView(APIView):
    """
    GET  /api/chat/matches/<match_id>/messages/?before=<message id>
         -> newest 30 messages (oldest first); pass `before` to load earlier ones
    POST /api/chat/matches/<match_id>/messages/  {"body": "hi"}
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "message"

    def get_throttles(self):
        # Only sending is rate limited; reading history is not.
        return super().get_throttles() if self.request.method == "POST" else []

    def get(self, request, match_id):
        match = get_my_match(request.user, match_id)
        queryset = Message.objects.filter(match=match)
        before = request.query_params.get("before")
        if before and before.isdigit():
            queryset = queryset.filter(id__lt=int(before))
        newest_first = list(queryset.order_by("-id")[: PAGE_SIZE + 1])
        has_more = len(newest_first) > PAGE_SIZE
        page = list(reversed(newest_first[:PAGE_SIZE]))
        return Response({"has_more": has_more, "results": MessageSerializer(page, many=True).data})

    def post(self, request, match_id):
        match = get_my_match(request.user, match_id)
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        body = serializer.validated_data["body"]
        if not body:
            return Response({"body": ["Message can't be empty."]}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            message = Message.objects.create(match=match, sender=request.user, body=body)
            data = MessageSerializer(message).data
            notify_users(
                [match.user_a_id, match.user_b_id],
                {"kind": "message", "match_id": str(match.id), "message": _plain(data)},
            )
        return Response(data, status=status.HTTP_201_CREATED)


class MarkReadView(APIView):
    """POST /api/chat/matches/<match_id>/read/ - mark everything the other person sent as read."""

    def post(self, request, match_id):
        match = get_my_match(request.user, match_id)
        updated = (
            Message.objects.filter(match=match, read_at__isnull=True)
            .exclude(sender=request.user)
            .update(read_at=timezone.now())
        )
        if updated:
            notify_users([match.other_user_id(request.user.id)], {"kind": "read", "match_id": str(match.id)})
        return Response({"marked_read": updated})


def _plain(data) -> dict:
    """Make serializer output JSON/msgpack friendly for the channel layer (UUIDs become strings)."""
    return {key: (str(value) if key.endswith("_id") else value) for key, value in dict(data).items()}
