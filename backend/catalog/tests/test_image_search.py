"""
Тесты поиска по фото.

FakeClipTests — быстрые: вместо нейросети CLIP вектор строится по среднему
цвету картинки. Проверяют всю логику: загрузку, Celery-задачу, статусы,
сохранение векторов, сортировку, ошибки.

RealClipTests — с настоящей моделью CLIP. Пропускаются, если модель не скачана.
"""

from unittest import skipUnless
from unittest.mock import patch

import numpy as np
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw
from rest_framework.test import APITestCase

from posts.models import Post
from server.test_utils import (
    EagerCeleryMixin, create_user, auth_client, make_image, temp_media,
)
from catalog import image_search
from catalog.image_search import ModelNotLoadedError, update_object_embedding
from catalog.models import Category, Product, Service, ImageEmbeddingModel


READY = ImageEmbeddingModel.EMBEDDING_READY
PENDING = ImageEmbeddingModel.EMBEDDING_PENDING
FAILED = ImageEmbeddingModel.EMBEDDING_FAILED
NO_IMAGE = ImageEmbeddingModel.EMBEDDING_NONE


def fake_clip(image):
    """Вместо CLIP: вектор = средний цвет картинки (длиной 1)."""
    vector = np.array(image.convert('RGB').resize((8, 8)), dtype=np.float32).mean(axis=(0, 1))
    vector = vector + 1.0
    return vector / np.linalg.norm(vector)


