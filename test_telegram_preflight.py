import unittest
import urllib.error
from unittest.mock import mock_open, patch

from telegram_preflight import telegram_call, verify_destination


class TelegramPreflightTests(unittest.TestCase):
    @patch("telegram_preflight.time.sleep")
    @patch("telegram_preflight.urllib.request.urlopen")
    def test_telegram_call_retries_transient_connection_reset(self, urlopen, sleep):
        response = mock_open(read_data=b'{"ok": true, "result": {"id": 123}}').return_value
        urlopen.side_effect = [
            urllib.error.URLError(ConnectionResetError("connection reset")),
            response,
        ]
        self.assertEqual(telegram_call("token", "getMe"), {"id": 123})
        self.assertEqual(urlopen.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("telegram_preflight.urllib.request.urlopen")
    def test_telegram_call_does_not_retry_non_transient_url_error(self, urlopen):
        urlopen.side_effect = urllib.error.URLError("certificate verification failed")
        with self.assertRaises(urllib.error.URLError):
            telegram_call("token", "getMe")
        self.assertEqual(urlopen.call_count, 1)

    @patch("telegram_preflight.telegram_call")
    def test_channel_requires_bot_admin_with_post_permission(self, call):
        call.side_effect = [
            {"id": 123, "username": "PitchIQPicks_bot"},
            {"id": -100123, "type": "channel"},
            {"status": "administrator", "can_post_messages": True},
        ]
        result = verify_destination("token", "@pitchiq_picks")
        self.assertEqual(result, {"bot_id": 123, "chat_type": "channel"})
        self.assertEqual([entry.args[1] for entry in call.call_args_list],
                         ["getMe", "getChat", "getChatMember"])

    @patch("telegram_preflight.telegram_call")
    def test_channel_rejects_bot_without_admin_rights(self, call):
        call.side_effect = [
            {"id": 123, "username": "PitchIQPicks_bot"},
            {"id": -100123, "type": "channel"},
            {"status": "member", "can_post_messages": False},
        ]
        with self.assertRaisesRegex(RuntimeError, "not an administrator"):
            verify_destination("token", "@pitchiq_picks")

    @patch("telegram_preflight.telegram_call")
    def test_channel_rejects_admin_without_post_permission(self, call):
        call.side_effect = [
            {"id": 123, "username": "PitchIQPicks_bot"},
            {"id": -100123, "type": "channel"},
            {"status": "administrator", "can_post_messages": False},
        ]
        with self.assertRaisesRegex(RuntimeError, "cannot post messages"):
            verify_destination("token", "@pitchiq_picks")

    @patch("telegram_preflight.telegram_call")
    def test_group_member_is_accepted(self, call):
        call.side_effect = [
            {"id": 123, "username": "PitchIQPicks_bot"},
            {"id": -123, "type": "supergroup"},
            {"status": "member"},
        ]
        self.assertEqual(verify_destination("token", "-123"),
                         {"bot_id": 123, "chat_type": "supergroup"})

    @patch("telegram_preflight.telegram_call")
    def test_private_chat_is_checked_without_group_membership_call(self, call):
        call.side_effect = [
            {"id": 123, "username": "PitchIQPicks_bot"},
            {"id": 456, "type": "private"},
        ]
        self.assertEqual(verify_destination("token", "456"),
                         {"bot_id": 123, "chat_type": "private"})
        self.assertEqual(call.call_count, 2)

    def test_missing_credentials_fail_closed(self):
        with self.assertRaisesRegex(RuntimeError, "token is missing"):
            verify_destination("", "@pitchiq_picks")
        with self.assertRaisesRegex(RuntimeError, "destination is missing"):
            verify_destination("token", "")


if __name__ == "__main__":
    unittest.main()
