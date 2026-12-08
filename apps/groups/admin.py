from django.contrib import admin
from .models import Group, GroupMembership


# Админ-панель сообществ: настраивает отображение, фильтрацию и поиск групп в Django Admin
@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ['title', 'creator', 'created_at', 'members_count']
    search_fields = ['title', 'description', 'creator__username']
    list_filter = ['created_at']


# Админ-панель участников групп: управляет записями о членстве пользователей в сообществах
@admin.register(GroupMembership)
class GroupMembershipAdmin(admin.ModelAdmin):
    list_display = ['group', 'user', 'role', 'joined_at']
    list_filter = ['role', 'joined_at']
    search_fields = ['group__title', 'user__username']
