from django.contrib import admin
from django.urls import path
from django.views.generic import RedirectView

from registration import views

urlpatterns = [
    path("", RedirectView.as_view(url="/admin/", permanent=False), name="root_redirect"),
    path("register/", views.index, name="index"),
    path("admin/", admin.site.urls),
    path("api/me/", views.api_me, name="api_me"),
    path("api/register/", views.api_register, name="api_register"),
]
