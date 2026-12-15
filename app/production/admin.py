from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group, Permission, User


admin.site.unregister(Group)
admin.site.unregister(User)
admin.site.site_header = "Светоцех · Пользователи"
admin.site.site_title = "Управление пользователями"
admin.site.index_title = "Учётные записи"


@admin.register(User)
class AccountAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "email", "is_active")
    list_filter = ("is_active",)
    actions = None

    def has_module_permission(self, request):
        return request.user.is_superuser or (
            request.user.is_staff and request.user.groups.filter(name="Операторы пользователей").exists()
        )

    def has_view_permission(self, request, obj=None):
        return self.has_module_permission(request)

    has_add_permission = has_module_permission
    has_change_permission = has_view_permission

    def get_queryset(self, request):
        users = super().get_queryset(request)
        if request.user.is_superuser:
            return users
        # Не разрешаем менять пароли сотрудников и обладателей расширенных прав.
        extra = Permission.objects.exclude(
            content_type__app_label="production",
            codename__in=["view_product", "view_workcenter", "view_operation"],
        )
        privileged = Group.objects.filter(permissions__in=extra) | Group.objects.filter(name="Операторы пользователей")
        return (users.filter(is_staff=False, is_superuser=False, user_permissions=None)
                .exclude(pk=request.user.pk).exclude(groups__in=privileged).distinct())

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser or obj is None:
            return super().get_fieldsets(request, obj)
        return (
            (None, {"fields": ("username", "password", "is_active")}),
            ("Профиль", {"fields": ("first_name", "last_name", "email")}),
        )

    def has_delete_permission(self, request, obj=None):
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change and not request.user.is_superuser:
            obj.groups.add(Group.objects.get(name="Планировщик"))
