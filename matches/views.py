from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, IntegerField, OuterRef, Prefetch, Q, Subquery
from django.db.models.functions import Coalesce
from django.http import Http404
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from chat.events import notify_users
from chat.models import Message
from profiles.models import Photo, Profile

from .models import Match, Swipe
from .serializers import MatchSerializer, SwipeSerializer

User = get_user_model()


def my_matches(user):
    """My matches, most recent activity first, with last message and unread count."""
    latest = Message.objects.filter(match=OuterRef("pk")).order_by("-id")
    unread = (
        Message.objects.filter(match=OuterRef("pk"), read_at__isnull=True)
        .exclude(sender=user)
        .order_by()
        .values("match")
        .annotate(total=Count("id"))
        .values("total")
    )
    return (
        Match.objects.filter(Q(user_a=user) | Q(user_b=user))
        .select_related("user_a__profile", "user_b__profile")
        .prefetch_related(
            Prefetch("user_a__photos", queryset=Photo.objects.order_by("position", "created_at")),
            Prefetch("user_b__photos", queryset=Photo.objects.order_by("position", "created_at")),
        )
        .annotate(
            last_body=Subquery(latest.values("body")[:1]),
            last_sender_id=Subquery(latest.values("sender_id")[:1]),
            last_at=Subquery(latest.values("created_at")[:1]),
            unread_count=Coalesce(Subquery(unread, output_field=IntegerField()), 0),
        )
        .order_by(Coalesce("last_at", "created_at").desc())
    )


class SwipeView(APIView):
    """
    POST /api/matches/swipe/  {"user_id": "<uuid>", "direction": "like" | "pass"}

    Right swipe = like, left swipe = pass. If the other person already liked me, it's a match.
    Swiping the same person again with the same choice just returns the same answer.
    """

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "swipe"

    def post(self, request):
        serializer = SwipeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target_id = serializer.validated_data["user_id"]
        direction = serializer.validated_data["direction"]
        me = request.user

        if target_id == me.id:
            return Response({"detail": "You can't swipe on yourself."}, status=status.HTTP_400_BAD_REQUEST)
        if not Profile.objects.filter(user=me).exists():
            return Response({"detail": "Create your profile first."}, status=status.HTTP_400_BAD_REQUEST)
        if not Profile.objects.filter(user_id=target_id, user__is_active=True).exists():
            return Response({"detail": "Person not found."}, status=status.HTTP_404_NOT_FOUND)

        match = None
        with transaction.atomic():
            # Lock both users (always in id order, so two requests can't deadlock). Without this,
            # two people liking each other at the same instant could both miss the match.
            list(User.objects.select_for_update().filter(id__in=[me.id, target_id]).order_by("id"))

            swipe, created = Swipe.objects.get_or_create(swiper=me, target_id=target_id, defaults={"direction": direction})
            if not created and swipe.direction != direction:
                return Response({"detail": "You already swiped on this person."}, status=status.HTTP_409_CONFLICT)

            if swipe.direction == Swipe.Direction.LIKE and Swipe.objects.filter(
                swiper_id=target_id, target=me, direction=Swipe.Direction.LIKE
            ).exists():
                first, second = sorted([me.id, target_id])
                match, is_new = Match.objects.get_or_create(user_a_id=first, user_b_id=second)
                if is_new:
                    notify_users([me.id, target_id], {"kind": "match", "match_id": str(match.id)})

        if match is None:
            return Response({"matched": False, "match": None})
        match = my_matches(me).get(id=match.id)
        return Response({"matched": True, "match": MatchSerializer(match, context={"request": request}).data})


class MatchListView(APIView):
    """GET /api/matches/ - everyone I've matched with, newest activity first."""

    def get(self, request):
        data = MatchSerializer(my_matches(request.user), many=True, context={"request": request}).data
        return Response(data)


class MatchDetailView(APIView):
    """DELETE /api/matches/<id>/ - unmatch. The chat is deleted and you won't see each other again."""

    def delete(self, request, match_id):
        match = Match.objects.filter(id=match_id).filter(Q(user_a=request.user) | Q(user_b=request.user)).first()
        if match is None:
            raise Http404
        other_id = match.other_user_id(request.user.id)
        with transaction.atomic():
            match.delete()
            notify_users([other_id], {"kind": "unmatch", "match_id": str(match_id)})
        return Response(status=status.HTTP_204_NO_CONTENT)
