from django.db import models
from django.contrib.auth.models import AbstractUser

# Кастомная модель пользователя: расширяет стандартного юзера Django полями профиля и ролями
class CustomUser(AbstractUser):
    ROLE_CHOICES = (
        ('user', 'Пользователь'),
        ('admin', 'Администратор'),
    )
    
    # роль нужна чтобы разделять обычных юзеров и админов
    role = models.CharField(
        max_length=10, 
        choices=ROLE_CHOICES, 
        default='user',
        verbose_name='Роль'
    )
    bio = models.TextField(
        max_length=500, 
        blank=True, 
        verbose_name='О себе'
    )
    # короткий статус типа "занят" или просто текст
    status_message = models.CharField(
        max_length=150, 
        blank=True, 
        verbose_name='Статус'
    )
    avatar = models.ImageField(
        upload_to='avatars/', 
        default='avatars/default.png', 
        blank=True, 
        verbose_name='Аватар'
    )
    cover_image = models.ImageField(
        upload_to='covers/', 
        default='covers/default.png', 
        blank=True, 
        verbose_name='Обложка профиля'
    )
    birth_date = models.DateField(
        null=True, 
        blank=True, 
        verbose_name='Дата рождения'
    )
    location = models.CharField(
        max_length=100, 
        blank=True, 
        verbose_name='Местоположение'
    )
    website = models.URLField(
        max_length=200, 
        blank=True, 
        verbose_name='Сайт'
    )

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    @property
    def is_site_admin(self):
        # суперюзер тоже считается админом сайта
        return self.role == 'admin' or self.is_superuser

    @property
    def get_avatar_url(self):
        # проверяем что файл реально существует на диске
        if self.avatar and hasattr(self.avatar, 'url'):
            try:
                if self.avatar.storage.exists(self.avatar.name):
                    return self.avatar.url
            except Exception:
                pass
        # если файла нет возвращаем дефолтную картинку
        from django.templatetags.static import static
        return static('images/default-avatar.png')

    @property
    def get_cover_url(self):
        # аналогично с обложкой профиля
        if self.cover_image and hasattr(self.cover_image, 'url'):
            try:
                if self.cover_image.storage.exists(self.cover_image.name):
                    return self.cover_image.url
            except Exception:
                pass
        from django.templatetags.static import static
        return static('images/default-cover.png')

    def get_friends(self):
        # берем все принятые заявки где этот юзер с любой стороны
        accepted = FriendRequest.objects.filter(
            models.Q(from_user=self) | models.Q(to_user=self),
            status='accepted'
        )
        friend_ids = []
        for req in accepted:
            # берем id того кто с другой стороны заявки
            friend_ids.append(req.to_user_id if req.from_user_id == self.pk else req.from_user_id)
        return CustomUser.objects.filter(pk__in=friend_ids)

    def get_pending_received_count(self):
        # считаем входящие заявки для бейджика в навбаре
        return FriendRequest.objects.filter(to_user=self, status='pending').count()

    def __str__(self):
        return self.username


# Модель заявки в друзья: хранит отправителя, получателя и статус запроса дружбы
class FriendRequest(models.Model):
    STATUS_CHOICES = (
        ('pending',  'Ожидает'),
        ('accepted', 'Принята'),
        ('declined', 'Отклонена'),
    )

    from_user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='sent_requests',
        verbose_name='Отправитель'
    )
    to_user = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name='received_requests',
        verbose_name='Получатель'
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default='pending',
        verbose_name='Статус'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # один юзер не может отправить заявку одному и тому же дважды
        unique_together = ('from_user', 'to_user')
        verbose_name = 'Заявка в друзья'
        verbose_name_plural = 'Заявки в друзья'

    def __str__(self):
        return f'{self.from_user} → {self.to_user} [{self.status}]'
