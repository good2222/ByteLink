from django.apps import AppConfig


# Конфигурация приложения чатов: регистрирует модуль и настраивает приложение в Django
class ChatsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.chats'
