"""
Проверка N+1: число SQL-запросов у списков не должно расти вместе с числом объектов.
Для каждого списка считаем запросы при 2 и при 8 объектах — должно быть одинаково.
"""

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from catalog.models import Category, Product, Service
from chat.models import Conversation, Message
from posts.models import Comment, Like, Post
from profiles.models import Favorite, Follow, Review
from server.test_utils import auth_client, create_user, in_memory_channels, flush_test_redis


@in_memory_channels
class NoNPlusOneTests(APITestCase):

    def setUp(self):
        flush_test_redis()
        self.me = create_user('me', account_type='shop')
        self.client = auth_client(self.me)
        self.category = Category.objects.create(name='Разное')
        self.counter = 0

    def add_objects(self, count):
        for _ in range(count):
            self.counter += 1
            n = self.counter
            other = create_user(f'user{n}', account_type='master')

            product = Product.objects.create(
                owner=other, category=self.category, title=f'Товар {n}', description='d', price=n
            )
            Service.objects.create(owner=other, category=self.category, title=f'Услуга {n}', description='d')
            post = Post.objects.create(author=other, title=f'Пост {n}', description='d')
            Like.objects.create(user=self.me, post=post)
            Comment.objects.create(user=other, post=post, text='Привет')
            Favorite.objects.create(user=self.me, content_object=product)
            Follow.objects.create(follower=self.me, following=other)
            Review.objects.create(author=self.me, profile=other.profile, rating=5)

            conversation = Conversation.objects.create()
            conversation.participants.add(self.me, other)
            Message.objects.create(conversation=conversation, sender=other, text='Здравствуйте')

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        return len(queries)

    def test_lists_do_not_grow_with_data(self):
        urls = [
            '/api/products/',
            '/api/services/',
            '/api/posts/',
            '/api/comments/',
            '/api/likes/',
            '/api/profiles/',
            '/api/follows/',
            '/api/reviews/',
            '/api/favorites/',
            '/api/categories/',
            '/api/chat/conversations/',
            '/api/chat/messages/',
        ]

        self.add_objects(2)
        small = {url: self.count_queries(url) for url in urls}

        self.add_objects(6)
        large = {url: self.count_queries(url) for url in urls}

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(
                    small[url], large[url],
                    f'{url}: {small[url]} запросов при 2 объектах, {large[url]} при 8 — N+1'
                )
