from rest_framework.routers import DefaultRouter
from django.urls import path

from .views import (
    CategoryViewSet, ListingCommentViewSet, ProductViewSet, SavedSearchViewSet, ServiceViewSet,
    price_hint_view, recommendations_view,
)

router = DefaultRouter()

router.register('categories', CategoryViewSet, basename='categories')
router.register('services', ServiceViewSet, basename='services')
router.register('products', ProductViewSet, basename='products')
router.register('listing-comments', ListingCommentViewSet, basename='listing-comments')
router.register('saved-searches', SavedSearchViewSet, basename='saved-searches')

urlpatterns = router.urls + [
    path('price-hint/', price_hint_view, name='price-hint'),
    path('recommendations/', recommendations_view, name='recommendations'),
]
