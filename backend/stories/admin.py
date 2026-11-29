from django.contrib import admin

from .models import Story


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ['id', 'author', 'caption', 'created_at', 'expires_at']
    search_fields = ['author__username', 'caption']
    list_select_related = ['author']