@temp_media
@patch('catalog.image_search.get_image_embedding', side_effect=fake_clip)
class FakeClipTests(EagerCeleryMixin, APITestCase):

    def setUp(self):
        super().setUp()
        self.shop = create_user('shop', account_type='shop')
        self.master = create_user('master', account_type='master')
        self.category = Category.objects.create(name='Разное')

    def create_product(self, color, title=None):
        """Создаёт товар с фото и выполняет фоновую задачу (как Celery после commit)."""
        with self.captureOnCommitCallbacks(execute=True):
            return Product.objects.create(
                owner=self.shop, category=self.category,
                title=title or f'Товар {color}', description='Описание', price='10.50',
                city='Dushanbe', image=make_image(f'{color}.png', color),
            )

    def search(self, color='red', **data):
        data.setdefault('image', make_image('query.png', color))
        return self.client.post('/api/search/image/', data, format='multipart')

    # 9. Загрузка фотографии: вектор считается в фоне и сохраняется

    def test_upload_photo_creates_embedding(self, mock_clip):
        with self.captureOnCommitCallbacks(execute=True):
            response = auth_client(self.shop).post('/api/products/', {
                'category': self.category.id, 'title': 'Кран', 'description': 'd',
                'price': '5', 'image': make_image('a.png', 'red'),
            }, format='multipart')

        self.assertEqual(response.status_code, 201)
        product = Product.objects.get(id=response.data['id'])
        self.assertEqual(product.embedding_status, READY)
        self.assertEqual(len(product.image_embedding), 3)

    def test_object_without_photo(self, mock_clip):
        product = Product.objects.create(
            owner=self.shop, category=self.category, title='Без фото', description='d', price=1
        )
        self.assertEqual(product.embedding_status, NO_IMAGE)
        mock_clip.assert_not_called()

    # 10–12. Поиск похожих Product, Service, Post

    def test_search_finds_similar_product(self, mock_clip):
        red = self.create_product('red')
        self.create_product('blue')

        response = self.search('red')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['complete'])

        first = response.data['results'][0]
        self.assertEqual(first['type'], 'product')
        self.assertEqual(first['id'], red.id)
        self.assertEqual(first['title'], 'Товар red')
        self.assertEqual(first['description'], 'Описание')
        self.assertEqual(first['price'], '10.50')
        self.assertEqual(first['city'], 'Dushanbe')
        self.assertTrue(first['image'].startswith('http://testserver/media/products/'))

        # Отсортировано по убыванию сходства
        scores = [item['similarity'] for item in response.data['results']]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertAlmostEqual(scores[0], 1.0, places=3)

    def test_search_finds_similar_service(self, mock_clip):
        self.create_product('blue')
        with self.captureOnCommitCallbacks(execute=True):
            service = Service.objects.create(
                owner=self.master, category=self.category, title='Сантехник',
                description='Чиню', image=make_image('s.png', 'green'),
            )

        response = self.search('green')
        first = response.data['results'][0]
        self.assertEqual((first['type'], first['id']), ('service', service.id))
        self.assertIsNone(first['price'])  # у услуги цена не указана

        response = self.search('green', type='service')
        self.assertEqual([item['type'] for item in response.data['results']], ['service'])

    def test_search_finds_similar_post(self, mock_clip):
        self.create_product('red')
        with self.captureOnCommitCallbacks(execute=True):
            post = Post.objects.create(
                author=self.shop, title='Пост', description='Текст', image=make_image('p.png', 'yellow')
            )

        response = self.search('yellow')
        first = response.data['results'][0]
        self.assertEqual((first['type'], first['id']), ('post', post.id))
        self.assertIsNone(first['price'])
        self.assertIsNone(first['city'])

    # Векторы считаются один раз, а не при каждом поиске

    def test_embeddings_are_not_recomputed_on_search(self, mock_clip):
        self.create_product('red')
        self.create_product('blue')
        calls_after_upload = mock_clip.call_count  # 2 — по одному на фото

        self.search('red')
        self.search('blue')

        # Каждый поиск считает вектор только для фото из запроса
        self.assertEqual(mock_clip.call_count, calls_after_upload + 2)

    # Пока фото обрабатывается, поиск честно говорит, что результат неполный

    def test_pending_photos_are_reported(self, mock_clip):
        self.create_product('red')

        # Фото загружено, но задача ещё не выполнена (нет captureOnCommitCallbacks)
        pending = Product.objects.create(
            owner=self.shop, category=self.category, title='Новый', description='d',
            price=1, image=make_image('n.png', 'red'),
        )
        self.assertEqual(pending.embedding_status, PENDING)

        response = self.search('red')
        self.assertEqual(response.data['pending'], 1)
        self.assertFalse(response.data['complete'])
        self.assertNotIn(pending.id, [item['id'] for item in response.data['results']])

    # Замена фото: старый вектор сбрасывается, считается новый

    def test_changed_photo_gets_new_embedding(self, mock_clip):
        product = self.create_product('red')
        old_embedding = product.image_embedding

        with self.captureOnCommitCallbacks(execute=True):
            response = auth_client(self.shop).patch(
                f'/api/products/{product.id}/', {'image': make_image('new.png', 'blue')},
                format='multipart'
            )
        self.assertEqual(response.status_code, 200)

        product.refresh_from_db()
        self.assertEqual(product.embedding_status, READY)
        self.assertNotEqual(product.image_embedding, old_embedding)

        results = self.search('blue').data['results']
        self.assertEqual(results[0]['id'], product.id)

    def test_editing_text_keeps_embedding(self, mock_clip):
        product = self.create_product('red')
        calls = mock_clip.call_count

        with self.captureOnCommitCallbacks(execute=True):
            auth_client(self.shop).patch(f'/api/products/{product.id}/', {'title': 'Новое'}, format='json')

        product.refresh_from_db()
        self.assertEqual(product.embedding_status, READY)
        self.assertEqual(mock_clip.call_count, calls)

    def test_old_task_does_not_overwrite_new_photo(self, mock_clip):
        product = self.create_product('red')
        stale_copy = Product.objects.get(id=product.id)

        # Пока "старая задача" ждала, фото поменяли
        product.image = make_image('new.png', 'blue')
        product.save()

        update_object_embedding(stale_copy)  # считает вектор старого фото
        product.refresh_from_db()
        self.assertEqual(product.embedding_status, PENDING)
        self.assertIsNone(product.image_embedding)

    def test_broken_photo_gets_failed_status(self, mock_clip):
        product = self.create_product('red')
        Product.objects.filter(id=product.id).update(embedding_status=PENDING, image_embedding=None)
        product.refresh_from_db()

        with open(product.image.path, 'wb') as file:
            file.write(b'not an image')

        update_object_embedding(product)
        product.refresh_from_db()
        self.assertEqual(product.embedding_status, FAILED)
        self.assertEqual(self.search('red').data['failed'], 1)

    def test_queue_down_keeps_pending(self, mock_clip):
        with patch('catalog.tasks.compute_image_embedding.delay', side_effect=ConnectionError('нет Redis')):
            product = self.create_product('red')

        product.refresh_from_db()
        self.assertEqual(product.embedding_status, PENDING)

    def test_model_missing_in_task_keeps_pending(self, mock_clip):
        mock_clip.side_effect = ModelNotLoadedError('нет файла')
        product = Product.objects.create(
            owner=self.shop, category=self.category, title='x', description='d',
            price=1, image=make_image('a.png', 'red'),
        )
        with self.assertRaises(ModelNotLoadedError):
            update_object_embedding(product)

        product.refresh_from_db()
        self.assertEqual(product.embedding_status, PENDING)

    # 13. Некорректные файлы и запросы

    def test_invalid_requests(self, mock_clip):
        self.assertEqual(self.client.post('/api/search/image/', {}, format='multipart').status_code, 400)

        not_image = SimpleUploadedFile('a.jpg', b'hello', 'image/jpeg')
        self.assertEqual(self.search(image=not_image).status_code, 400)

        gif = make_image('a.gif', image_format='GIF')
        self.assertEqual(self.search(image=gif).status_code, 400)

        self.assertEqual(self.search(type='user').status_code, 400)

        with patch('catalog.image_search_views.MAX_SEARCH_IMAGE_MB', 0):
            self.assertEqual(self.search().status_code, 400)

    def test_model_not_loaded_returns_503(self, mock_clip):
        mock_clip.side_effect = ModelNotLoadedError('нет файла')
        self.assertEqual(self.search().status_code, 503)


