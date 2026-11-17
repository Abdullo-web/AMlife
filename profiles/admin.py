from django.contrib import admin, messages
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import Profile, Follow, Favorite, Review, VerificationRequest


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'full_name', 'account_type', 'is_verified', 'city', 'created_at')
    list_filter = ('account_type', 'is_verified', 'city')
    search_fields = ('full_name', 'user__username')


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ('id', 'follower', 'following', 'created_at')


@admin.register(Favorite)
class FavoriteAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'content_type', 'object_id', 'created_at')
    list_filter = ('content_type',)


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'author', 'profile', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(VerificationRequest)
class VerificationRequestAdmin(admin.ModelAdmin):
    """Проверка продавцов: открыть документ → «Одобрить» или «Отклонить»."""

    list_display = ('id', 'user', 'account_type', 'status', 'created_at', 'document_link')
    list_filter = ('status',)
    search_fields = ('user__username', 'user__profile__full_name')
    list_select_related = ('user__profile',)
    readonly_fields = ('user', 'document_link', 'note', 'created_at', 'reviewed_at')
    fields = ('user', 'document_link', 'note', 'status', 'admin_comment', 'created_at', 'reviewed_at')
    actions = ('approve', 'reject')

    @admin.display(description='тип')
    def account_type(self, obj):
        return obj.user.profile.get_account_type_display()

    @admin.display(description='документ')
    def document_link(self, obj):
        if not obj.pk or not obj.document:
            return '—'
        url = reverse('admin:profiles_verificationrequest_document', args=[obj.pk])
        return format_html('<a href="{}" target="_blank" rel="noopener">Открыть документ</a>', url)

    def get_urls(self):
        # Документ отдаётся только через админку и только сотрудникам
        custom = [path(
            '<int:pk>/document/',
            self.admin_site.admin_view(self.document_view),
            name='profiles_verificationrequest_document',
        )]
        return custom + super().get_urls()

    def document_view(self, request, pk):
        if not self.has_view_permission(request):
            raise Http404
        obj = get_object_or_404(VerificationRequest, pk=pk)
        try:
            response = FileResponse(obj.document.open('rb'))
        except FileNotFoundError:
            raise Http404('Файл не найден')
        response['Cache-Control'] = 'private, no-store'
        response['X-Content-Type-Options'] = 'nosniff'
        return response

    def save_model(self, request, obj, form, change):
        # Статус поменяли вручную в карточке заявки — применяем так же, как действия
        super().save_model(request, obj, form, change)
        if change and 'status' in form.changed_data:
            apply_decision(request, obj)

    @admin.action(description='Одобрить — выдать значок «Проверенный продавец»')
    def approve(self, request, queryset):
        for obj in queryset:
            obj.status = VerificationRequest.APPROVED
            obj.save(update_fields=['status'])
            apply_decision(request, obj)
        self.message_user(request, f'Одобрено: {queryset.count()}', messages.SUCCESS)

    @admin.action(description='Отклонить')
    def reject(self, request, queryset):
        for obj in queryset:
            obj.status = VerificationRequest.REJECTED
            obj.save(update_fields=['status'])
            apply_decision(request, obj)
        self.message_user(request, f'Отклонено: {queryset.count()}', messages.WARNING)


def apply_decision(request, obj):
    """Значок в профиле и уведомление продавцу."""
    from notifications.models import Notification
    from notifications.services import notify

    now = timezone.now()
    VerificationRequest.objects.filter(pk=obj.pk).update(reviewed_at=now)
    profile = obj.user.profile
    approved = obj.status == VerificationRequest.APPROVED
    if obj.status in (VerificationRequest.APPROVED, VerificationRequest.REJECTED):
        profile.is_verified = approved
        profile.verified_at = now if approved else None
        profile.save(update_fields=['is_verified', 'verified_at'])
        notify(
            obj.user, request.user, Notification.VERIFICATION, f'verification:{obj.pk}',
            'Вы — проверенный продавец ✔' if approved else f'Заявка отклонена. {obj.admin_comment}'.strip(),
            f'/users/{profile.pk}' if approved else '/profile/edit',
        )
