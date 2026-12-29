from django.contrib import admin

from apps.contact.models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    """Read only, super-admins (the ordinary admin group has no permission)."""

    list_display = ["id", "topic", "created_at"]
    list_filter = ["topic"]
    fields = ["name", "email", "topic", "message", "created_at"]
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
