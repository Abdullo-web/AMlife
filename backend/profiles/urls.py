from rest_framework.routers import DefaultRouter
from .views import ProfileViewSet, FollowViewSet, FavoriteViewSet,ReviewViewSet

router = DefaultRouter()
router.register('profiles', ProfileViewSet, basename='profiles')
router.register('follows', FollowViewSet, basename='follows')
router.register('favorites', FavoriteViewSet, basename='favorites')
router.register('reviews', ReviewViewSet, basename='reviews')

from django.urls import path

from .verification import VerificationView

urlpatterns = router.urls + [
    path('verification/', VerificationView.as_view(), name='verification'),
]
