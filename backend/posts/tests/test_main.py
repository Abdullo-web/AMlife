from rest_framework.test import APITestCase

from server.test_utils import create_user, auth_client, make_image, temp_media
from posts.models import Post, Like, Comment


@temp_media
class PostTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')

    def test_create_post_with_image(self):
        response = auth_client(self.alice).post(
            '/api/posts/',
            {'title': 'Мой пост', 'description': 'Текст', 'image': make_image()},
            format='multipart'
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['author'], 'alice')
        self.assertIn('/media/posts/', response.data['image'])
        self.assertEqual(response.data['likes_count'], 0)

    def test_anonymous_can_read_but_not_create(self):
        Post.objects.create(author=self.alice, title='Пост', description='d')
        self.assertEqual(self.client.get('/api/posts/').data['count'], 1)
        response = self.client.post('/api/posts/', {'title': 'x', 'description': 'y'})
        self.assertEqual(response.status_code, 401)

    def test_author_cannot_be_faked(self):
        response = auth_client(self.alice).post(
            '/api/posts/', {'title': 'Пост', 'description': 'd', 'author': self.bob.id}, format='json'
        )
        self.assertEqual(Post.objects.get(id=response.data['id']).author, self.alice)

    def test_empty_title(self):
        response = auth_client(self.alice).post(
            '/api/posts/', {'title': ' ', 'description': 'd'}, format='json'
        )
        self.assertEqual(response.status_code, 400)

    def test_edit_and_delete_only_own(self):
        post = Post.objects.create(author=self.alice, title='Пост', description='d')
        url = f'/api/posts/{post.id}/'

        self.assertEqual(auth_client(self.bob).patch(url, {'title': 'Взлом'}, format='json').status_code, 403)
        self.assertEqual(auth_client(self.bob).delete(url).status_code, 403)

        response = auth_client(self.alice).patch(url, {'title': 'Новый'}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(auth_client(self.alice).delete(url).status_code, 204)

    def test_filter_by_author_and_search(self):
        Post.objects.create(author=self.alice, title='Ремонт крана', description='d')
        Post.objects.create(author=self.bob, title='Продаю диван', description='d')

        response = self.client.get(f'/api/posts/?author={self.bob.id}')
        self.assertEqual([p['title'] for p in response.data['results']], ['Продаю диван'])

        response = self.client.get('/api/posts/?search=крана')
        self.assertEqual([p['title'] for p in response.data['results']], ['Ремонт крана'])


class LikeTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.carl = create_user('carl')
        self.post = Post.objects.create(author=self.alice, title='Пост', description='d')
        self.like_url = f'/api/posts/{self.post.id}/like/'

    def test_like_and_unlike(self):
        client = auth_client(self.bob)

        response = client.post(self.like_url)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['likes_count'], 1)

        # Второй раз лайк не добавляется
        response = client.post(self.like_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Like.objects.count(), 1)

        post = client.get(f'/api/posts/{self.post.id}/').data
        self.assertEqual(post['likes_count'], 1)
        self.assertTrue(post['is_liked'])

        self.assertFalse(auth_client(self.carl).get(f'/api/posts/{self.post.id}/').data['is_liked'])

        self.assertEqual(client.delete(self.like_url).status_code, 204)
        self.assertEqual(client.delete(self.like_url).status_code, 404)
        self.assertEqual(Like.objects.count(), 0)

    def test_anonymous_cannot_like(self):
        self.assertEqual(self.client.post(self.like_url).status_code, 401)

    def test_like_twice_via_likes_api(self):
        client = auth_client(self.bob)
        self.assertEqual(client.post('/api/likes/', {'post': self.post.id}).status_code, 201)
        self.assertEqual(client.post('/api/likes/', {'post': self.post.id}).status_code, 400)

    def test_cannot_delete_other_like(self):
        like = Like.objects.create(user=self.bob, post=self.post)
        response = auth_client(self.carl).delete(f'/api/likes/{like.id}/')
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Like.objects.filter(id=like.id).exists())

        self.assertEqual(auth_client(self.bob).delete(f'/api/likes/{like.id}/').status_code, 204)

    def test_like_cannot_be_changed(self):
        like = Like.objects.create(user=self.bob, post=self.post)
        response = auth_client(self.bob).patch(f'/api/likes/{like.id}/', {'post': self.post.id})
        self.assertEqual(response.status_code, 405)


class CommentTests(APITestCase):

    def setUp(self):
        self.alice = create_user('alice')
        self.bob = create_user('bob')
        self.post = Post.objects.create(author=self.alice, title='Пост', description='d')
        self.other_post = Post.objects.create(author=self.alice, title='Другой', description='d')

    def test_comment_and_list_by_post(self):
        client = auth_client(self.bob)
        response = client.post('/api/comments/', {'post': self.post.id, 'text': 'Круто'})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['user'], 'bob')

        Comment.objects.create(user=self.alice, post=self.other_post, text='Другое')

        response = self.client.get(f'/api/comments/?post={self.post.id}')
        self.assertEqual(response.data['count'], 1)

        post = self.client.get(f'/api/posts/{self.post.id}/').data
        self.assertEqual(post['comments_count'], 1)

    def test_empty_comment(self):
        response = auth_client(self.bob).post('/api/comments/', {'post': self.post.id, 'text': '  '})
        self.assertEqual(response.status_code, 400)

    def test_cannot_edit_or_delete_other_comment(self):
        comment = Comment.objects.create(user=self.bob, post=self.post, text='Привет')
        url = f'/api/comments/{comment.id}/'

        self.assertEqual(auth_client(self.alice).patch(url, {'text': 'Взлом'}).status_code, 403)
        self.assertEqual(auth_client(self.alice).delete(url).status_code, 403)

        self.assertEqual(auth_client(self.bob).patch(url, {'text': 'Исправил'}).status_code, 200)

    def test_cannot_move_comment_to_other_post(self):
        comment = Comment.objects.create(user=self.bob, post=self.post, text='Привет')
        response = auth_client(self.bob).patch(
            f'/api/comments/{comment.id}/', {'post': self.other_post.id}
        )
        self.assertEqual(response.status_code, 400)
