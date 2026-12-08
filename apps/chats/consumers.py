import json
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from .models import ChatRoom, ChatMessage
from django.contrib.auth import get_user_model

User = get_user_model()


# WebSocket-потребитель чата: обеспечивает обмен сообщениями в реальном времени
class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.room_id = self.scope['url_route']['kwargs']['room_id']
        self.room_group_name = f'chat_{self.room_id}'
        self.user = self.scope['user']

        # анонимам запрещаем подключаться
        if not self.user.is_authenticated:
            await self.close()
            return

        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )
        await self.accept()

    async def disconnect(self, close_code):
        # убираем из группы когда вкладка закрыта
        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )

    async def receive(self, text_data):
        data = json.loads(text_data)
        message_text = data.get('message', '').strip()

        # пустые сообщения игнорируем
        if not message_text:
            return

        # сохраняем в бд через синхронный враппер
        msg = await self.save_message(message_text)

        # рассылаем всем в комнате чтобы сообщение появилось у всех сразу
        await self.channel_layer.group_send(
            self.room_group_name,
            {
                'type': 'chat_message',
                'message_id': msg.id,
                'message': msg.content,
                'sender_id': self.user.id,
                'sender_username': self.user.username,
                'sender_avatar': self.user.get_avatar_url,
                'created_at': msg.created_at.strftime('%H:%M'),
            }
        )

        # отправляем всплывашку тем кто в другой вкладке или на другой странице
        recipient_ids = await self.get_recipients_ids()
        for recipient_id in recipient_ids:
            await self.channel_layer.group_send(
                f'user_{recipient_id}',
                {
                    'type': 'new_message_notification',
                    'room_id': self.room_id,
                    'message': msg.content,
                    'sender_username': self.user.username,
                    'sender_avatar': self.user.get_avatar_url,
                    'created_at': msg.created_at.strftime('%H:%M'),
                }
            )

    async def chat_message(self, event):
        # пересылаем событие в вебсокет клиента
        await self.send(text_data=json.dumps(event))

    @database_sync_to_async
    def save_message(self, message_text):
        # нужен синхронный враппер тк django orm синхронный
        room = ChatRoom.objects.get(id=self.room_id)
        return ChatMessage.objects.create(
            room=room,
            sender=self.user,
            content=message_text
        )

    @database_sync_to_async
    def get_recipients_ids(self):
        # берем всех участников кроме отправителя
        room = ChatRoom.objects.get(id=self.room_id)
        return list(room.participants.exclude(id=self.user.id).values_list('id', flat=True))