"""URL routes for the AI chat API (6.7), included under /api/v1/chat/."""

from django.urls import path

from apps.chat.api.views import (
    AdminFlagDetailView,
    AdminFlagReviewView,
    AdminFlagsView,
    ChatSOSView,
    CloseConversationView,
    ConversationDetailView,
    ConversationsView,
    NoticeView,
    PreferencesView,
    RetryView,
    SendMessageView,
)

app_name = "chat"

urlpatterns = [
    # Patients: the assistant ("Aida")
    path("notice/", NoticeView.as_view(), name="notice"),
    path("preferences/", PreferencesView.as_view(), name="preferences"),
    path("conversations/", ConversationsView.as_view(), name="conversations"),
    path(
        "conversations/<int:conversation_id>/",
        ConversationDetailView.as_view(),
        name="conversation-detail",
    ),
    path(
        "conversations/<int:conversation_id>/messages/",
        SendMessageView.as_view(),
        name="messages",
    ),
    path(
        "conversations/<int:conversation_id>/retry/",
        RetryView.as_view(),
        name="retry",
    ),
    path(
        "conversations/<int:conversation_id>/close/",
        CloseConversationView.as_view(),
        name="close",
    ),
    path(
        "conversations/<int:conversation_id>/sos/",
        ChatSOSView.as_view(),
        name="sos",
    ),
    # Admins: content-free safety flags
    path("admin/flags/", AdminFlagsView.as_view(), name="admin-flags"),
    path(
        "admin/flags/<int:flag_id>/",
        AdminFlagDetailView.as_view(),
        name="admin-flag-detail",
    ),
    path(
        "admin/flags/<int:flag_id>/review/",
        AdminFlagReviewView.as_view(),
        name="admin-flag-review",
    ),
]
