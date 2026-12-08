from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from apps.groups.models import Group, GroupMembership
from .models import Post, Comment, Like

User = get_user_model()

# Модульные тесты публикаций: создание постов, валидация и удаление
class PostTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='author',
            email='author@example.com',
            password='password123'
        )
        self.other_user = User.objects.create_user(
            username='other',
            email='other@example.com',
            password='password123'
        )
        self.client.login(username='author', password='password123')

    def test_create_post(self):
        url = reverse('post_create')
        response = self.client.post(url, {'content': 'Hello, world!'}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Post.objects.count(), 1)
        post = Post.objects.first()
        self.assertEqual(post.content, 'Hello, world!')
        self.assertEqual(post.author, self.user)

    def test_delete_post_by_author(self):
        post = Post.objects.create(author=self.user, content='Delete me')
        delete_url = reverse('post_delete', kwargs={'pk': post.pk})
        response = self.client.post(delete_url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Post.objects.count(), 0)

    def test_like_toggle(self):
        post = Post.objects.create(author=self.user, content='Like me')
        like_url = reverse('post_like', kwargs={'pk': post.pk})

        response = self.client.post(like_url, follow=True)
        self.assertEqual(post.likes_count, 1)
        self.assertTrue(post.is_liked_by(self.user))

        response = self.client.post(like_url, follow=True)
        self.assertEqual(post.likes_count, 0)
        self.assertFalse(post.is_liked_by(self.user))

    def test_create_comment(self):
        post = Post.objects.create(author=self.user, content='Comment on me')
        comment_url = reverse('comment_create', kwargs={'pk': post.pk})
        response = self.client.post(comment_url, {'text': 'Nice post!'}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(post.comments.count(), 1)
        self.assertEqual(post.comments.first().text, 'Nice post!')

    def test_non_member_cannot_post_to_group(self):
        group = Group.objects.create(
            title='Private Club',
            description='Only members',
            creator=self.other_user,
        )
        GroupMembership.objects.create(group=group, user=self.other_user, role='admin')

        response = self.client.post(
            reverse('post_create'),
            {'content': 'Sneaky post', 'group_id': group.pk},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Post.objects.count(), 0)

    def test_member_can_post_to_group(self):
        group = Group.objects.create(
            title='Open Club',
            description='Members welcome',
            creator=self.other_user,
        )
        GroupMembership.objects.create(group=group, user=self.other_user, role='admin')
        GroupMembership.objects.create(group=group, user=self.user, role='member')

        response = self.client.post(
            reverse('post_create'),
            {'content': 'Member post', 'group_id': group.pk},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Post.objects.filter(group=group).count(), 1)

    def test_group_moderator_can_delete_group_post_and_comment(self):
        group = Group.objects.create(
            title='Moderated Club',
            description='Test',
            creator=self.user,
        )
        GroupMembership.objects.create(group=group, user=self.user, role='admin')
        GroupMembership.objects.create(group=group, user=self.other_user, role='member')

        post = Post.objects.create(author=self.other_user, group=group, content='Spam post')
        comment = Comment.objects.create(post=post, author=self.other_user, text='Spam comment')

        del_comment_resp = self.client.post(reverse('comment_delete', kwargs={'pk': comment.pk}))
        self.assertEqual(del_comment_resp.status_code, 302)
        self.assertEqual(Comment.objects.count(), 0)

        del_post_resp = self.client.post(reverse('post_delete', kwargs={'pk': post.pk}))
        self.assertEqual(del_post_resp.status_code, 302)
        self.assertEqual(Post.objects.count(), 0)

    def test_external_referer_redirect_is_blocked(self):
        response = self.client.post(
            reverse('post_create'),
            {'content': 'Safe redirect'},
            HTTP_REFERER='https://evil.example/phishing',
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response['Location'], reverse('home'))
