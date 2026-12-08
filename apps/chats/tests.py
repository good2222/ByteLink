from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from channels.testing import WebsocketCommunicator

from social_network.asgi import application
from .models import ChatRoom, ChatMessage

User = get_user_model()


class ChatSecurityAndWebSocketTests(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username='alice',
            email='alice@example.com',
            password='password123',
        )
        self.bob = User.objects.create_user(
            username='bob',
            email='bob@example.com',
            password='password123',
        )
        self.eve = User.objects.create_user(
            username='eve',
            email='eve@example.com',
            password='password123',
        )
        self.room = ChatRoom.objects.create()
        self.room.participants.add(self.alice, self.bob)

    def test_http_and_api_deny_outsider(self):
        self.client.login(username='eve', password='password123')
        detail_resp = self.client.get(reverse('chat_detail', kwargs={'pk': self.room.pk}))
        api_resp = self.client.get(reverse('chat_messages_api', kwargs={'pk': self.room.pk}))
        self.assertEqual(detail_resp.status_code, 404)
        self.assertEqual(api_resp.status_code, 404)

    def test_http_allows_participant(self):
        self.client.login(username='alice', password='password123')
        detail_resp = self.client.get(reverse('chat_detail', kwargs={'pk': self.room.pk}))
        api_resp = self.client.get(reverse('chat_messages_api', kwargs={'pk': self.room.pk}))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(api_resp.status_code, 200)

    async def test_anonymous_cannot_connect_ws(self):
        communicator = WebsocketCommunicator(application, f'/ws/chat/{self.room.id}/')
        communicator.scope['user'] = AnonymousUser()
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_outsider_cannot_connect_ws(self):
        communicator = WebsocketCommunicator(application, f'/ws/chat/{self.room.id}/')
        communicator.scope['user'] = self.eve
        connected, _ = await communicator.connect()
        self.assertFalse(connected)

    async def test_participant_can_connect_and_send_message_ws(self):
        communicator = WebsocketCommunicator(application, f'/ws/chat/{self.room.id}/')
        communicator.scope['user'] = self.alice
        connected, _ = await communicator.connect()
        self.assertTrue(connected)

        # невалидный JSON не должен ронять соединение
        await communicator.send_to(text_data='not-json')

        await communicator.send_json_to({'message': 'Привет, Боб!'})
        response = await communicator.receive_json_from()
        self.assertEqual(response['message'], 'Привет, Боб!')
        self.assertEqual(response['sender_username'], 'alice')
        self.assertEqual(await ChatMessage.objects.acount(), 1)

        await communicator.disconnect()
