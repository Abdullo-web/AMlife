# Индексы pg_trgm для поиска по подстроке (только PostgreSQL), см. server/search_indexes.py
from django.db import migrations

from server.search_indexes import trigram_indexes

catalog_product_create, catalog_product_drop = trigram_indexes('catalog_product', ['title', 'description', 'city'])
catalog_service_create, catalog_service_drop = trigram_indexes('catalog_service', ['title', 'description', 'city'])


class Migration(migrations.Migration):

    dependencies = [('catalog', '0006_indexes')]

    operations = [
        migrations.RunPython(catalog_product_create, catalog_product_drop),
        migrations.RunPython(catalog_service_create, catalog_service_drop),
    ]
