from django.contrib import admin
from .models import Category, Service, Product


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'created_at')
    search_fields = ('name',)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'owner', 'category', 'price', 'city', 'created_at')
    list_filter = ('category', 'city')
    search_fields = ('title', 'description')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'owner', 'category', 'price', 'city', 'created_at')
    list_filter = ('category', 'city')
    search_fields = ('title', 'description')
