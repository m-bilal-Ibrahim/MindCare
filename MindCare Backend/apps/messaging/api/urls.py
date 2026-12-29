"""URL routes for the messaging API, included under /api/v1/messaging/."""

from django.urls import path

from apps.messaging.api import views

app_name = "messaging"

CONV = "conversations/<int:conversation_id>/"
ENQ = "enquiries/<int:enquiry_id>/"

urlpatterns = [
    path("conversations/", views.ConversationListView.as_view(), name="conversations"),
    path(CONV, views.ConversationDetailView.as_view(), name="conversation"),
    path(CONV + "messages/", views.MessagesView.as_view(), name="messages"),
    path(
        CONV + "messages/<int:message_id>/",
        views.MessageDetailView.as_view(),
        name="message",
    ),
    path(CONV + "read/", views.MarkReadView.as_view(), name="read"),
    path("enquiries/", views.EnquiriesView.as_view(), name="enquiries"),
    path(ENQ, views.EnquiryDetailView.as_view(), name="enquiry"),
    path(
        ENQ + "messages/", views.EnquiryMessagesView.as_view(), name="enquiry-messages"
    ),
    path(ENQ + "decline/", views.DeclineEnquiryView.as_view(), name="enquiry-decline"),
    path(ENQ + "block/", views.BlockEnquiryView.as_view(), name="enquiry-block"),
    path(
        ENQ + "care-request/",
        views.EnquiryCareRequestView.as_view(),
        name="enquiry-care-request",
    ),
    path("unread-count/", views.UnreadCountView.as_view(), name="unread-count"),
]
