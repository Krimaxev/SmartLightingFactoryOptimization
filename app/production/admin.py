from django.contrib import admin
from .models import Operation, Product, WorkCenter


class OperationInline(admin.TabularInline):
    model = Operation
    extra = 0


@admin.register(WorkCenter)
class CenterAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity")
    inlines = [OperationInline]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "stock")
