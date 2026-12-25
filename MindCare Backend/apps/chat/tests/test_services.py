"""6.7 AI chat: service rules (docs/decisions.md, 2026-12-11). The AI service is
always mocked; nothing here reaches the network."""

import json
from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test import TestCase
from django.utils import timezone

from apps.audit.models import AccessLog, AuditResource
from apps.chat import services
from apps.chat.models import (
    NOTICE_VERSION,
    ChatMessage,
    ChatSafetyFlag,
    Conversation,
    ConversationStatus,
)
from apps.emergency.models import SOSEvent
from apps.notifications.models import Notification, NotificationType
from apps.reference.models import Country
from apps.relationships.services import accept_request, request_psychologist
from core.exceptions import DomainValidationError
from core.testing import make_admin, make_patient, make_psychologist
from integrations.ai_service import client

CHAT = "integrations.ai_service.client.chat"
OK = {"reply": "That sounds hard. Want to try a breathing exercise?", "safety": "none"}


def answer(**overrides):
    return {**OK, **overrides}


def raw_text(pk):
    with connection.cursor() as cursor:
        cursor.execute("SELECT text FROM chat_chatmessage WHERE id = %s", [pk])
        return cursor.fetchone()[0]


class ChatCase(TestCase):
    def setUp(self):
        self.profile = make_patient(full_name="Ayesha Khan")
        self.profile.country = Country.objects.get(code="PK")
        self.profile.save(update_fields=["country", "updated_at"])
        self.psych = make_psychologist()
        rel = request_psychologist(
            patient_user=self.profile.user, psychologist_id=self.psych.pk
        )
        accept_request(psychologist_user=self.psych.user, relationship_id=rel.pk)
        self.rel = rel
        self.admin = make_admin()
        services.accept_notice(patient_profile=self.profile, version=NOTICE_VERSION)
        self.conversation = services.start_conversation(patient_profile=self.profile)

    def send(self, text="I can't sleep at night.", response=None, **kwargs):
        with mock.patch(CHAT, return_value=response or OK) as call:
            with self.captureOnCommitCallbacks(execute=True):
                result = services.send_message(
                    patient_profile=self.profile,
                    conversation_id=kwargs.get("conversation_id", self.conversation.pk),
                    text=text,
                )
        return result, call


class NoticeAndConversationTests(ChatCase):
    def test_wrong_notice_version_is_refused(self):
        with self.assertRaises(DomainValidationError):
            services.accept_notice(patient_profile=self.profile, version="old")

    def test_chat_needs_the_notice(self):
        other = make_patient()
        with self.assertRaises(services.NoticeRequired):
            services.start_conversation(patient_profile=other)

    def test_new_conversation_closes_the_open_one(self):
        second = services.start_conversation(patient_profile=self.profile)
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.status, ConversationStatus.CLOSED)
        self.assertEqual(second.status, ConversationStatus.OPEN)

    def test_five_conversations_a_day(self):
        for _ in range(4):
            services.start_conversation(patient_profile=self.profile)
        with self.assertRaises(DomainValidationError):
            services.start_conversation(patient_profile=self.profile)

    def test_conversation_writes_are_audited(self):
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.CHAT_CONVERSATION,
                resource_id=str(self.conversation.pk),
            ).exists()
        )


