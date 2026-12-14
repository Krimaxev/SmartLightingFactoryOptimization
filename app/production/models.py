from django.db import models
from django.db.models import Q


class Product(models.Model):
    code = models.CharField("Код", max_length=24, unique=True)
    name = models.CharField("Изделие", max_length=120)
    stock = models.PositiveIntegerField("Остаток, шт.", default=0)

    def __str__(self):
        return f"{self.code} · {self.name}"

    class Meta:
        verbose_name = "изделие"
        verbose_name_plural = "изделия"


class WorkCenter(models.Model):
    name = models.CharField("Участок", max_length=100, unique=True)
    capacity = models.PositiveIntegerField("Доступно минут в неделю")

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = "участок"
        verbose_name_plural = "участки"


class Operation(models.Model):
    center = models.ForeignKey(WorkCenter, on_delete=models.CASCADE, related_name="operations")
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    minutes = models.DecimalField("Минут на изделие", max_digits=8, decimal_places=2)

    class Meta:
        verbose_name = "операция"
        verbose_name_plural = "нормы времени"
        constraints = [
            models.UniqueConstraint(fields=["center", "product"], name="one_rate_per_center_product"),
            models.CheckConstraint(condition=Q(minutes__gt=0), name="positive_minutes"),
        ]


class Calculation(models.Model):
    author = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    inputs = models.JSONField()
    result = models.JSONField()

    class Meta:
        ordering = ["-pk"]
