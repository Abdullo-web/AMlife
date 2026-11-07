from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings


DOCS_URLS = ['/swagger/', '/redoc/', '/api/', '/swagger/?format=openapi', '/api/?format=openapi']


@override_settings(API_DOCS_PUBLIC=False)
class HiddenDocsTests(TestCase):
    """На сервере (API_DOCS_PUBLIC=False) документацию видит только администратор."""

    def test_anonymous_gets_404(self):
        for url in DOCS_URLS:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_regular_user_gets_404(self):
        user = get_user_model().objects.create_user(
            username='user', password='pass12345', phone_number='+992900000001'
        )
        self.client.force_login(user)
        for url in DOCS_URLS:
            self.assertEqual(self.client.get(url).status_code, 404, url)

    def test_admin_sees_docs(self):
        admin = get_user_model().objects.create_superuser(
            username='admin', password='pass12345', phone_number='+992900000002'
        )
        self.client.force_login(admin)
        for url in DOCS_URLS:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_api_still_works(self):
        self.assertEqual(self.client.get('/api/categories/').status_code, 200)
        self.assertEqual(self.client.get('/api/products/').status_code, 200)


@override_settings(API_DOCS_PUBLIC=True)
class SwaggerTests(TestCase):

    def get_spec(self):
        response = self.client.get('/swagger/?format=openapi')
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_swagger_and_redoc_open(self):
        self.assertEqual(self.client.get('/swagger/').status_code, 200)
        self.assertEqual(self.client.get('/redoc/').status_code, 200)

    def test_jwt_authorize(self):
        spec = self.get_spec()
        self.assertIn('Bearer', spec['securityDefinitions'])

    def test_file_upload_uses_multipart(self):
        spec = self.get_spec()

        for path in ['/products/', '/services/', '/posts/', '/search/image/']:
            post = spec['paths'][path]['post']
            self.assertIn('multipart/form-data', post['consumes'], path)

            file_fields = [
                p['name'] for p in post['parameters']
                if p.get('in') == 'formData' and p.get('type') == 'file'
            ]
            self.assertEqual(file_fields, ['image'], path)

        patch = spec['paths']['/profiles/me/']['patch']
        self.assertIn('multipart/form-data', patch['consumes'])

    def test_list_parameters(self):
        spec = self.get_spec()
        names = [p['name'] for p in spec['paths']['/products/']['get']['parameters']]

        for name in ['search', 'ordering', 'page', 'page_size',
                     'category', 'city', 'owner', 'price_min', 'price_max']:
            self.assertIn(name, names)

    def test_error_responses_documented(self):
        spec = self.get_spec()
        responses = spec['paths']['/products/{id}/']['patch']['responses']

        for code in ['400', '401', '403', '404']:
            self.assertIn(code, responses)

    def test_websocket_described(self):
        spec = self.get_spec()
        self.assertIn('/ws/chat/', spec['info']['description'])
        self.assertIn('typing', spec['info']['description'])

    def test_chat_endpoints(self):
        spec = self.get_spec()
        self.assertIn('/chat/ws-ticket/', spec['paths'])
        self.assertIn('/chat/conversations/{id}/read/', spec['paths'])

        message_fields = spec['definitions']['Message']['properties']
        self.assertIn('client_id', message_fields)

    def test_image_search_response(self):
        spec = self.get_spec()
        operation = spec['paths']['/search/image/']['post']
        schema = operation['responses']['200']['schema']['properties']

        for name in ['count', 'pending', 'failed', 'complete', 'results']:
            self.assertIn(name, schema)

        item = schema['results']['items']['properties']
        for name in ['type', 'id', 'title', 'description', 'price', 'city', 'image', 'similarity']:
            self.assertIn(name, item)

        self.assertIn('не вероятность', item['similarity']['description'])
        self.assertIn('503', operation['responses'])

    def test_api_root_opens_swagger(self):
        response = self.client.get('/api/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'swagger')

        # Схема для Swagger UI по этому же адресу
        self.assertEqual(self.client.get('/api/?format=openapi').status_code, 200)

        # Остальные адреса API работают как раньше
        self.assertEqual(self.client.get('/api/categories/').status_code, 200)
        self.assertEqual(self.client.get('/api/products/').status_code, 200)
