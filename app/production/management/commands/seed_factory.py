from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction
from production.models import Operation, Product, WorkCenter


class Command(BaseCommand):
    help = "Добавить учебные справочники и группы просмотра без перезаписи данных"

    @transaction.atomic
    def handle(self, *args, **options):
        products = [
            Product.objects.get_or_create(code=code, defaults={"name": name})[0]
            for code, name in [("A1", "Лампочка E27 · 9 Вт"), ("B1", "Светильник · 36 Вт")]
        ]
        for name, count, rates in [
            ("Литьё", 1, ("0.8", None)),
            ("Лазерная резка", 1, (None, "2")),
            ("Гибка", 1, (None, "1.5")),
            ("Сборка", 6, ("3", "8")),
            ("Тестирование", 3, ("1", "3")),
            ("Упаковка", 2, ("1", "2")),
        ]:
            center, _ = WorkCenter.objects.get_or_create(
                name=name, defaults={"capacity": count * 4320}
            )
            for product, minutes in zip(products, rates):
                if minutes is not None:
                    Operation.objects.get_or_create(
                        center=center, product=product, defaults={"minutes": minutes}
                    )
        permissions = Permission.objects.filter(
            content_type__app_label="production",
            codename__in=["view_product", "view_workcenter", "view_operation"],
        )
        for name in ("Аналитик", "Планировщик"):
            group, created = Group.objects.get_or_create(name=name)
            if created:
                group.permissions.add(*permissions)
