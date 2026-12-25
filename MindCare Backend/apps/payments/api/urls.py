"""URL routes for the payments API, included under /api/v1/payments/."""

from django.urls import path

from apps.payments.api import views

app_name = "payments"

urlpatterns = [
    path("", views.PatientPaymentsView.as_view(), name="history"),
    path("summary/", views.SummaryView.as_view(), name="summary"),
    path("<int:payment_id>/", views.PatientPaymentDetailView.as_view(), name="detail"),
    path(
        "sessions/<int:session_id>/checkout/",
        views.CheckoutView.as_view(),
        name="checkout",
    ),
    path("instructions/", views.InstructionsView.as_view(), name="instructions"),
    path(
        "sessions/<int:session_id>/manual/",
        views.ManualStartView.as_view(),
        name="manual",
    ),
    path("<int:payment_id>/proof/", views.ProofUploadView.as_view(), name="proof"),
    path(
        "sessions/<int:session_id>/refresh/",
        views.RefreshView.as_view(),
        name="refresh",
    ),
    path("psychologist/earnings/", views.EarningsView.as_view(), name="earnings"),
    path("admin/", views.AdminPaymentsView.as_view(), name="admin"),
    path(
        "admin/<int:payment_id>/refund/",
        views.AdminRefundView.as_view(),
        name="admin-refund",
    ),
    path(
        "admin/<int:payment_id>/proof/",
        views.AdminProofView.as_view(),
        name="admin-proof",
    ),
    path(
        "admin/<int:payment_id>/confirm/",
        views.AdminConfirmView.as_view(),
        name="admin-confirm",
    ),
    path(
        "admin/<int:payment_id>/reject/",
        views.AdminRejectView.as_view(),
        name="admin-reject",
    ),
    path("stripe/webhook/", views.StripeWebhookView.as_view(), name="stripe-webhook"),
    path("return/", views.ReturnView.as_view(), name="return"),
]
