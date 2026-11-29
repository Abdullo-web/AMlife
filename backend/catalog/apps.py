from django.apps import AppConfig


class CatalogConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'catalog'

    def ready(self):
        # Сброс кеша каталога при изменении товаров, услуг, категорий
        from . import signals  # noqa: F401
