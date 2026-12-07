"""Django admin for payment details (manual payments, 2026-12-06). Admins enter
where patients should send money; `is_demo` rows are shown as fake. The QR image
is checked by content and stored privately; patients get 5-minute links."""

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from apps.payments.models import PaymentMethodDetail
from core.files import PHOTO_KINDS, check_upload
from integrations.storage_client import client as storage

QR_FOLDER = "payment-qr"


class PaymentMethodDetailForm(forms.ModelForm):
    qr_image = forms.FileField(
        required=False, help_text="Optional QR code image (JPG, PNG, WEBP; 5 MB)."
    )
    remove_qr = forms.BooleanField(required=False, label="Remove the current QR")

    class Meta:
        model = PaymentMethodDetail
        fields = [
            "kind",
            "account_title",
            "account_number",
            "is_demo",
            "is_active",
            "sort_order",
        ]

    def clean_qr_image(self):
        upload = self.cleaned_data.get("qr_image")
        if not upload:
            return None
        try:
            return check_upload(
                upload,
                label="QR image",
                allowed=PHOTO_KINDS,
                max_mb=5,
                max_image_side=1000,
            )
        except ValidationError as exc:
            raise forms.ValidationError(exc.messages) from exc


@admin.register(PaymentMethodDetail)
class PaymentMethodDetailAdmin(admin.ModelAdmin):
    form = PaymentMethodDetailForm
    list_display = ["kind", "account_title", "is_demo", "is_active", "sort_order"]
    list_editable = ["is_active", "sort_order"]
    list_filter = ["is_active", "is_demo", "kind"]

    def save_model(self, request, obj, form, change):
        checked = form.cleaned_data.get("qr_image")
        old_key = obj.qr_key
        if checked is not None:
            obj.qr_key = storage.store_checked(checked, folder=QR_FOLDER)
        elif form.cleaned_data.get("remove_qr"):
            obj.qr_key = ""
        super().save_model(request, obj, form, change)
        if old_key and old_key != obj.qr_key:
            storage.delete_file(old_key)
