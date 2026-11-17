from rest_framework import serializers

from .models import Booking, WorkingHours


def person(user, request):
    profile = getattr(user, 'profile', None)
    avatar = profile.avatar.url if profile and profile.avatar else None
    if avatar and request:
        avatar = request.build_absolute_uri(avatar)
    return {
        'id': user.id,
        'username': user.username,
        'full_name': profile.full_name if profile else '',
        'avatar': avatar,
        'profile_id': profile.id if profile else None,
    }


class WorkingHoursSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkingHours
        fields = ['weekday', 'start', 'end']

    def validate(self, attrs):
        if attrs['start'] >= attrs['end']:
            raise serializers.ValidationError('Начало работы должно быть раньше конца.')
        return attrs


class BookingSettingsSerializer(serializers.Serializer):
    is_enabled = serializers.BooleanField()
    slot_minutes = serializers.IntegerField(min_value=15, max_value=480)
    days_ahead = serializers.IntegerField(min_value=1, max_value=60)
    hours = WorkingHoursSerializer(many=True)

    def validate_hours(self, value):
        days = [item['weekday'] for item in value]
        if len(days) != len(set(days)):
            raise serializers.ValidationError('Каждый день недели — один раз.')
        return value


class BookingCreateSerializer(serializers.Serializer):
    master = serializers.IntegerField(min_value=1)
    start = serializers.DateTimeField()
    service = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    comment = serializers.CharField(max_length=500, required=False, allow_blank=True)


class BookingSerializer(serializers.ModelSerializer):
    master = serializers.SerializerMethodField()
    client = serializers.SerializerMethodField()
    service = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ['id', 'master', 'client', 'service', 'start', 'end', 'status', 'comment', 'created_at']

    def get_master(self, obj):
        return person(obj.master, self.context.get('request'))

    def get_client(self, obj):
        return person(obj.client, self.context.get('request'))

    def get_service(self, obj):
        return {'id': obj.service_id, 'title': obj.service.title} if obj.service_id else None