class SendTests(ChatCase):
    def test_stores_both_messages_encrypted(self):
        (conversation, reply), _ = self.send()
        self.assertEqual(reply.text, OK["reply"])
        self.assertEqual(conversation.message_count, 2)
        user = ChatMessage.objects.get(conversation=conversation, role="user")
        self.assertTrue(user.answered)
        self.assertNotIn("sleep", raw_text(user.pk))
        self.assertNotIn("breathing", raw_text(reply.pk))
        self.assertEqual(
            AccessLog.objects.filter(resource_type=AuditResource.CHAT_MESSAGE).count(),
            2,
        )

    def test_payload_is_anonymous(self):
        _, call = self.send()
        kwargs = call.call_args.kwargs
        self.assertEqual(kwargs["token"], "test-service-token")
        payload = kwargs["payload"]
        self.assertEqual(
            payload["messages"], [{"role": "user", "text": "I can't sleep at night."}]
        )
        self.assertEqual(payload["tone"], "gentle")
        self.assertEqual(
            payload["context"], {"has_psychologist": True, "country": "PK"}
        )
        dumped = json.dumps(payload)
        for secret in (
            "Ayesha",
            "Khan",
            self.profile.user.email,
            self.profile.pseudonym,
        ):
            self.assertNotIn(secret, dumped)

    def test_history_is_the_last_ten_messages(self):
        for i in range(6):
            self.send(text=f"Message number {i}")
        _, call = self.send(text="Last one")
        messages = call.call_args.kwargs["payload"]["messages"]
        self.assertEqual(len(messages), 10)
        self.assertEqual(messages[-1]["text"], "Last one")

    def test_tone_is_sent(self):
        services.set_tone(patient_profile=self.profile, tone="direct")
        _, call = self.send()
        self.assertEqual(call.call_args.kwargs["payload"]["tone"], "direct")

    def test_invalid_text_is_refused(self):
        for text in ("", "   ", "<script>x</script>", "!!!", "a" * 1001):
            with self.subTest(text=text[:20]), self.assertRaises(DomainValidationError):
                self.send(text=text)
        self.assertFalse(ChatMessage.objects.exists())

    def test_closed_conversation_is_refused(self):
        services.close_conversation(
            patient_profile=self.profile, conversation_id=self.conversation.pk
        )
        with self.assertRaises(DomainValidationError):
            self.send()

    def test_conversation_closes_at_fifty_messages(self):
        for i in range(25):
            (conversation, _), _ = self.send(text=f"Message {i}")
        self.assertEqual(conversation.status, ConversationStatus.CLOSED)
        with self.assertRaises(DomainValidationError):
            self.send()

    def test_other_patients_conversation_is_not_found(self):
        other = make_patient()
        services.accept_notice(patient_profile=other, version=NOTICE_VERSION)
        with self.assertRaises(services.NotFound):
            services.send_message(
                patient_profile=other,
                conversation_id=self.conversation.pk,
                text="hello there",
            )

    def test_suggestions_are_filtered(self):
        (_, reply), _ = self.send(
            response=answer(
                suggestions=["bogus", "wellness:sleep", "Dr. Ali", "journal", "sos"]
            )
        )
        self.assertEqual(reply.suggestions, ["wellness:sleep", "journal"])


class UnavailableTests(ChatCase):
    def test_ai_down_keeps_the_message_and_retry_answers(self):
        with mock.patch(CHAT, side_effect=client.AIServiceUnavailable("HTTP 502")):
            with self.assertLogs("mindcare.chat", "WARNING") as logs:
                with self.assertRaises(services.AIChatUnavailable) as caught:
                    services.send_message(
                        patient_profile=self.profile,
                        conversation_id=self.conversation.pk,
                        text="Secret worry text",
                    )
        self.assertNotIn("Secret", "\n".join(logs.output))
        pending = ChatMessage.objects.get(pk=caught.exception.message_id)
        self.assertFalse(pending.answered)
        with self.assertRaises(DomainValidationError):
            self.send(text="Another message")
        with mock.patch(CHAT, return_value=OK):
            conversation, reply = services.retry_message(
                patient_profile=self.profile, conversation_id=self.conversation.pk
            )
        pending.refresh_from_db()
        self.assertTrue(pending.answered)
        self.assertEqual(conversation.message_count, 2)
        with self.assertRaises(DomainValidationError):
            services.retry_message(
                patient_profile=self.profile, conversation_id=self.conversation.pk
            )

    def test_malformed_answers_are_unavailable(self):
        for bad in (
            {"reply": "hi", "safety": "maybe"},
            {"reply": "", "safety": "none"},
            {"safety": "none"},
            ["not", "a", "dict"],
        ):
            conversation = services.start_conversation(patient_profile=self.profile)
            with self.subTest(bad=bad), mock.patch(CHAT, return_value=bad):
                with self.assertRaises(services.AIChatUnavailable):
                    services.send_message(
                        patient_profile=self.profile,
                        conversation_id=conversation.pk,
                        text="hello there",
                    )

    def test_long_reply_is_cut(self):
        (_, reply), _ = self.send(response=answer(reply="word " * 1000))
        self.assertLessEqual(len(reply.text), 4000)


