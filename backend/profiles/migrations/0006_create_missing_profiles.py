from django.db import migrations


def create_missing_profiles(apps, schema_editor):
    """
    Создаёт профиль пользователям, у которых его нет.
    Ничего не удаляет и не меняет существующие профили.
    """
    User = apps.get_model('accounts', 'User')
    Profile = apps.get_model('profiles', 'Profile')

    for user in User.objects.filter(profile__isnull=True):
        Profile.objects.create(user=user, full_name=user.username)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0002_user_username'),
        ('profiles', '0005_review'),
    ]

    operations = [
        # Обратная операция ничего не делает: созданные профили остаются
        migrations.RunPython(create_missing_profiles, migrations.RunPython.noop),
    ]
