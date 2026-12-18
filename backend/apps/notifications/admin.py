from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "recipient",
        "actor",
        "event_type",
        "is_read",
        "created_at",
    )
    list_filter = ("event_type", "is_read", "created_at")
    search_fields = (
        "title",
        "message",
        "recipient__username",
        "recipient__email",
        "actor__username",
        "actor__email",
    )
    autocomplete_fields = ("recipient", "actor")
    readonly_fields = ("created_at", "read_at")

    def save_model(self, request, obj, form, change):
        if "is_read" in form.changed_data:
            obj.set_read(obj.is_read)
        super().save_model(request, obj, form, change)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("recipient", "actor")
