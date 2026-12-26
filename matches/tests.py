from datetime import date

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient, APITestCase

from chat.models import Message
from profiles.models import Profile

from .models import Match, Swipe

User = get_user_model()


def make_user(email, gender="woman", interested_in="everyone", lat="12.97160", lng="77.59460"):
    user = User.objects.create_user(email=email, password="pw-12345-xyz")
    Profile.objects.create(
        user=user, first_name=email.split("@")[0], date_of_birth=date(1995, 1, 1), gender=gender,
        interested_in=interested_in, looking_for="long_term", latitude=lat, longitude=lng,
        pref_min_age=18, pref_max_age=60,
    )
    return user


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


class SwipeTests(APITestCase):
    def setUp(self):
        self.ann = make_user("ann@example.com")
        self.bob = make_user("bob@example.com", gender="man")

    def swipe(self, who, target, direction="like"):
        return client_for(who).post("/api/matches/swipe/", {"user_id": str(target.id), "direction": direction}, format="json")

    def test_first_like_is_not_a_match(self):
        res = self.swipe(self.ann, self.bob)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.data["matched"])
        self.assertEqual(Match.objects.count(), 0)

    def test_mutual_like_creates_one_match(self):
        self.swipe(self.ann, self.bob)
        res = self.swipe(self.bob, self.ann)
        self.assertTrue(res.data["matched"])
        self.assertEqual(res.data["match"]["other"]["first_name"], "ann")
        self.assertEqual(Match.objects.count(), 1)
        match = Match.objects.get()
        self.assertLess(match.user_a_id, match.user_b_id)

    def test_pass_never_matches(self):
        self.swipe(self.ann, self.bob, "pass")
        res = self.swipe(self.bob, self.ann, "like")
        self.assertFalse(res.data["matched"])
        self.assertEqual(Match.objects.count(), 0)

    def test_repeating_a_swipe_is_safe_but_changing_it_is_refused(self):
        self.swipe(self.ann, self.bob, "like")
        self.assertEqual(self.swipe(self.ann, self.bob, "like").status_code, 200)
        self.assertEqual(self.swipe(self.ann, self.bob, "pass").status_code, 409)
        self.assertEqual(Swipe.objects.count(), 1)

    def test_repeat_after_match_still_reports_the_match(self):
        self.swipe(self.ann, self.bob)
        self.swipe(self.bob, self.ann)
        res = self.swipe(self.bob, self.ann)
        self.assertTrue(res.data["matched"])
        self.assertEqual(Match.objects.count(), 1)

    def test_cannot_swipe_on_yourself_or_strangers(self):
        self.assertEqual(self.swipe(self.ann, self.ann).status_code, 400)
        ghost = User.objects.create_user(email="noprofile@example.com", password="pw-12345-xyz")
        self.assertEqual(self.swipe(self.ann, ghost).status_code, 404)

    def test_invalid_direction_rejected(self):
        res = client_for(self.ann).post("/api/matches/swipe/", {"user_id": str(self.bob.id), "direction": "up"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_login_required(self):
        res = APIClient().post("/api/matches/swipe/", {"user_id": str(self.bob.id), "direction": "like"}, format="json")
        self.assertEqual(res.status_code, 401)

    def test_swiped_people_leave_the_nearby_feed(self):
        feed = lambda: [p["id"] for p in client_for(self.ann).get("/api/profile/nearby/").data["results"]]
        self.assertIn(str(self.bob.id), feed())
        self.swipe(self.ann, self.bob, "pass")
        self.assertNotIn(str(self.bob.id), feed())

    def test_database_blocks_duplicate_and_self_swipes(self):
        Swipe.objects.create(swiper=self.ann, target=self.bob, direction="like")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Swipe.objects.create(swiper=self.ann, target=self.bob, direction="pass")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Swipe.objects.create(swiper=self.ann, target=self.ann, direction="like")


class MatchListTests(APITestCase):
    def setUp(self):
        self.ann = make_user("ann@example.com")
        self.bob = make_user("bob@example.com", gender="man")
        self.cat = make_user("cat@example.com")
        first, second = sorted([self.ann.id, self.bob.id])
        self.match = Match.objects.create(user_a_id=first, user_b_id=second)

    def test_lists_only_my_matches_with_unread_counts(self):
        Message.objects.create(match=self.match, sender=self.bob, body="hi ann")
        Message.objects.create(match=self.match, sender=self.bob, body="you there?")
        Message.objects.create(match=self.match, sender=self.ann, body="hello")

        res = client_for(self.ann).get("/api/matches/")
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["other"]["first_name"], "bob")
        self.assertEqual(res.data[0]["unread_count"], 2)
        self.assertEqual(res.data[0]["last_message"]["body"], "hello")

        self.assertEqual(client_for(self.cat).get("/api/matches/").data, [])

    def test_unmatch_removes_it_for_both(self):
        res = client_for(self.ann).delete(f"/api/matches/{self.match.id}/")
        self.assertEqual(res.status_code, 204)
        self.assertEqual(client_for(self.bob).get("/api/matches/").data, [])

    def test_cannot_unmatch_someone_elses_match(self):
        res = client_for(self.cat).delete(f"/api/matches/{self.match.id}/")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(Match.objects.count(), 1)
