from django.contrib.auth.models import Group, Permission, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Разрешить сотруднику добавление и изменение справочников цеха"

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, *args, username, **options):
        try:
            user = User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            raise CommandError("Активный пользователь не найден.")
        codes = [f"{action}_{model}" for model in ("product", "workcenter", "operation")
                 for action in ("view", "add", "change")]
        permissions = Permission.objects.filter(
            content_type__app_label="production", codename__in=codes
        )
        if permissions.count() != len(codes):
            raise CommandError("Сначала выполните миграции.")
        group, _ = Group.objects.get_or_create(name="Редактор справочников")
        if group.permissions.exclude(pk__in=permissions).exists():
            raise CommandError("У группы есть дополнительные права. Доступ не выдан.")
        group.permissions.add(*permissions)
        user.groups.add(group)
