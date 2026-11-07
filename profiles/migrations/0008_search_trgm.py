# Индексы pg_trgm для поиска по подстроке (только PostgreSQL), см. server/search_indexes.py
from django.db import migrations

from server.search_indexes import trigram_indexes

profiles_profile_create, profiles_profile_drop = trigram_indexes('profiles_profile', ['full_name', 'bio', 'city'])
accounts_user_create, accounts_user_drop = trigram_indexes('accounts_user', ['username'])


class Migration(migrations.Migration):

    dependencies = [('profiles', '0007_indexes'), ('accounts', '0004_user_last_seen')]

    operations = [
        migrations.RunPython(profiles_profile_create, profiles_profile_drop),
        migrations.RunPython(accounts_user_create, accounts_user_drop),
    ]
