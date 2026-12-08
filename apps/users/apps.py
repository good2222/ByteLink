from django.apps import AppConfig


# Конфигурация приложения пользователей: регистрирует модуль учетных записей и профилей в Django
class UsersConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.users'
