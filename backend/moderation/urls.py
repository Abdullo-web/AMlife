from rest_framework.routers import DefaultRouter

from .views import BlockViewSet, ReportViewSet

router = DefaultRouter()
router.register('reports', ReportViewSet, basename='reports')
router.register('blocks', BlockViewSet, basename='blocks')

urlpatterns = router.urls
