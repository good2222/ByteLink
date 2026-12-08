from django.shortcuts import render, redirect, get_object_or_404
from django.views import View
from django.views.generic import ListView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth import get_user_model

from .models import ChatRoom, ChatMessage

from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404
from apps.chats.models import ChatRoom
from .serializers import MessageSerializer


User = get_user_model()


# Представление списка чатов: отображает все активные диалоги текущего пользователя
class ChatListView(LoginRequiredMixin, ListView):
    model = ChatRoom
    template_name = 'chats/chat_list.html'
    context_object_name = 'chat_rooms'

    def get_queryset(self):
        # тянем только те чаты где текущий юзер участник
        return self.request.user.chat_rooms.prefetch_related('participants', 'messages').all()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # заранее вычисляем собеседника чтобы шаблон не вызывал метод с аргументом
        for room in context['chat_rooms']:
            room.other_user = room.get_other_user(self.request.user)
        return context


# Представление создания/открытия чата: находит существующий диалог с пользователем или создает новый
class StartChatView(LoginRequiredMixin, View):
    def get(self, request, username):
        other_user = get_object_or_404(User, username=username)
        if other_user == request.user:
            return redirect('chat_list')

        # ищем уже существующий диалог между двумя
        chat_room = ChatRoom.objects.filter(participants=request.user).filter(participants=other_user).first()

        # нет диалога создаем новый
        if not chat_room:
            chat_room = ChatRoom.objects.create()
            chat_room.participants.add(request.user, other_user)

        return redirect('chat_detail', pk=chat_room.pk)


# Представление детальной страницы чата: отображает историю сообщений и форму отправки
class ChatDetailView(LoginRequiredMixin, DetailView):
    model = ChatRoom
    template_name = 'chats/chat_detail.html'
    context_object_name = 'chat_room'

    def get_object(self, queryset=None):
        # проверяем что юзер действительно состоит в этом чате
        return get_object_or_404(ChatRoom, pk=self.kwargs['pk'], participants=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # нужен список всех чатов для боковой панели
        chat_rooms = list(self.request.user.chat_rooms.prefetch_related('participants', 'messages').all())
        for room in chat_rooms:
            room.other_user = room.get_other_user(self.request.user)
        context['chat_rooms'] = chat_rooms
        context['other_user'] = self.object.get_other_user(self.request.user)
        return context


# API получения сообщений: возвращает пагинированную историю переписки в формате JSON
class ChatMessageListAPIView(ListAPIView):
    serializer_class = MessageSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # только участник чата может видеть его сообщения
        chat_room = get_object_or_404(
            ChatRoom,
            pk=self.kwargs['pk'],
            participants=self.request.user
        )
        return chat_room.messages.select_related('sender').all()