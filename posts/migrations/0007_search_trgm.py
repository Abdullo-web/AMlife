# Индексы pg_trgm для поиска по подстроке (только PostgreSQL), см. server/search_indexes.py
from django.db import migrations

from server.search_indexes import trigram_indexes

posts_post_create, posts_post_drop = trigram_indexes('posts_post', ['title', 'description'])


class Migration(migrations.Migration):

    dependencies = [('posts', '0006_indexes')]

    operations = [
        migrations.RunPython(posts_post_create, posts_post_drop),
    ]
