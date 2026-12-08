from django.db import models
from django.conf import settings


# Модель комнаты чата: объединяет участников диалога для личной переписки
class ChatRoom(models.Model):
    # участники чата храним через many-to-many
    participants = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='chat_rooms')
    created_at = models.DateTimeField(auto_now_add=True)

    def get_other_user(self, user):
        # берем второго участника диалога
        return self.participants.exclude(id=user.id).first()

    def last_message(self):
        # последнее сообщение для превью в списке чатов
        return self.messages.order_by('-created_at').first()

    def __str__(self):
        return f"Чат #{self.id}"


# Модель сообщения чата: хранит текст, автора, статус прочтения и время отправки
class ChatMessage(models.Model):
    room = models.ForeignKey(ChatRoom, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    content = models.TextField()
    # флаг прочитано для будущей функции непрочитанных
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        # сообщения идут по времени от старых к новым
        ordering = ['created_at']

    def __str__(self):
        return f"{self.sender.username}: {self.content[:20]}"