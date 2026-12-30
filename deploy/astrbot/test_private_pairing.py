"""Private verification does not expose messages to AstrBot or grant group replies."""

import asyncio
import io
import time
import unittest
from unittest.mock import AsyncMock, patch

from astrbot_plugin_velora.club_gate import ClubGate
from smoke import BOT, GROUP, USER

CODE = 'ABCD-EFGH-IJKL-MNOP'


class PrivatePairingTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.pair = AsyncMock(return_value='linked')
        self.reply = AsyncMock()
        self.gate = ClubGate(None, {'ws_reverse_token': 'fixture'}, [str(GROUP)], str(BOT), tester=str(USER),
                             switches=dict(checkin=True, balance=True, invites=True), connected=True,
                             pair=self.pair, send_action=self.reply)
        self.gate.connected = True
        self.event = dict(post_type='message', message_type='private', sub_type='friend', self_id=BOT,
                          user_id=USER, sender={'user_id': USER}, message_id=1, time=int(time.time()),
                          message=[{'type': 'text', 'data': {'text': '绑定码 ' + CODE}}])

    async def test_strict_sender_group_text_and_ignored_events(self):
        for change in ({'post_type': 'message_sent'}, {'self_id': BOT + 1}, {'user_id': USER + 1},
                       {'user_id': USER + 1, 'sender': {'user_id': USER + 1}}, {'time': 0}, {'message_id': True},
                       {'sub_type': 'other'}, {'sub_type': 'group'}, {'sub_type': 'group', 'group_id': GROUP + 1},
                       {'sub_type': 'group', 'group_id': 0}, {'sub_type': 'group', 'group_id': None},
                       {'group_id': GROUP + 1}, {'group_id': False}, {'group_id': '0'},
                       {'message': self.event['message'] * 2}, {'message': [{'type': 'image'}]},
                       {'message_type': 'group', 'sub_type': 'normal', 'group_id': GROUP}):
            self.assertIsNone(self.gate.incoming(self.event | change))
        for text in ('绑定', '余额', '你好', CODE, '绑定码 ' + CODE + ' 和其他内容', '绑定码 ABCD-0000-1111-2222'):
            self.assertIsNone(self.gate.incoming(self.event | {'message': [{'type': 'text', 'data': {'text': text}}]}))
        self.assertFalse(self.gate.recent or self.gate.pair_tasks)
        self.pair.assert_not_called()
        self.reply.assert_not_called()

    async def test_friend_accepts_an_empty_group_field_without_relaxing_the_sender_check(self):
        with patch('sys.stdout', io.StringIO()):
            for mid, source in enumerate((None, 0), start=1):
                event = self.event | {'group_id': source, 'message_id': mid}
                self.gate.incoming(event | {'user_id': USER + 1, 'sender': {'user_id': USER + 1}})
                self.assertFalse(self.gate.pair_tasks)
                self.assertIsNone(self.gate.incoming(event))
                await self.gate.pair_tasks[USER]
                self.pair.assert_awaited_with(str(USER), str(GROUP), str(BOT), CODE)
            self.assertEqual(self.pair.await_count, 2)

    async def test_group_temporary_chat_grants_one_fixed_private_ack_only(self):
        event = self.event | {'sub_type': 'group', 'group_id': GROUP}
        sent = []

        async def check(action, self_id, user_id, message):
            text = message[0]['data']['text']
            sent.append((action, self_id, user_id, text,
                         self.gate.permit_action(action, USER + 1, text),
                         self.gate.permit_action('send_group_msg', GROUP, text),
                         self.gate.permit_action(action, USER, CODE),
                         self.gate.permit_action(action, USER, text),
                         self.gate.permit_action(action, USER, text)))
            raise TimeoutError('private data')

        self.reply.side_effect = check
        with patch('sys.stdout', io.StringIO()) as output:
            self.assertIsNone(self.gate.incoming(event))
            await self.gate.pair_tasks[USER]
            self.assertIsNone(self.gate.incoming(event))
            self.assertEqual(output.getvalue().splitlines(), [self.gate.PAIR_RECEIVED, self.gate.PAIR_LINKED,
                                                               self.gate.PRIVATE_FAILURES['timeout']])
        self.pair.assert_awaited_once_with(str(USER), str(GROUP), str(BOT), CODE)
        self.assertEqual(sent, [('send_private_msg', BOT, USER, self.gate.PAIR_REPLIES['linked'],
                                 False, False, False, True, False)])
        self.assertFalse(self.gate.pair_replies or self.gate.pair_tasks)
        self.assertNotIn(CODE, str(self.gate.recent))

    async def test_disconnection_cancels_pending_reply_without_replay(self):
        with patch('sys.stdout', io.StringIO()):
            self.gate.incoming(self.event)
            task = self.gate.pair_tasks[USER]
            self.gate.disconnected()
            await asyncio.gather(task, return_exceptions=True)
            self.gate.incoming(self.event)
        self.assertFalse(self.gate.pair_tasks)
        self.reply.assert_not_called()
