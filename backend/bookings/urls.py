from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import BookingSettingsView, BookingViewSet, MasterBookingInfoView, MasterSlotsView

router = DefaultRouter()
router.register('bookings', BookingViewSet, basename='bookings')

urlpatterns = router.urls + [
    path('booking/settings/', BookingSettingsView.as_view(), name='booking-settings'),
    path('masters/<int:user_id>/booking/', MasterBookingInfoView.as_view(), name='master-booking'),
    path('masters/<int:user_id>/slots/', MasterSlotsView.as_view(), name='master-slots'),
]
