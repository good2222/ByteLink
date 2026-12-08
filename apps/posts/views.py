from django.shortcuts import get_object_or_404, redirect
from django.views.generic import CreateView, UpdateView, DeleteView, View
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.http import JsonResponse
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import Post, Comment, Like
from .forms import PostForm, CommentForm
from apps.groups.models import Group, GroupMembership
from apps.notifications.models import Notification


def _safe_redirect_url(request, fallback='home'):
    referer = request.META.get('HTTP_REFERER')
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referer
    return str(reverse_lazy(fallback))


def _is_group_moderator(user, group):
    if not group or not user.is_authenticated:
        return False
    if group.creator_id == user.id:
        return True
    return GroupMembership.objects.filter(
        group=group,
        user=user,
        role__in=('admin', 'moderator'),
    ).exists()


# Функция отправки WebSocket-уведомлений пользователю в реальном времени
def send_notification_ws(recipient, sender, message, post=None, notif_type='like'):
    # шлем пуш через вебсокет если channel layer доступен
    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f'user_{recipient.id}',
            {
                'type': 'new_message_notification',
                'message': message,
                'sender_username': sender.username,
                'sender_avatar': sender.get_avatar_url,
                'post_id': post.id if post else 0
            }
        )


# Представление создания поста: обрабатывает публикацию записи в общей ленте или группе
class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm
    success_url = reverse_lazy('home')

    def form_valid(self, form):
        form.instance.author = self.request.user
        # если пост создается из страницы группы привязываем его к ней только для участников
        group_id = self.request.POST.get('group_id')
        if group_id:
            try:
                group_pk = int(group_id)
            except (TypeError, ValueError):
                raise PermissionDenied("Некорректный идентификатор группы.")
            group = get_object_or_404(Group, pk=group_pk)
            if not GroupMembership.objects.filter(group=group, user=self.request.user).exists():
                raise PermissionDenied("Публиковать посты в группе могут только её участники.")
            form.instance.group = group
        return super().form_valid(form)

    def get_success_url(self):
        # возвращаем туда откуда пришли
        return _safe_redirect_url(self.request, 'home')


# Представление редактирования поста: позволяет автору изменить текст или фото публикации
class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    form_class = PostForm
    template_name = 'posts/post_edit.html'

    def test_func(self):
        post = self.get_object()
        # редактировать пост может только его непосредственный автор
        return self.request.user == post.author

    def get_success_url(self):
        return reverse_lazy('home')


# Представление удаления поста: позволяет автору или администратору удалить публикацию
class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post

    def test_func(self):
        post = self.get_object()
        # удалять может автор, admin сайта или модератор/админ группы
        return (
            self.request.user == post.author
            or self.request.user.is_site_admin
            or _is_group_moderator(self.request.user, post.group)
        )

    def get_success_url(self):
        return _safe_redirect_url(self.request, 'home')


# Представление переключения лайка: ставит или снимает отметку "Мне нравится" и возвращает JSON
class LikeToggleView(LoginRequiredMixin, View):
    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        like, created = Like.objects.get_or_create(post=post, user=request.user)

        if not created:
            # лайк уже был убираем его
            like.delete()
            liked = False
            # удаляем уведомление о лайке если оно было
            Notification.objects.filter(
                recipient=post.author,
                sender=request.user,
                notification_type='like',
                post=post
            ).delete()
        else:
            liked = True
            # себе уведомление не отправляем
            if post.author != request.user:
                Notification.objects.get_or_create(
                    recipient=post.author,
                    sender=request.user,
                    notification_type='like',
                    post=post
                )
                send_notification_ws(
                    recipient=post.author,
                    sender=request.user,
                    message=f'{request.user.username} поставил(а) лайк вашему посту.',
                    post=post,
                    notif_type='like'
                )

        # если запрос через axios возвращаем json иначе редирект
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'liked': liked,
                'count': post.likes.count()
            })

        return redirect(_safe_redirect_url(request, 'home'))


# Представление добавления комментария: сохраняет комментарий к указанному посту
class CommentCreateView(LoginRequiredMixin, CreateView):
    model = Comment
    form_class = CommentForm

    def form_valid(self, form):
        post = get_object_or_404(Post, pk=self.kwargs['pk'])
        form.instance.post = post
        form.instance.author = self.request.user
        response = super().form_valid(form)

        # уведомляем автора поста о новом комментарии
        if post.author != self.request.user:
            Notification.objects.create(
                recipient=post.author,
                sender=self.request.user,
                notification_type='comment',
                post=post
            )
            send_notification_ws(
                recipient=post.author,
                sender=self.request.user,
                message=f'{self.request.user.username} оставил(а) комментарий к вашему посту.',
                post=post,
                notif_type='comment'
            )

        return response

    def get_success_url(self):
        return _safe_redirect_url(self.request, 'home')


# Представление удаления комментария: проверяет права и удаляет выбранный комментарий
class CommentDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Comment

    def test_func(self):
        comment = self.get_object()
        # удалять может автор коммента, автор поста, модератор группы или admin
        return (
            self.request.user == comment.author or
            self.request.user == comment.post.author or
            self.request.user.is_site_admin or
            _is_group_moderator(self.request.user, comment.post.group)
        )

    def get_success_url(self):
        return _safe_redirect_url(self.request, 'home')
