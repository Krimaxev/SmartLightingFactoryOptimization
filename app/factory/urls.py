from django.contrib import admin
from django.contrib.auth import views
from django.urls import path

from production.views import dashboard, planning, result, history, builder, clear_history, experiment, edit_factory

urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("accounts/login/", views.LoginView.as_view(), name="login"),
    path("accounts/logout/", views.LogoutView.as_view(), name="logout"),
    path("model/", builder, name="builder"),
    path("model/<int:pk>/", builder, name="edit_model"),
    path("planning/", planning, name="planning"),
    path("history/experiment/", experiment, name="experiment"),
    path("history/clear/", clear_history, name="clear_history"),
    path("history/", history, name="history"),
    path("planning/<int:pk>/copy/", planning, name="copy"),
    path("planning/<int:pk>/", result, name="result"),
    path("planning/<int:pk>/export/", result, {"download": True}, name="export"),
    path("factory/<str:kind>/new/", edit_factory, name="factory_new"),
    path("factory/<str:kind>/<int:pk>/", edit_factory, name="factory_edit"),
    path("admin/", admin.site.urls),
]
