from django.contrib import admin

from .models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ['id', 'recipient', 'actor', 'verb', 'is_read', 'updated_at']
    list_filter = ['verb', 'is_read']
    search_fields = ['recipient__username', 'actor__username']
    list_select_related = ['recipient', 'actor']
