from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = ['id', 'verb', 'actor', 'text', 'url', 'is_read', 'created_at', 'updated_at']

    def get_actor(self, obj):
        profile = getattr(obj.actor, 'profile', None)
        request = self.context.get('request')
        avatar = profile.avatar.url if profile and profile.avatar else None
        if avatar and request:
            avatar = request.build_absolute_uri(avatar)
        return {
            'id': obj.actor_id,
            'username': obj.actor.username,
            'full_name': profile.full_name if profile else '',
            'avatar': avatar,
        }
