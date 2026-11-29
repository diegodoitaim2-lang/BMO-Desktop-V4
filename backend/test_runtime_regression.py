"""Exercise the official runtime with a deterministic provider, no external API."""
import json
import asyncio
import threading
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nanobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from backend.nanobot_runtime import NanobotRuntime, _run_async


class FakeProvider(LLMProvider):
    def get_default_model(self):
        return 'bmo-test'

    async def chat(self, messages, **kwargs):
        if 'HOLD_FOR_CANCEL' in str(messages):
            await asyncio.sleep(30)
        if messages[-1]['role'] == 'tool':
            return LLMResponse(content='Arquivo verificado.')
        return LLMResponse(content=None, tool_calls=[ToolCallRequest(
            id='test-write', name='write_file', arguments={'path': 'chat-result.txt', 'content': 'BMO OK'})])


class RuntimeRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='bmo-runtime-test-')
        cls.home = Path(cls.temp.name)
        cls.config = cls.home / 'config.json'
        cls.config.write_text(json.dumps({'agents': {'defaults': {'model': 'bmo-test'}}}))
        with patch('nanobot.providers.factory.make_provider', return_value=FakeProvider(provider_name='bmo-test')):
            cls.runtime = NanobotRuntime.initialize(Path(__file__).resolve().parents[1], cls.config,
                                                    cls.home / 'workspace', cls.home, {})

    @classmethod
    def tearDownClass(cls):
        NanobotRuntime.reset()
        cls.temp.cleanup()

    def test_chat_executes_real_file_tool(self):
        reply = self.runtime.chat('Crie e verifique o arquivo.', 'bmo_desktop:test')
        self.assertEqual(reply, 'Arquivo verificado.')
        self.assertEqual((self.home / 'workspace/chat-result.txt').read_text(), 'BMO OK')

    def test_http_and_chat_share_registry(self):
        self.assertIs(self.runtime.registry, self.runtime.agent_loop.tools)
        self.assertTrue(self.runtime.execute_tool('list_dir', {'path': '.'})['ok'])

    def test_sandbox_and_commands(self):
        outside = self.home / 'outside.txt'
        outside.write_text('private')
        self.assertFalse(self.runtime.execute_tool('read_file', {'path': str(outside)})['ok'])
        self.assertNotIn('exec', self.runtime.tool_names)
        self.assertNotIn('run_cli_app', self.runtime.tool_names)

    def test_memory_roundtrip(self):
        self.assertTrue(self.runtime.append_history('Teste de memoria')['ok'])
        self.assertTrue(self.runtime.memory_payload()['ok'])

    def test_subagent_executes_and_reports_real_result(self):
        result = self.runtime.execute_tool('subagent', {'action': 'create', 'task': 'Crie o arquivo.', 'label': 'regression', 'wait': True})
        self.assertTrue(result['ok'], result)
        tasks = self.runtime.subagent_items()
        task = next(item for item in tasks if item['title'] == 'regression')
        self.assertEqual(task['status'], 'concluido', task)
        self.assertIn('Arquivo verificado', task['result'])
        checked = self.runtime.execute_tool('subagent', {'action': 'check', 'task_id': task['id']})
        self.assertTrue(checked['ok'], checked)

    def test_subagent_send_and_cancel(self):
        started = self.runtime.spawn_subagent('HOLD_FOR_CANCEL', 'cancel-regression')
        self.assertTrue(started['ok'], started)
        task_id = started['id']
        sent = self.runtime.execute_tool('subagent', {'action': 'send', 'task_id': task_id, 'message': 'Interrompa a tarefa.'})
        self.assertTrue(sent['ok'], sent)
        stopped = self.runtime.execute_tool('subagent', {'action': 'cancel', 'task_id': task_id})
        self.assertTrue(stopped['ok'], stopped)
        checked = self.runtime.execute_tool('subagent', {'action': 'check', 'task_id': task_id})
        self.assertTrue(checked['ok'], checked)
        self.assertIn(json.loads(checked['result'])['state'], ['cancelled', 'stopping'])

    def test_unknown_tool_reports_error(self):
        result = self.runtime.execute_tool('does_not_exist', {})
        self.assertFalse(result['ok'])
        self.assertIn('not found', result['error'])

    def test_timeout_cancels_underlying_work(self):
        cancelled = threading.Event()
        async def wait():
            try:
                await asyncio.sleep(30)
            finally:
                cancelled.set()
        with self.assertRaises(TimeoutError):
            _run_async(wait(), timeout=.05)
        self.assertTrue(cancelled.wait(1))

    def test_cron_lifecycle_and_execution(self):
        rt = self.runtime
        created = rt.execute_tool('cron', {'action': 'add', 'message': 'Crie o arquivo de teste.', 'every_seconds': 3600, 'name': 'regression'})
        self.assertTrue(created['ok'], created)
        jobs = rt._cron_service.list_jobs(include_disabled=True)
        job = next(j for j in jobs if j.name == 'regression')
        for action in ['disable', 'enable']:
            self.assertTrue(rt.execute_tool('cron', {'action': action, 'job_id': job.id})['ok'])
        self.assertTrue(rt.execute_tool('cron', {'action': 'update', 'job_id': job.id, 'name': 'updated'})['ok'])
        self.assertTrue(_run_async(rt._cron_service.run_job(job.id)))
        history = rt.execute_tool('cron', {'action': 'history', 'job_id': job.id})
        self.assertTrue(history['ok'], history)
        self.assertEqual(rt._cron_service.get_job(job.id).state.last_status, 'ok')
        self.assertTrue(rt.execute_tool('cron', {'action': 'remove', 'job_id': job.id})['ok'])

    def test_session_delete_removes_persisted_messages(self):
        self.runtime.chat('teste', 'bmo_desktop:delete-test')
        self.assertTrue(any(x['key'] == 'bmo_desktop:delete-test' for x in self.runtime.sessions.list_sessions()))
        self.assertTrue(self.runtime.delete_session('delete-test'))
        self.assertFalse(any(x['key'] == 'bmo_desktop:delete-test' for x in self.runtime.sessions.list_sessions()))

    def test_backup_preserves_existing_bytes_once(self):
        from backend.migration_backup import prepare_upgrade_backup
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            (home / 'history').mkdir()
            original = home / 'history' / 'session.json'
            original.write_bytes(b'{"preserve":true}')
            backup = prepare_upgrade_backup(home)
            self.assertEqual((backup / 'history/session.json').read_bytes(), original.read_bytes())
            self.assertIsNone(prepare_upgrade_backup(home))


if __name__ == '__main__':
    unittest.main()
