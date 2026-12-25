"""6.7 AI chat: endpoints, permissions, validation, throttles, response shapes."""

from unittest import mock

from django.core.cache import cache
from rest_framework.test import APITestCase

from apps.chat.models import NOTICE_VERSION, ChatSafetyFlag
from apps.relationships.services import accept_request, request_psychologist
from apps.wellness.models import WellnessItem
from core.testing import make_admin, make_patient, make_psychologist
from integrations.ai_service import client

BASE = "/api/v1/chat/"
CHAT = "integrations.ai_service.client.chat"
OK = {"reply": "Let's try something small.", "safety": "none"}


def make_item(published=True, title="Wind-down routine"):
    return WellnessItem.objects.create(
        kind="practice",
        category="sleep",
        title=title,
        summary="A short evening practice.",
        steps=["Dim the lights"],
        duration_minutes=5,
        is_published=published,
    )


class ChatAPITestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.profile = make_patient()
        self.user = self.profile.user
        self.client.force_authenticate(self.user)

    def tearDown(self):
        cache.clear()

    def accept(self):
        return self.client.post(
            BASE + "notice/", {"version": NOTICE_VERSION}, format="json"
        )

    def start(self):
        self.accept()
        return self.client.post(BASE + "conversations/").data["id"]

    def send(self, conversation_id, text="I feel stressed.", response=OK):
        with mock.patch(CHAT, return_value=response):
            return self.client.post(
                f"{BASE}conversations/{conversation_id}/messages/",
                {"text": text},
                format="json",
            )


class NoticeTests(ChatAPITestCase):
    def test_notice_flow(self):
        body = self.client.get(BASE + "notice/").data
        self.assertFalse(body["accepted"])
        self.assertIn("not a psychologist", body["text"])
        self.assertEqual(self.client.post(BASE + "conversations/").status_code, 409)
        self.assertEqual(
            self.client.post(
                BASE + "notice/", {"version": "x"}, format="json"
            ).status_code,
            400,
        )
        self.assertTrue(self.accept().data["accepted"])
        self.assertEqual(self.client.post(BASE + "conversations/").status_code, 201)

    def test_preferences(self):
        self.assertEqual(
            self.client.get(BASE + "preferences/").data, {"tone": "gentle"}
        )
        res = self.client.put(BASE + "preferences/", {"tone": "playful"}, format="json")
        self.assertEqual(res.data, {"tone": "playful"})
        bad = self.client.put(BASE + "preferences/", {"tone": "rude"}, format="json")
        self.assertEqual(bad.status_code, 400)
        extra = self.client.put(
            BASE + "preferences/", {"tone": "gentle", "x": 1}, format="json"
        )
        self.assertEqual(extra.status_code, 400)


