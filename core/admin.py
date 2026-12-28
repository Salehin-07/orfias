from django.contrib import admin
from .models import Order, OrderItem, Product

admin.site.register(Product, list_display=["name", "price", "stock", "active"], search_fields=["name"])


class Items(admin.TabularInline):
    model, extra = OrderItem, 0


admin.site.register(Order, list_display=["pk", "name", "phone", "status", "created"], inlines=[Items], readonly_fields=["status"])
