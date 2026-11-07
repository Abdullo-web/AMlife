from django.db import migrations


def set_status(apps, schema_editor):
    """
    Выставляет статус фото у уже существующих товаров, услуг и постов:
    есть вектор -> ready, есть фото без вектора -> pending, нет фото -> none.
    Сами фото и векторы не меняются.
    """
    for app_label, model_name in [
        ('catalog', 'Product'),
        ('catalog', 'Service'),
        ('posts', 'Post'),
    ]:
        model = apps.get_model(app_label, model_name)

        model.objects.exclude(image_embedding=None).update(embedding_status='ready')
        model.objects.filter(image_embedding=None).exclude(image='').exclude(
            image=None
        ).update(embedding_status='pending')


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0004_product_embedding_status_service_embedding_status'),
        ('posts', '0005_post_embedding_status'),
    ]

    operations = [
        migrations.RunPython(set_status, migrations.RunPython.noop),
    ]