class ConversationTests(ChatAPITestCase):
    def test_send_and_read_back(self):
        conversation_id = self.start()
        res = self.send(conversation_id)
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["message"]["role"], "assistant")
        self.assertEqual(res.data["message"]["text"], OK["reply"])
        self.assertIsNone(res.data["emergency"])
        detail = self.client.get(f"{BASE}conversations/{conversation_id}/").data
        self.assertEqual([m["role"] for m in detail["messages"]], ["user", "assistant"])
        listing = self.client.get(BASE + "conversations/").data
        self.assertEqual(listing["results"][0]["message_count"], 2)

    def test_validation(self):
        conversation_id = self.start()
        for text in ("", "<b>hi</b>", "a" * 1001, "???"):
            with self.subTest(text=text[:10]):
                self.assertEqual(self.send(conversation_id, text=text).status_code, 400)
        res = self.client.post(
            f"{BASE}conversations/{conversation_id}/messages/",
            {"text": "hello", "extra": 1},
            format="json",
        )
        self.assertEqual(res.status_code, 400)

    def test_wellness_actions_use_published_items_only(self):
        visible = make_item()
        make_item(published=False, title="Hidden placeholder item")
        conversation_id = self.start()
        res = self.send(
            conversation_id,
            response={**OK, "suggestions": ["wellness:sleep", "psychologist"]},
        )
        actions = res.data["message"]["actions"]
        self.assertEqual(actions[0]["type"], "wellness")
        self.assertEqual([i["id"] for i in actions[0]["items"]], [visible.pk])
        self.assertIn("not a personal plan", actions[0]["note"])
        self.assertEqual(actions[1]["type"], "find_psychologist")

    def test_psychologist_action_for_a_current_patient(self):
        psych = make_psychologist()
        rel = request_psychologist(patient_user=self.user, psychologist_id=psych.pk)
        accept_request(psychologist_user=psych.user, relationship_id=rel.pk)
        conversation_id = self.start()
        res = self.send(
            conversation_id, response={**OK, "suggestions": ["psychologist"]}
        )
        self.assertEqual(
            res.data["message"]["actions"],
            [
                {
                    "type": "message_psychologist",
                    "label": "Message your psychologist",
                    "relationship_id": rel.pk,
                }
            ],
        )

    def test_crisis_returns_resources(self):
        conversation_id = self.start()
        res = self.send(conversation_id, response={"reply": "x", "safety": "crisis"})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["message"]["safety"], "crisis")
        self.assertIn("emergency number", res.data["emergency"]["message"])
        self.assertEqual(res.data["message"]["actions"][0]["type"], "sos")
        sos = self.client.post(f"{BASE}conversations/{conversation_id}/sos/")
        self.assertEqual(sos.status_code, 201)
        self.assertIsNotNone(ChatSafetyFlag.objects.get().sos_event_id)

    def test_unavailable_then_retry(self):
        conversation_id = self.start()
        with mock.patch(CHAT, side_effect=client.AIServiceUnavailable("x")):
            res = self.client.post(
                f"{BASE}conversations/{conversation_id}/messages/",
                {"text": "hello there"},
                format="json",
            )
        self.assertEqual(res.status_code, 503)
        self.assertIn("SOS", res.data["detail"])
        self.assertIsNotNone(res.data["message_id"])
        with mock.patch(CHAT, return_value=OK):
            retry = self.client.post(f"{BASE}conversations/{conversation_id}/retry/")
        self.assertEqual(retry.status_code, 201)

    def test_close_and_delete(self):
        conversation_id = self.start()
        closed = self.client.post(f"{BASE}conversations/{conversation_id}/close/")
        self.assertEqual(closed.data["status"], "closed")
        self.assertEqual(self.send(conversation_id).status_code, 400)
        deleted = self.client.delete(f"{BASE}conversations/{conversation_id}/")
        self.assertEqual(deleted.status_code, 204)
        missing = self.client.get(f"{BASE}conversations/{conversation_id}/")
        self.assertEqual(missing.status_code, 404)

    def test_message_throttle(self):
        conversation_id = self.start()
        for _ in range(20):
            self.assertEqual(self.send(conversation_id).status_code, 201)
        self.assertEqual(self.send(conversation_id).status_code, 429)


class PermissionTests(ChatAPITestCase):
    def test_other_patient_gets_404(self):
        conversation_id = self.start()
        other = make_patient()
        self.client.force_authenticate(other.user)
        self.client.post(BASE + "notice/", {"version": NOTICE_VERSION}, format="json")
        self.assertEqual(
            self.client.get(f"{BASE}conversations/{conversation_id}/").status_code, 404
        )
        self.assertEqual(self.send(conversation_id).status_code, 404)
        self.assertEqual(
            self.client.delete(f"{BASE}conversations/{conversation_id}/").status_code,
            404,
        )

    def test_psychologists_and_admins_cannot_chat_or_read(self):
        conversation_id = self.start()
        for user in (make_psychologist().user, make_admin()):
            self.client.force_authenticate(user)
            with self.subTest(role=user.role):
                self.assertEqual(
                    self.client.get(BASE + "conversations/").status_code, 403
                )
                self.assertEqual(
                    self.client.get(
                        f"{BASE}conversations/{conversation_id}/"
                    ).status_code,
                    403,
                )

    def test_admin_flags_have_no_text(self):
        conversation_id = self.start()
        self.send(conversation_id, response={"reply": "x", "safety": "crisis"})
        self.assertEqual(self.client.get(BASE + "admin/flags/").status_code, 403)
        self.client.force_authenticate(make_admin())
        listing = self.client.get(BASE + "admin/flags/?status=open").data["results"]
        self.assertEqual(len(listing), 1)
        self.assertNotIn("text", listing[0])
        self.assertEqual(listing[0]["level"], "crisis")
        flag_id = listing[0]["id"]
        detail = self.client.get(f"{BASE}admin/flags/{flag_id}/")
        self.assertEqual(detail.data["patient_email"], self.user.email)
        reviewed = self.client.post(f"{BASE}admin/flags/{flag_id}/review/")
        self.assertEqual(reviewed.data["status"], "reviewed")
