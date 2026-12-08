from django.shortcuts import redirect
from django.views.generic import ListView
from django.views import View
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse

from .models import Notification


# Представление списка уведомлений: отображает все входящие уведомления текущего пользователя
class NotificationListView(LoginRequiredMixin, ListView):
    model = Notification
    template_name = 'notifications/notification_list.html'
    context_object_name = 'notifications'
    paginate_by = 20

    def get_queryset(self):
        # только уведомления для текущего юзера
        return Notification.objects.filter(recipient=self.request.user).select_related(
            'sender', 'post', 'group'
        ).order_by('-created_at')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['unread_count'] = Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).count()
        # помечаем все как прочитанные при открытии страницы
        Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).update(is_read=True)
        return context


# Представление отметки всех уведомлений прочитанными: обновляет статусы непрочитанных записей
class MarkAllReadView(LoginRequiredMixin, View):
    def post(self, request):
        Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True)
        # если запрос от axios возвращаем json иначе редирект
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'status': 'ok'})
        return redirect('notification_list')