from rest_framework.routers import DefaultRouter
from .views import PostViewSet, LikeViewSet, CommentViewSet

router = DefaultRouter()

router.register('posts', PostViewSet, basename='posts')
router.register('likes', LikeViewSet, basename='likes')
router.register('comments', CommentViewSet, basename='comments')

urlpatterns = router.urls