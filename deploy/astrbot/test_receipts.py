"""Delayed QQ echoes must not block commands, leak private data or cause retries."""

import asyncio
import io
import unittest
from unittest.mock import patch

from astrbot_plugin_velora.club_gate import ClubGate
from smoke import BOT, GROUP, USER


class ReceiptTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.output = self.enterContext(patch('sys.stdout', io.StringIO()))
        self.gate = ClubGate(None, {'ws_reverse_token': 'fixture'}, [str(GROUP)], str(BOT), tester=str(USER),
                             switches=dict(checkin=True, balance=True, invites=True), connected=True,
                             send_action=self.transport)
        self.gate.connected = True
        self.gate.GROUP_WAIT = 0.02
        self.gate.RECEIPT_TIMEOUT = 2
        self.frames = []
        self.futures = {}
        self.immediate = None

    async def transport(self, action, **params):
        seq = len(self.frames) + 1
        frame = self.gate.outgoing(dict(action=action, params=params, echo={'seq': seq}))
        if frame is None:
            raise PermissionError('Not authorized')
        self.frames.append(frame)
        future = self.futures[seq] = asyncio.get_running_loop().create_future()
        if self.immediate is not None:
            self.receipt(seq, self.immediate)
        return await future

    def receipt(self, seq, ok=True):
        payload = (dict(status='ok', retcode=0, data={'message_id': 99}) if ok else
                   dict(status='failed', retcode=1400, message='private error detail'))
        clean = self.gate.incoming(payload | {'echo': {'seq': seq}})
        if clean:
            self.futures[seq].set_result(clean['data'])
        return clean

    def permit(self, mid=1, command='余额'):
        self.assertTrue(self.gate.permit_command(GROUP, USER, mid, command))

    async def test_local_mention_requires_one_matching_authorization(self):
        params = dict(group_id=GROUP, self_id=str(BOT), user_id=BOT, no_cache=False)
        action = 'get_group_member_info'
        with self.assertRaises(PermissionError):
            await self.gate.call_action(action, **params)
        self.permit(command='帮助')
        for change in (dict(group_id=GROUP+1), dict(self_id=BOT+1), dict(user_id=USER), dict(user_id=float(BOT))):
            with self.assertRaises(PermissionError):
                await self.gate.call_action(action, **(params | change))
        self.assertEqual(await self.gate.call_action(action, **params), {'user_id': BOT, 'card': 'bot'})
        with self.assertRaises(PermissionError):
            await self.gate.call_action(action, **params)
        with self.assertRaises(PermissionError):
            await self.gate.call_action('get_stranger_info', user_id=BOT)
        self.assertFalse(self.frames or self.gate.pending)

    async def test_fast_results_still_require_one_permission_for_this_user(self):
        self.permit()
        self.immediate = True
        self.assertEqual(await self.gate.private_reply(USER+1, 'private'), 'unconfirmed')
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'confirmed')
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'unconfirmed')
        self.permit(2)
        self.immediate = False
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'unconfirmed')
        self.assertEqual(len(self.frames), 2)
        self.assertFalse(self.gate.pending or self.gate.private_sends)
        self.assertNotIn('private', self.output.getvalue())
        self.assertNotIn(ClubGate.PRIVATE_PENDING, self.output.getvalue())

    async def test_pending_then_late_success_no_retry_or_duplicate_marker(self):
        self.permit()
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'pending')
        self.assertEqual(self.gate.pending, {1: 'send_private_msg'})
        task, = self.gate.private_sends
        self.receipt(1)
        self.assertEqual(await task, 'confirmed')
        self.assertIsNone(self.receipt(1, False))
        self.assertEqual(len(self.frames), 1)
        self.assertFalse(self.gate.pending or self.gate.private_sends)
        self.assertEqual(self.output.getvalue().splitlines(), [ClubGate.COMMAND, ClubGate.PRIVATE_PENDING,
                                                               ClubGate.RECEIPTS['send_private_msg', True]])

    async def test_lost_receipt_expires_and_late_failure_is_not_reported_twice(self):
        self.gate.RECEIPT_TIMEOUT = 0.1
        self.permit()
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'pending')
        await asyncio.gather(*self.gate.private_sends)
        self.assertFalse(self.gate.pending or self.gate.private_sends)
        self.assertIsNone(self.receipt(1, False))
        self.assertEqual(self.output.getvalue().splitlines(), [ClubGate.COMMAND, ClubGate.PRIVATE_PENDING,
                                                               ClubGate.PRIVATE_FAILURES['timeout']])
        self.assertEqual(len(self.frames), 1)

    async def test_overlapping_sends_keep_independent_echoes_and_limit_backlog(self):
        self.gate.MAX_PRIVATE_SENDS = 2
        for mid in (1, 2, 3):
            self.permit(mid)
        self.assertEqual(await asyncio.gather(self.gate.private_reply(USER, 'one'), self.gate.private_reply(USER, 'two')),
                         ['pending', 'pending'])
        self.assertEqual(await self.gate.private_reply(USER, 'three'), 'busy')
        self.assertEqual(len(self.frames), 2)
        self.futures[2].set_exception(TimeoutError())
        await asyncio.wait(self.gate.private_sends, return_when=asyncio.FIRST_COMPLETED)
        self.assertEqual(self.gate.pending, {1: 'send_private_msg'})
        self.assertIsNone(self.receipt(2))
        self.receipt(1)
        await asyncio.gather(*self.gate.private_sends)
        self.assertFalse(self.gate.pending or self.gate.private_sends)

    async def test_disconnect_cancels_sends_and_notices_without_replaying(self):
        self.permit()
        self.assertEqual(await self.gate.private_reply(USER, 'private'), 'pending')
        task, = self.gate.private_sends
        with self.gate.watch_delay('site'):
            self.gate.connected = False
            self.gate.disconnected()
            await asyncio.gather(task, return_exceptions=True)
            self.gate.connected = True
            await asyncio.sleep(0.04)
        self.assertTrue(task.cancelled())
        self.assertFalse(self.gate.permit_command(GROUP, USER, 1, '余额'))
        self.assertFalse(self.gate.pending or self.gate.private_sends or self.gate.delay_notices)
        self.assertNotIn(ClubGate.SLOW_STEPS['site'], self.output.getvalue())
        self.assertEqual(len(self.frames), 1)

    async def test_slow_site_and_group_echo_are_distinct_and_tester_only(self):
        self.permit(command='签到')
        with self.gate.watch_delay('site'):
            await asyncio.sleep(0.04)
        self.gate.RECEIPT_TIMEOUT = 0.1
        with self.assertRaises(TimeoutError):
            await self.gate.call_action('send_group_msg', group_id=GROUP, self_id=BOT,
                                        message=[{'type': 'text', 'data': {'text': 'group reply'}}])
        self.assertFalse(self.gate.pending or self.gate.delay_notices)
        self.assertIsNone(self.receipt(1))
        self.gate.tester = None
        with self.gate.watch_delay('site'):
            self.assertFalse(self.gate.delay_notices)
        self.assertEqual(self.output.getvalue().splitlines(), [ClubGate.COMMAND, ClubGate.SLOW_STEPS['site'],
                                                               ClubGate.SLOW_STEPS['send_group_msg'],
                                                               ClubGate.RECEIPTS['send_group_msg', False]])
