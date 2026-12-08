from django.apps import AppConfig


# Конфигурация приложения групп: регистрирует модуль сообществ в проекте Django
class GroupsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.groups'
