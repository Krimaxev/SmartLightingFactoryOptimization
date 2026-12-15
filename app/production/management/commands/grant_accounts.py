from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Назначить роль управления обычными учётными записями"

    def add_arguments(self, parser):
        parser.add_argument("username")

    @transaction.atomic
    def handle(self, *args, username, **options):
        manager = User.objects.filter(username=username, is_active=True).first()
        if not manager or not Group.objects.filter(name="Планировщик").exists():
            raise CommandError("Проверьте пользователя и выполните seed_factory.")
        role, _ = Group.objects.get_or_create(name="Операторы пользователей")
        if role.permissions.exists():
            raise CommandError("Роль уже содержит посторонние права.")
        manager.groups.add(role)
        manager.is_staff = True
        manager.save(update_fields=["is_staff"])
