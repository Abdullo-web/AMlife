"""Уведомления: создаются на события, склеиваются, не приходят за свои действия и от заблокированных."""

from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APITestCase

from catalog.models import Category, ListingComment, ListingLike, Product
from chat.models import Conversation, Message
from moderation.models import Block
from notifications.models import Notification
from posts.models import Comment, Like, Post
from profiles.models import Follow, Review
from server.test_utils import auth_client, create_user


class NotificationTests(APITestCase):

    def setUp(self):
        self.shop = create_user('shop', account_type='shop')
        self.fan = create_user('fan')
        self.post = Post.objects.create(author=self.shop, title='Новинки', description='x')
        category = Category.objects.create(name='Электроника')
        self.product = Product.objects.create(owner=self.shop, category=category, title='Телефон', description='x', price=10)
        self.product_type = ContentType.objects.get_for_model(Product)

    def verbs(self, user=None):
        return list(Notification.objects.filter(recipient=user or self.shop).values_list('verb', flat=True))

    def test_post_like_and_comment(self):
        Like.objects.create(user=self.fan, post=self.post)
        Comment.objects.create(user=self.fan, post=self.post, text='Класс!')
        self.assertCountEqual(self.verbs(), ['post_like', 'post_comment'])
        comment = Notification.objects.get(verb='post_comment')
        self.assertEqual(comment.url, f'/posts/{self.post.id}')
        self.assertEqual(comment.text, 'Класс!')

    def test_listing_like_and_comment(self):
        ListingLike.objects.create(user=self.fan, content_type=self.product_type, object_id=self.product.id)
        ListingComment.objects.create(user=self.fan, content_type=self.product_type, object_id=self.product.id, text='Есть?')
        self.assertCountEqual(self.verbs(), ['listing_like', 'listing_comment'])
        self.assertEqual(Notification.objects.get(verb='listing_like').url, f'/products/{self.product.id}')

    def test_review_and_follow(self):
        Review.objects.create(author=self.fan, profile=self.shop.profile, rating=5, text='Супер')
        Follow.objects.create(follower=self.fan, following=self.shop)
        self.assertCountEqual(self.verbs(), ['review', 'follow'])

    def test_messages_merge_into_one_unread(self):
        conversation = Conversation.objects.create()
        conversation.participants.add(self.shop, self.fan)
        Message.objects.create(conversation=conversation, sender=self.fan, text='Привет')
        Message.objects.create(conversation=conversation, sender=self.fan, text='Есть доставка?')

        notifications = Notification.objects.filter(recipient=self.shop, verb='message')
        self.assertEqual(notifications.count(), 1)
        self.assertEqual(notifications.get().text, 'Есть доставка?')
        self.assertEqual(notifications.get().url, f'/messages/{conversation.id}')

        # Прочитал — следующее сообщение даст новое уведомление
        notifications.update(is_read=True)
        Message.objects.create(conversation=conversation, sender=self.fan, text='Ау')
        self.assertEqual(Notification.objects.filter(recipient=self.shop, verb='message').count(), 2)

    def test_relike_does_not_duplicate(self):
        like = Like.objects.create(user=self.fan, post=self.post)
        like.delete()
        Like.objects.create(user=self.fan, post=self.post)
        self.assertEqual(self.verbs().count('post_like'), 1)

    def test_own_actions_do_not_notify(self):
        Like.objects.create(user=self.shop, post=self.post)
        Comment.objects.create(user=self.shop, post=self.post, text='Сам себе')
        self.assertEqual(self.verbs(), [])

    def test_blocked_user_does_not_notify(self):
        Block.objects.create(blocker=self.shop, blocked=self.fan)
        Comment.objects.create(user=self.fan, post=self.post, text='Ты меня заблокировал?')
        self.assertEqual(self.verbs(), [])

    # ----- API -----

    def test_list_count_and_read(self):
        Like.objects.create(user=self.fan, post=self.post)
        Comment.objects.create(user=self.fan, post=self.post, text='Класс!')
        client = auth_client(self.shop)

        self.assertEqual(client.get('/api/notifications/unread-count/').data['count'], 2)
        data = client.get('/api/notifications/').data
        self.assertEqual(data['count'], 2)
        self.assertEqual(data['results'][0]['actor']['username'], 'fan')

        client.post(f'/api/notifications/{data["results"][0]["id"]}/read/')
        self.assertEqual(client.get('/api/notifications/unread-count/').data['count'], 1)

        client.post('/api/notifications/read-all/')
        self.assertEqual(client.get('/api/notifications/unread-count/').data['count'], 0)

    def test_only_my_notifications(self):
        Like.objects.create(user=self.fan, post=self.post)
        self.assertEqual(auth_client(self.fan).get('/api/notifications/').data['count'], 0)
        other = Notification.objects.get()
        auth_client(self.fan).post(f'/api/notifications/{other.id}/read/')
        other.refresh_from_db()
        self.assertFalse(other.is_read)

    def test_requires_login(self):
        self.assertEqual(self.client.get('/api/notifications/').status_code, 401)
