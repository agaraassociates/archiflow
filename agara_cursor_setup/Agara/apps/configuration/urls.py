from django.urls import path

from apps.configuration.views import SettingsView

urlpatterns = [
    path("", SettingsView.as_view(), name="settings"),
]
