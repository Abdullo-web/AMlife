"""Уведомления создаются здесь — при новых лайках, комментариях, отзывах, подписках, сообщениях."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from catalog.models import ListingComment, ListingLike
from chat.models import Message
from posts.models import Comment, Like
from profiles.models import Follow, Review

from .models import Notification
from .services import notify


def _profile_url(user):
    profile = getattr(user, 'profile', None)
    return f'/users/{profile.id}' if profile else ''


def _listing(content_type, object_id):
    model = content_type.model_class()
    listing = model.objects.filter(pk=object_id).only('id', 'owner_id', 'title').first()
    path = '/products' if model.__name__ == 'Product' else '/services'
    return listing, path


@receiver(post_save, sender=Like)
def on_post_like(sender, instance, created, **kwargs):
    if created:
        post = instance.post
        notify(post.author, instance.user, Notification.POST_LIKE, f'post:{post.pk}', post.title, f'/posts/{post.pk}')


@receiver(post_save, sender=Comment)
def on_post_comment(sender, instance, created, **kwargs):
    if created:
        post = instance.post
        notify(post.author, instance.user, Notification.POST_COMMENT, f'post:{post.pk}', instance.text, f'/posts/{post.pk}')


@receiver(post_save, sender=ListingLike)
def on_listing_like(sender, instance, created, **kwargs):
    if created:
        listing, path = _listing(instance.content_type, instance.object_id)
        if listing:
            notify(listing.owner, instance.user, Notification.LISTING_LIKE,
                   f'{path[1:-1]}:{listing.pk}', listing.title, f'{path}/{listing.pk}')


@receiver(post_save, sender=ListingComment)
def on_listing_comment(sender, instance, created, **kwargs):
    if created:
        listing, path = _listing(instance.content_type, instance.object_id)
        if listing:
            notify(listing.owner, instance.user, Notification.LISTING_COMMENT,
                   f'{path[1:-1]}:{listing.pk}', instance.text, f'{path}/{listing.pk}')


@receiver(post_save, sender=Review)
def on_review(sender, instance, created, **kwargs):
    if created:
        profile = instance.profile
        notify(profile.user, instance.author, Notification.REVIEW, f'profile:{profile.pk}',
               f'{instance.rating}★ {instance.text}', f'/users/{profile.pk}')


@receiver(post_save, sender=Follow)
def on_follow(sender, instance, created, **kwargs):
    if created:
        notify(instance.following, instance.follower, Notification.FOLLOW,
               f'user:{instance.following_id}', '', _profile_url(instance.follower))


@receiver(post_save, sender=Message)
def on_message(sender, instance, created, **kwargs):
    if not created:
        return
    for user in instance.conversation.participants.exclude(pk=instance.sender_id):
        notify(user, instance.sender, Notification.MESSAGE, f'conversation:{instance.conversation_id}',
               instance.preview(), f'/messages/{instance.conversation_id}')
