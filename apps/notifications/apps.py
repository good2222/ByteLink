from django.apps import AppConfig


# Конфигурация приложения уведомлений: регистрирует модуль уведомлений в Django
class NotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.notifications'
