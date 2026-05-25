from rest_framework import routers

from .views import DuelViewSet

router = routers.DefaultRouter()
router.register('duels', DuelViewSet, basename='duels')

urlpatterns = router.urls
