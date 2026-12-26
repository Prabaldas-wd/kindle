from channels.routing import URLRouter
import json

from asgiref.testing import ApplicationCommunicator
from django.test import TransactionTestCase
from django.urls import path
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from matches.models import Match
from matches.tests import client_for, make_user

from .auth import JWTAuthMiddleware
from .consumer import LiveConsumer
from .models import Message


def make_match(a, b):
    first, second = sorted([a.id, b.id])
    return Match.objects.create(user_a_id=first, user_b_id=second)


class Socket:
    """Minimal WebSocket test client (channels.testing needs the daphne package, which we don't install)."""

    def __init__(self, app, path, query):
        scope = {
            "type": "websocket", "path": path, "query_string": query.encode(),
            "headers": [], "subprotocols": [],
        }
        self.comm = ApplicationCommunicator(app, scope)

    async def connect(self):
        await self.comm.send_input({"type": "websocket.connect"})
        out = await self.comm.receive_output(timeout=2)
        return out["type"] == "websocket.accept", out.get("code")

    async def receive_json_from(self, timeout=2):
        out = await self.comm.receive_output(timeout=timeout)
        return json.loads(out["text"])

    async def disconnect(self):
        await self.comm.send_input({"type": "websocket.disconnect", "code": 1000})
        await self.comm.wait()


class ChatApiTests(APITestCase):
    def setUp(self):
        self.ann = make_user("ann@example.com")
        self.bob = make_user("bob@example.com", gender="man")
        self.eve = make_user("eve@example.com")
        self.match = make_match(self.ann, self.bob)
        self.url = f"/api/chat/matches/{self.match.id}/messages/"

    def test_send_and_read_messages(self):
        res = client_for(self.ann).post(self.url, {"body": "  hello bob  "}, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["body"], "hello bob")
        got = client_for(self.bob).get(self.url).data
        self.assertEqual([m["body"] for m in got["results"]], ["hello bob"])

    def test_outsiders_cannot_read_or_send(self):
        Message.objects.create(match=self.match, sender=self.ann, body="private")
        eve = client_for(self.eve)
        self.assertEqual(eve.get(self.url).status_code, 404)
        self.assertEqual(eve.post(self.url, {"body": "boo"}, format="json").status_code, 404)
        self.assertEqual(eve.post(self.url.replace("messages", "read"), format="json").status_code, 404)

    def test_empty_and_too_long_messages_rejected(self):
        ann = client_for(self.ann)
        self.assertEqual(ann.post(self.url, {"body": "   "}, format="json").status_code, 400)
        self.assertEqual(ann.post(self.url, {"body": "x" * 1001}, format="json").status_code, 400)
        self.assertEqual(Message.objects.count(), 0)

    def test_history_is_paged_oldest_first(self):
        for i in range(35):
            Message.objects.create(match=self.match, sender=self.ann, body=f"m{i}")
        page1 = client_for(self.bob).get(self.url).data
        self.assertTrue(page1["has_more"])
        self.assertEqual(len(page1["results"]), 30)
        self.assertEqual(page1["results"][0]["body"], "m5")
        self.assertEqual(page1["results"][-1]["body"], "m34")
        page2 = client_for(self.bob).get(self.url, {"before": page1["results"][0]["id"]}).data
        self.assertFalse(page2["has_more"])
        self.assertEqual([m["body"] for m in page2["results"]], ["m0", "m1", "m2", "m3", "m4"])

    def test_mark_read_only_touches_the_other_persons_messages(self):
        Message.objects.create(match=self.match, sender=self.ann, body="from ann")
        Message.objects.create(match=self.match, sender=self.bob, body="from bob")
        res = client_for(self.bob).post(self.url.replace("messages", "read"), format="json")
        self.assertEqual(res.data["marked_read"], 1)
        self.assertIsNotNone(Message.objects.get(body="from ann").read_at)
        self.assertIsNone(Message.objects.get(body="from bob").read_at)


class LiveSocketTests(TransactionTestCase):
    def setUp(self):
        self.ann = make_user("ann@example.com")
        self.bob = make_user("bob@example.com", gender="man")
        self.match = make_match(self.ann, self.bob)
        self.app = JWTAuthMiddleware(URLRouter([path("ws/live/", LiveConsumer.as_asgi())]))

    def communicator(self, user=None, token=None):
        token = token or (str(AccessToken.for_user(user)) if user else "")
        return Socket(self.app, "/ws/live/", f"token={token}")

    async def test_rejects_missing_or_bad_token(self):
        for comm in (self.communicator(), self.communicator(token="garbage")):
            connected, code = await comm.connect()
            self.assertFalse(connected)
            self.assertEqual(code, 4401)

    async def test_both_people_receive_a_new_message(self):
        from asgiref.sync import sync_to_async

        ann_ws, bob_ws = self.communicator(self.ann), self.communicator(self.bob)
        self.assertTrue((await ann_ws.connect())[0])
        self.assertTrue((await bob_ws.connect())[0])

        def send():
            return client_for(self.ann).post(f"/api/chat/matches/{self.match.id}/messages/", {"body": "hey!"}, format="json")

        res = await sync_to_async(send)()
        self.assertEqual(res.status_code, 201)
        for ws in (ann_ws, bob_ws):
            event = await ws.receive_json_from(timeout=2)
            self.assertEqual(event["kind"], "message")
            self.assertEqual(event["match_id"], str(self.match.id))
            self.assertEqual(event["message"]["body"], "hey!")
        await ann_ws.disconnect()
        await bob_ws.disconnect()

    async def test_a_match_is_pushed_to_the_other_person(self):
        from asgiref.sync import sync_to_async

        first = await sync_to_async(make_user)("zed@example.com", gender="man")
        second = await sync_to_async(make_user)("amy@example.com")
        zed_ws = self.communicator(first)
        self.assertTrue((await zed_ws.connect())[0])

        def swipes():
            for who, target in ((first, second), (second, first)):
                client_for(who).post("/api/matches/swipe/", {"user_id": str(target.id), "direction": "like"}, format="json")

        await sync_to_async(swipes)()
        event = await zed_ws.receive_json_from(timeout=2)
        self.assertEqual(event["kind"], "match")
        await zed_ws.disconnect()
