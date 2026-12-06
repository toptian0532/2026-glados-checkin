import os
import unittest
from unittest import mock

import checkin


COOKIE = 'gld:sess=synthetic-session; gld:sess.sig=synthetic-signature'
USER_AGENT = 'Mozilla/5.0 SyntheticBrowser/1.0'
STATUS = {'code': 0, 'data': {'email': 'hidden@example.invalid', 'leftDays': 146}}
POINTS = {'points': 137, 'history': []}


class OfflineTestCase(unittest.TestCase):
    def setUp(self):
        network = mock.patch(
            'requests.sessions.Session.request',
            side_effect=AssertionError('Live HTTP disabled in regression tests'),
        )
        network.start()
        self.addCleanup(network.stop)


class MonitorModeTests(OfflineTestCase):
    @mock.patch('checkin.requests.post')
    @mock.patch('checkin.requests.get')
    def test_monitor_mode_never_submits_checkin(self, get, post):
        env = {
            'GLADOS_COOKIE': COOKIE,
            'GLADOS_USER_AGENT': USER_AGENT,
            'CHECKIN_MONITOR_ONLY': 'true',
        }

        def fake_get(url, **kwargs):
            response = mock.Mock(status_code=200)
            response.json.return_value = STATUS if url.endswith('/api/user/status') else POINTS
            return response

        get.side_effect = fake_get
        with mock.patch.dict(os.environ, env, clear=True):
            code = checkin.main()

        self.assertEqual(code, 0)
        self.assertEqual(post.call_count, 0)
        requested = [call.args[0] for call in get.call_args_list]
        self.assertTrue(requested)
        self.assertTrue(
            all(
                path.endswith(('/api/user/status', '/api/user/points'))
                for path in requested
            )
        )
        self.assertFalse(any('/api/user/checkin' in path for path in requested))

    @mock.patch('checkin.pushplus')
    @mock.patch('checkin.requests.get')
    def test_monitor_alerts_and_still_exits_zero_when_session_rejected(self, get, pushplus):
        env = {
            'GLADOS_COOKIE': COOKIE,
            'GLADOS_USER_AGENT': USER_AGENT,
            'CHECKIN_MONITOR_ONLY': 'true',
            'PUSHPLUS_TOKEN': 'synthetic-token',
        }
        get.return_value = mock.Mock(status_code=401)
        with mock.patch.dict(os.environ, env, clear=True):
            code = checkin.main()

        self.assertEqual(code, 0)
        pushplus.assert_called_once()

    @mock.patch('checkin.pushplus')
    @mock.patch('checkin.requests.get')
    def test_monitor_stays_silent_when_status_is_readable(self, get, pushplus):
        env = {
            'GLADOS_COOKIE': COOKIE,
            'GLADOS_USER_AGENT': USER_AGENT,
            'CHECKIN_MONITOR_ONLY': 'true',
            'PUSHPLUS_TOKEN': 'synthetic-token',
        }

        def fake_get(url, **kwargs):
            response = mock.Mock(status_code=200)
            response.json.return_value = STATUS if url.endswith('/api/user/status') else POINTS
            return response

        get.side_effect = fake_get
        with mock.patch.dict(os.environ, env, clear=True):
            code = checkin.main()

        self.assertEqual(code, 0)
        pushplus.assert_not_called()


if __name__ == '__main__':
    unittest.main()