def clip_is_available():
    try:
        image_search.get_clip_model()
        return True
    except ModelNotLoadedError:
        return False
    except Exception:
        return False


def draw(shape, color, size=224, offset=0):
    """Простая картинка: фигура на белом фоне."""
    image = Image.new('RGB', (size, size), 'white')
    pen = ImageDraw.Draw(image)
    a, b = 40 + offset, 184 + offset

    if shape == 'circle':
        pen.ellipse([a, a, b, b], fill=color)
    elif shape == 'stripes':
        for x in range(0, size, 32):
            pen.rectangle([x + offset, 0, x + offset + 14, size], fill=color)
    elif shape == 'triangle':
        pen.polygon([(size // 2, a), (a, b), (b, b)], fill=color)

    return image


def as_upload(image, name):
    import io
    buffer = io.BytesIO()
    image.save(buffer, 'PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), 'image/png')


@temp_media
@skipUnless(clip_is_available(), 'Модель CLIP не скачана — тесты с настоящей моделью пропущены')
class RealClipTests(EagerCeleryMixin, APITestCase):
    """Настоящая модель CLIP: каждая фигура должна найти саму себя первой."""

    def setUp(self):
        super().setUp()
        shop = create_user('shop', account_type='shop')
        master = create_user('master', account_type='master')
        category = Category.objects.create(name='Разное')

        with self.captureOnCommitCallbacks(execute=True):
            self.product = Product.objects.create(
                owner=shop, category=category, title='Красный круг', description='d',
                price=1, image=as_upload(draw('circle', 'red'), 'circle.png'),
            )
            self.service = Service.objects.create(
                owner=master, category=category, title='Синие полосы', description='d',
                image=as_upload(draw('stripes', 'blue'), 'stripes.png'),
            )
            self.post = Post.objects.create(
                author=shop, title='Зелёный треугольник', description='d',
                image=as_upload(draw('triangle', 'green'), 'triangle.png'),
            )

    def search_top(self, image):
        response = self.client.post(
            '/api/search/image/', {'image': as_upload(image, 'q.png')}, format='multipart'
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data['complete'])
        self.assertEqual(response.data['count'], 3)
        return response.data['results']

    def test_embeddings_saved(self):
        for obj in (self.product, self.service, self.post):
            obj.refresh_from_db()
            self.assertEqual(obj.embedding_status, READY)
            self.assertEqual(len(obj.image_embedding), 512)

    def test_finds_product(self):
        results = self.search_top(draw('circle', 'red', offset=10))
        self.assertEqual((results[0]['type'], results[0]['id']), ('product', self.product.id))
        self.assertGreater(results[0]['similarity'], results[1]['similarity'])

    def test_finds_service(self):
        results = self.search_top(draw('stripes', 'blue', offset=6))
        self.assertEqual((results[0]['type'], results[0]['id']), ('service', self.service.id))

    def test_finds_post(self):
        results = self.search_top(draw('triangle', 'green', offset=8))
        self.assertEqual((results[0]['type'], results[0]['id']), ('post', self.post.id))
