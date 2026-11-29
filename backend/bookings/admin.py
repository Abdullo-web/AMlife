from django.contrib import admin

from .models import Booking, BookingSettings, WorkingHours


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ['id', 'master', 'client', 'start', 'status', 'service']
    list_filter = ['status']
    search_fields = ['master__username', 'client__username']
    list_select_related = ['master', 'client', 'service']


admin.site.register(BookingSettings)
admin.site.register(WorkingHours)