class SafetyTests(ChatCase):
    def test_crisis_replaces_the_reply_flags_and_notifies(self):
        (_, reply), _ = self.send(
            response=answer(reply="Model text that must not be shown", safety="crisis")
        )
        self.assertEqual(reply.text, services.CRISIS_REPLY)
        self.assertEqual(reply.suggestions, ["sos", "psychologist"])
        flag = ChatSafetyFlag.objects.get()
        self.assertEqual(flag.level, "crisis")
        self.assertTrue(flag.psychologist_notified)
        psych_note = Notification.objects.get(recipient=self.psych.user)
        self.assertEqual(psych_note.type, NotificationType.CHAT_CRISIS)
        self.assertEqual(psych_note.target_id, self.rel.pk)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin, type=NotificationType.CHAT_CRISIS_ADMIN
            ).exists()
        )
        # The assistant never presses SOS for the patient.
        self.assertFalse(SOSEvent.objects.exists())

    def test_one_flag_per_conversation_and_cooldown(self):
        self.send(response=answer(safety="crisis"))
        self.send(response=answer(safety="crisis"))
        self.assertEqual(ChatSafetyFlag.objects.count(), 1)
        second = services.start_conversation(patient_profile=self.profile)
        self.send(response=answer(safety="crisis"), conversation_id=second.pk)
        self.assertEqual(ChatSafetyFlag.objects.count(), 2)
        self.assertEqual(
            Notification.objects.filter(recipient=self.psych.user).count(), 1
        )

    def test_concern_flags_quietly_and_suggests_the_psychologist(self):
        (_, reply), _ = self.send(
            response=answer(safety="concern", suggestions=["wellness:sleep", "journal"])
        )
        self.assertEqual(reply.text, OK["reply"])
        self.assertEqual(reply.suggestions, ["psychologist", "wellness:sleep"])
        self.assertEqual(ChatSafetyFlag.objects.get().level, "concern")
        self.assertFalse(Notification.objects.exists())

    def test_sos_from_chat_links_the_flag(self):
        self.send(response=answer(safety="crisis"))
        with self.captureOnCommitCallbacks(execute=True):
            event, resources = services.press_sos_from_chat(
                patient_profile=self.profile, conversation_id=self.conversation.pk
            )
        self.assertIsNotNone(event)
        self.assertEqual(ChatSafetyFlag.objects.get().sos_event, event)
        self.assertIn("message", resources)

    def test_deleting_the_conversation_keeps_the_flag(self):
        self.send(response=answer(safety="crisis"))
        services.delete_conversation(
            patient_profile=self.profile, conversation_id=self.conversation.pk
        )
        self.assertFalse(ChatMessage.objects.exists())
        self.assertIsNone(ChatSafetyFlag.objects.get().conversation)

    def test_admin_review(self):
        self.send(response=answer(safety="crisis"))
        flag = ChatSafetyFlag.objects.get()
        reviewed = services.review_flag(admin=self.admin, flag_id=flag.pk)
        self.assertEqual(reviewed.status, "reviewed")
        self.assertEqual(reviewed.reviewed_by, self.admin)
        self.assertTrue(
            AccessLog.objects.filter(
                resource_type=AuditResource.CHAT_SAFETY_FLAG, actor_id=self.admin.pk
            ).exists()
        )


class PurgeTests(ChatCase):
    def test_conversations_idle_for_30_days_are_deleted(self):
        self.send(response=answer(safety="concern"))
        fresh = services.start_conversation(patient_profile=self.profile)
        Conversation.objects.filter(pk=self.conversation.pk).update(
            updated_at=timezone.now() - timedelta(days=31)
        )
        self.assertEqual(services.purge_old_conversations(), 3)  # conv + 2 messages
        self.assertEqual(list(Conversation.objects.all()), [fresh])
        self.assertEqual(ChatSafetyFlag.objects.count(), 1)

    def test_run_maintenance_includes_the_purge(self):
        from apps.notifications.services import run_maintenance

        counts = run_maintenance(only=["chat_conversations"])
        self.assertEqual(counts["chat_conversations_deleted"], 0)


class ClientTests(TestCase):
    def test_chat_sends_the_service_token(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps(OK).encode()
        with mock.patch(
            "integrations.ai_service.client.urlopen", return_value=response
        ) as urlopen:
            result = client.chat(
                base_url="http://ai.invalid/",
                token="secret",
                payload={"messages": []},
                timeout=5,
            )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://ai.invalid/chat")
        self.assertEqual(request.get_header("X-service-token"), "secret")
        self.assertEqual(result, OK)
