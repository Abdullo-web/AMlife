from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import format_html

from .fraud import LABELS
from .models import Block, FraudFlag, Report

User = get_user_model()


def _owner(target):
    """Владелец объекта жалобы (для пользователя — он сам)."""
    if isinstance(target, User):
        return target
    for field in ('owner', 'author', 'user'):
        if hasattr(target, field):
            return getattr(target, field)
    return None


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ['id', 'created_at', 'status', 'reason', 'target_link', 'reports_on_target', 'reporter']
    list_filter = ['status', 'reason', 'content_type']
    search_fields = ['text', 'reporter__username']
    list_select_related = ['reporter', 'content_type']
    readonly_fields = ['reporter', 'content_type', 'object_id', 'target_link', 'created_at', 'resolved_at']
    actions = ['mark_resolved', 'mark_rejected', 'delete_targets', 'deactivate_owners']

    @admin.display(description='на что')
    def target_link(self, report):
        target = report.target
        if target is None:
            return f'{report.content_type.model} #{report.object_id} (уже удалён)'
        try:
            url = reverse(f'admin:{report.content_type.app_label}_{report.content_type.model}_change', args=[report.object_id])
            return format_html('<a href="{}">{}: {}</a>', url, report.content_type.model, str(target)[:60])
        except NoReverseMatch:
            return f'{report.content_type.model}: {str(target)[:60]}'

    @admin.display(description='всего жалоб')
    def reports_on_target(self, report):
        return Report.objects.filter(content_type=report.content_type, object_id=report.object_id).count()

    @admin.action(description='Приняты меры')
    def mark_resolved(self, request, queryset):
        queryset.update(status=Report.STATUS_RESOLVED, resolved_at=timezone.now())

    @admin.action(description='Отклонить (нарушения нет)')
    def mark_rejected(self, request, queryset):
        queryset.update(status=Report.STATUS_REJECTED, resolved_at=timezone.now())

    @admin.action(description='Удалить объекты жалоб (пользователей — отключить)')
    def delete_targets(self, request, queryset):
        done = 0
        for report in queryset:
            target = report.target
            if target is None:
                continue
            if isinstance(target, User):
                target.is_active = False
                target.save(update_fields=['is_active'])
            else:
                target.delete()
            done += 1
        queryset.update(status=Report.STATUS_RESOLVED, resolved_at=timezone.now())
        self.message_user(request, f'Обработано объектов: {done}', messages.SUCCESS)

    @admin.action(description='Отключить аккаунты нарушителей')
    def deactivate_owners(self, request, queryset):
        owners = {_owner(report.target) for report in queryset if report.target is not None}
        owners.discard(None)
        for user in owners:
            if user.is_staff:
                continue  # администраторов не отключаем
            user.is_active = False
            user.save(update_fields=['is_active'])
        queryset.update(status=Report.STATUS_RESOLVED, resolved_at=timezone.now())
        self.message_user(request, f'Отключено аккаунтов: {len([u for u in owners if not u.is_staff])}', messages.SUCCESS)


@admin.register(Block)
class BlockAdmin(admin.ModelAdmin):
    list_display = ['id', 'blocker', 'blocked', 'created_at']
    search_fields = ['blocker__username', 'blocked__username']
    list_select_related = ['blocker', 'blocked']


@admin.register(FraudFlag)
class FraudFlagAdmin(admin.ModelAdmin):
    """Подозрительное: сначала самое подозрительное. Ничего не удаляется без решения администратора."""

    list_display = ['id', 'score', 'status', 'reasons_text', 'target_link', 'author', 'created_at']
    list_filter = ['status', 'content_type']
    search_fields = ['author__username']
    list_select_related = ['author', 'content_type']
    readonly_fields = ['content_type', 'object_id', 'target_link', 'author', 'reasons_text', 'score', 'created_at']
    actions = ['mark_ok', 'remove_targets', 'deactivate_authors']

    @admin.display(description='признаки')
    def reasons_text(self, obj):
        return ', '.join(LABELS.get(code, code) for code in obj.reasons)

    @admin.display(description='что')
    def target_link(self, obj):
        target = obj.target
        if target is None:
            return f'{obj.content_type.model} #{obj.object_id} (уже удалён)'
        text = getattr(target, 'title', None) or getattr(target, 'text', '')[:80]
        try:
            url = reverse(f'admin:{obj.content_type.app_label}_{obj.content_type.model}_change', args=[obj.object_id])
            return format_html('<a href="{}">{}: {}</a>', url, obj.content_type.model, text)
        except NoReverseMatch:
            return f'{obj.content_type.model}: {text}'

    @admin.action(description='Нарушения нет')
    def mark_ok(self, request, queryset):
        queryset.update(status=FraudFlag.OK)

    @admin.action(description='Удалить объекты')
    def remove_targets(self, request, queryset):
        for obj in queryset:
            if obj.target is not None:
                obj.target.delete()
        queryset.update(status=FraudFlag.REMOVED)

    @admin.action(description='Отключить аккаунты авторов')
    def deactivate_authors(self, request, queryset):
        authors = {obj.author for obj in queryset if not obj.author.is_staff}
        for user in authors:
            user.is_active = False
            user.save(update_fields=['is_active'])
        queryset.update(status=FraudFlag.REMOVED)
        self.message_user(request, f'Отключено аккаунтов: {len(authors)}', messages.SUCCESS)
