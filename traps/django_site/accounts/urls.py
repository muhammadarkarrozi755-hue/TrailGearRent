from django.urls import include, path
from rest_framework.routers import DefaultRouter

from accounts.views import UserViewSet

router = DefaultRouter(trailing_slash=True)
router.register("users", UserViewSet, basename="users")

urlpatterns = [path("", include(router.urls))]
