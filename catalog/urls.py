from rest_framework.routers import DefaultRouter
from .views import CategoryViewSet, ListingCommentViewSet, ProductViewSet, SavedSearchViewSet, ServiceViewSet

router = DefaultRouter()

router.register('categories', CategoryViewSet, basename='categories')
router.register('services', ServiceViewSet, basename='services')
router.register('products', ProductViewSet, basename='products')
router.register('listing-comments', ListingCommentViewSet, basename='listing-comments')
router.register('saved-searches', SavedSearchViewSet, basename='saved-searches')

urlpatterns = router.urls
