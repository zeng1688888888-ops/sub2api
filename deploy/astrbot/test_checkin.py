"""Only the earnings of this check-in may appear in a group receipt."""

import unittest

from astrbot_plugin_velora.club_gate import ClubGate
from astrbot_plugin_velora.velora import checkin_text


class CheckinTests(unittest.TestCase):
    def test_bonus_is_included_once_without_balance(self):
        text = checkin_text(dict(streak=30, already_checked_in=False, base_cents=3, bonus_cents=300,
                                 total_reward_cents=303, balance=123.45, user_id=56789))
        self.assertEqual(text, '签到成功，连续 30 天！今日获得 $3.03（含连签奖励 $3.00），已存入网站账户。')

    def test_duplicate_never_displays_credit_again(self):
        self.assertEqual(checkin_text(dict(streak=7, already_checked_in=True, total_reward_cents=35)),
                         '今天已经签过到啦，连续 7 天！')

    def test_exhausted_and_partial_budget(self):
        info = dict(streak=2, already_checked_in=False, limited=True, total_reward_cents=0)
        text = checkin_text(info)
        self.assertIn('签到照常记录', text)
        self.assertNotIn('已存入', text)
        self.assertIn('今日获得 $0.02', checkin_text(info | {'total_reward_cents': 2}))

    def test_local_checkbox_cannot_silence_online_disabled_notice(self):
        for connected in (False, True):
            gate = ClubGate(None, {'ws_reverse_token': 'fixture'}, ['2200001'], '1200001', connected=connected,
                            switches=dict(checkin=False, balance=False, invites=False))
            self.assertEqual('签到' in gate.commands, connected)
