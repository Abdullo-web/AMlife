from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers

from .models import Block, Report

# На что можно пожаловаться: тип -> (модель, поле владельца или None для пользователя)
TARGETS = {
    'product': ('catalog.Product', 'owner_id'),
    'service': ('catalog.Service', 'owner_id'),
    'post': ('posts.Post', 'author_id'),
    'comment': ('posts.Comment', 'user_id'),
    'listing_comment': ('catalog.ListingComment', 'user_id'),
    'user': ('accounts.User', None),
}


class ReportSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=list(TARGETS))
    id = serializers.IntegerField(min_value=1)
    reason = serializers.ChoiceField(choices=Report.REASONS)
    text = serializers.CharField(max_length=1000, required=False, allow_blank=True)

    def validate(self, attrs):
        model_label, owner_field = TARGETS[attrs['type']]
        model = apps.get_model(model_label)
        target = model.objects.filter(pk=attrs['id']).first()
        if target is None:
            raise serializers.ValidationError({'id': 'Объект не найден — возможно, его уже удалили.'})

        owner_id = target.pk if owner_field is None else getattr(target, owner_field)
        if owner_id == self.context['request'].user.pk:
            raise serializers.ValidationError({'id': 'Нельзя пожаловаться на себя или своё.'})

        attrs['content_type'] = ContentType.objects.get_for_model(model)
        return attrs


class BlockSerializer(serializers.ModelSerializer):
    user = serializers.IntegerField(source='blocked_id', write_only=True, min_value=1)
    blocked = serializers.SerializerMethodField()

    class Meta:
        model = Block
        fields = ['id', 'user', 'blocked', 'created_at']
        read_only_fields = ['id', 'blocked', 'created_at']

    def get_blocked(self, obj):
        profile = getattr(obj.blocked, 'profile', None)
        request = self.context.get('request')
        avatar = profile.avatar.url if profile and profile.avatar else None
        if avatar and request:
            avatar = request.build_absolute_uri(avatar)
        return {
            'id': obj.blocked_id,
            'username': obj.blocked.username,
            'full_name': profile.full_name if profile else '',
            'avatar': avatar,
            'profile_id': profile.id if profile else None,
        }
