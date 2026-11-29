"""
Нагрузочный тест: посетители листают каталог, ищут, открывают товары и посты.

Подготовка (отдельная база, не рабочая):
    DB_NAME=amlife_load python manage.py migrate
    DB_NAME=amlife_load python manage.py seed_load_data

Запуск без окна браузера (200 посетителей, 30 секунд):
    locust -f loadtest/locustfile.py --host http://127.0.0.1:8000 \
        --headless -u 200 -r 50 -t 30s

С графиками в браузере: locust -f loadtest/locustfile.py --host http://127.0.0.1:8000
и откройте http://localhost:8089

Сервер для теста запускайте с THROTTLE_ENABLED=False: все посетители идут
с одного адреса 127.0.0.1, и защита от ботов иначе начнёт им отказывать.
"""

import random

from locust import FastHttpUser, between, task

SEARCH_WORDS = ['телефон', 'ремонт', 'куртка', 'phone', 'стол', 'доставка']


class Visitor(FastHttpUser):
    # Человек думает 0.5–2 секунды между кликами
    wait_time = between(0.5, 2)

    def on_start(self):
        self.product_ids = []
        self.category_ids = []
        response = self.client.get('/api/categories/', name='/api/categories/')
        if response.status_code == 200:
            self.category_ids = [c['id'] for c in response.json()]

    @task(5)
    def products_page(self):
        page = random.randint(1, 5)
        response = self.client.get(f'/api/products/?page={page}', name='/api/products/?page=N')
        if response.status_code == 200:
            self.product_ids = [p['id'] for p in response.json()['results']]

    @task(3)
    def product_detail(self):
        if self.product_ids:
            pid = random.choice(self.product_ids)
            self.client.get(f'/api/products/{pid}/', name='/api/products/ID/')

    @task(2)
    def search(self):
        word = random.choice(SEARCH_WORDS)
        self.client.get(f'/api/products/?search={word}', name='/api/products/?search=')

    @task(2)
    def by_category(self):
        if self.category_ids:
            cid = random.choice(self.category_ids)
            self.client.get(f'/api/products/?category={cid}', name='/api/products/?category=')

    @task(2)
    def categories(self):
        self.client.get('/api/categories/', name='/api/categories/')

    @task(2)
    def services(self):
        self.client.get('/api/services/', name='/api/services/')

    @task(2)
    def posts(self):
        self.client.get('/api/posts/', name='/api/posts/')
