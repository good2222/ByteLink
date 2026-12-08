from django.apps import AppConfig


# Конфигурация приложения публикаций: регистрирует модуль постов и ленты в Django
class PostsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.posts'
