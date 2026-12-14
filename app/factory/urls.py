from django.contrib import admin
from django.contrib.auth import views
from django.urls import path

from production.views import dashboard, planning, result, history

urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("accounts/login/", views.LoginView.as_view(), name="login"),
    path("accounts/logout/", views.LogoutView.as_view(), name="logout"),
    path("planning/", planning, name="planning"),
    path("history/", history, name="history"),
    path("planning/<int:pk>/copy/", planning, name="copy"),
    path("planning/<int:pk>/", result, name="result"),
    path("planning/<int:pk>/export/", result, {"download": True}, name="export"),
    path("admin/", admin.site.urls),
]
