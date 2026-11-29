"""Real local HTTP regression checks; never touch the user's BMO home."""
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

_home = tempfile.TemporaryDirectory(prefix="bmo-http-test-")
os.environ['BMO_HOME'] = _home.name
import bmo_backend as b


class HttpRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        b.ensure_runtime_config()
        cls.server = b.ThreadingHTTPServer(('127.0.0.1', 0), b.BmoHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        for handler in b.logger.handlers[:]:
            if getattr(handler, "baseFilename", None) == str(Path(_home.name) / "logs" / "bmo.log"):
                b.logger.removeHandler(handler)
                handler.close()
        _home.cleanup()

    def request(self, method, path, payload=None, token=True, origin=None, raw=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['X-BMO-Token'] = b._BMO_API_TOKEN
        if origin is not None:
            headers['Origin'] = origin
        body = raw if raw is not None else (json.dumps(payload) if payload is not None else None)
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        result = response.status, dict(response.getheaders()), response.read()
        connection.close()
        return result

    def test_authentication(self):
        self.assertEqual(self.request('GET', '/api/health', token=False)[0], 200)
        self.assertEqual(self.request('GET', '/api/history', token=False)[0], 401)
        self.assertEqual(self.request('POST', '/api/reminders', {}, token=False)[0], 401)
        self.assertEqual(self.request('GET', '/api/history')[0], 200)

    def test_cors(self):
        for origin in ['http://localhost.evil.test', 'http://[', 'http://localhost@evil.test']:
            status, headers, _ = self.request('GET', '/api/health', origin=origin)
            self.assertEqual(status, 200)
            self.assertNotIn('Access-Control-Allow-Origin', headers)
        for origin in ['http://localhost:5173', 'http://127.0.0.1:5173', 'null']:
            self.assertEqual(self.request('GET', '/api/health', origin=origin)[1].get('Access-Control-Allow-Origin'), origin)

    def test_malformed_json(self):
        for body in ['{', '[]', 'null', '42']:
            self.assertEqual(self.request('POST', '/api/reminders', raw=body)[0], 400)

    def test_first_chat_keeps_same_session_in_engine_and_ui(self):
        used = []
        def answer(message, language, session_id):
            used.append(session_id)
            return 'Resposta isolada do teste'
        with patch.object(b, 'ask_nanobot', side_effect=answer):
            status, _, body = self.request('POST', '/api/chat', {'message': 'Uma pergunta neutra de astronomia.'})
        self.assertEqual(status, 200)
        result = json.loads(body)
        self.assertEqual(used, [result['sessionId']])
        self.assertTrue(result['sessionId'])

    def test_empty_runtime_response_does_not_crash_saving_history(self):
        with patch.object(b.nanobot_integration, 'chat', return_value=None):
            status, _, body = self.request('POST', '/api/chat', {'message': 'Outra pergunta neutra de astronomia.'})
        self.assertEqual(status, 200)
        self.assertIn('circuitos', json.loads(body)['reply'])

    def test_reminder_lifecycle_persists(self):
        def post(payload):
            status, _, body = self.request('POST', '/api/reminders', payload)
            self.assertEqual(status, 200)
            return json.loads(body)['items']
        items = post({'action': 'create', 'text': 'regression', 'dueAt': 1})
        item_id = items[-1]['id']
        self.assertTrue(post({'action': 'notify', 'id': item_id})[-1]['notified'])
        snoozed = post({'action': 'snooze', 'id': item_id, 'minutes': 2})[-1]
        self.assertFalse(snoozed['notified'])
        self.assertGreater(snoozed['dueAt'], 1)
        self.assertTrue(post({'action': 'complete', 'id': item_id})[-1]['completed'])
        self.assertTrue(json.loads(b.REMINDERS_FILE.read_text())['items'][-1]['completed'])
        self.assertFalse(any(x['id'] == item_id for x in post({'action': 'delete', 'id': item_id})))


if __name__ == '__main__':
    unittest.main()
