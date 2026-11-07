from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import Block, Report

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
