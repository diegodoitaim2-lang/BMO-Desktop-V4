"""Behavioral tests for desktop controls using the real pinned runtime."""
import base64
import io
import json
from pathlib import Path
import sys
import tempfile
import time
import threading
import asyncio
import unittest
import contextlib
from unittest.mock import patch, AsyncMock
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.nanobot_runtime import NanobotRuntime, _run_async
from nanobot.providers.base import LLMProvider, LLMResponse, ToolCallRequest


class Provider(LLMProvider):
    mode = 'chat'
    def get_default_model(self):
        return 'test'
    async def chat(self, messages, **kwargs):
        if self.mode == 'hold':
            self.started.set()
            await asyncio.sleep(30)
        if messages[-1]['role'] == 'tool':
            return LLMResponse(content='Concluido e verificado.')
        if self.mode == 'dream':
            return LLMResponse(content=None, tool_calls=[ToolCallRequest('dream-memory', 'write_file',
                {'path': 'memory/MEMORY.md', 'content': 'Memoria consolidada pelo teste.'})])
        return LLMResponse(content='Resposta de teste para a sessao.')


class FeaturesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bmo-features-')
        self.home = Path(self.temp.name)
        config = self.home / 'config/config.json'
        config.parent.mkdir()
        config.write_text(json.dumps({'agents': {'defaults': {'model': 'test'}}}))
        self.provider = Provider(provider_name='test')
        self.provider.started = threading.Event()
        with patch('nanobot.providers.factory.make_provider', return_value=self.provider):
            self.rt = NanobotRuntime.initialize(Path(__file__).resolve().parents[1], config,
                                               self.home / 'workspace', self.home, {})
        self.features = self.rt.features

    def tearDown(self):
        NanobotRuntime.reset()
        self.temp.cleanup()

    def call(self, action, **fields):
        return self.features.handle({'action': action, **fields})

    def test_goal_requires_explicit_control_and_persists(self):
        denied = self.rt.execute_tool('create_goal', {'objective': 'involuntario'})
        self.assertFalse(denied['ok'])
        self.assertTrue(self.call('goal.create', sessionId='goal-test', objective='Concluir tarefa de teste')['ok'])
        self.assertEqual(self.call('goal.status', sessionId='goal-test')['goal']['status'], 'active')
        self.assertTrue(self.call('goal.update', sessionId='goal-test', operation='block', recap='Aguardando arquivo')['ok'])
        self.assertEqual(self.call('goal.status', sessionId='goal-test')['goal']['status'], 'blocked')

    def test_runtime_inspection_and_scratchpad_permissions(self):
        result = self.call('runtime.inspect', key='model')
        self.assertTrue(result['ok'], result)
        self.assertFalse(self.call('scratchpad.set', key='nota', value='teste')['ok'])
        self.call('configure', settings={'allowRuntimeChanges': True})
        self.assertTrue(self.call('scratchpad.set', key='nota', value='teste')['ok'])
        self.assertIn('teste', self.call('runtime.inspect', key='scratchpad.nota')['result'])

    def test_cli_app_requires_permission_and_runs_registered_argv(self):
        from nanobot.apps.cli import CliAppManager
        manager = CliAppManager(workspace=self.rt.paths.workspace)
        manager._save_installed({'fixture-app': {'entry_point': sys.executable}})
        app = {'name': 'fixture-app', 'entry_point': sys.executable, 'display_name': 'Test fixture'}
        with patch.object(CliAppManager, 'get_app', return_value=app):
            self.assertFalse(self.call('apps.run', name='fixture-app', args=['-c', 'print("fixture")'])['ok'])
            self.call('configure', settings={'cliAppsEnabled': True})
            result = self.call('apps.run', name='fixture-app', args=['-c', 'print("fixture")'])
            self.assertTrue(result['ok'], result)
            self.assertIn('fixture', result['result'])
            result = self.call('apps.run', name='fixture-app', args=['-c', 'raise SystemExit(3)'])
            self.assertFalse(result['ok'], result)

    def test_command_permission_restricts_actual_execution(self):
        self.assertFalse(self.call('command.run', command='python-version')['ok'])
        self.call('configure', settings={'commandsEnabled': True})
        self.assertTrue(self.call('command.run', command='python-version')['ok'])
        blocked = self.rt.execute_tool('exec', {'command': 'python -c "print(123)"'})
        self.assertFalse(blocked['ok'], blocked)
        self.call('configure', settings={'commandsEnabled': False})
        self.assertNotIn('exec', self.rt.tool_names)

    def test_advanced_file_operations_and_permission_revocation(self):
        def execute(name, **params):
            result = self.call('files.execute', name=name, params=params)
            self.assertTrue(result['ok'], result)
            return result
        execute('write_file', path='advanced.txt', content='alfa\nalfa\nbeta\n')
        execute('read_file', path='advanced.txt')
        execute('edit_file', path='advanced.txt', old_text='alfa', new_text='gama', occurrence=2, expected_replacements=1)
        self.assertEqual((self.rt.paths.workspace / 'advanced.txt').read_text(), 'alfa\ngama\nbeta\n')
        found = execute('find_files', path='.', glob='*.txt', type='txt', include_dirs=False)
        self.assertIn('advanced.txt', found['result'])
        for mode in ('files_with_matches', 'count'):
            self.assertIn('advanced.txt', execute('grep', path='.', pattern='gama', output_mode=mode)['result'])
        self.call('configure', settings={'filesEnabled': False, 'webEnabled': False})
        self.assertFalse(self.call('files.execute', name='write_file', params={'path': 'blocked.txt', 'content': 'bad'})['ok'])
        self.assertNotIn('web_fetch', self.rt.tool_names)
        self.assertFalse((self.rt.paths.workspace / 'blocked.txt').exists())
        self.call('configure', settings={'filesEnabled': True, 'webEnabled': True})
        execute('write_file', path='restored.txt', content='OK')
        self.assertTrue((self.rt.paths.workspace / 'restored.txt').is_file())

    def test_stop_cancels_actual_direct_provider_work(self):
        self.provider.mode = 'hold'
        stopped = threading.Event()
        def chat():
            try:
                self.rt.chat('Esperar ate ser interrompido.', 'bmo_desktop:stop-test')
            except Exception:
                stopped.set()
        thread = threading.Thread(target=chat)
        thread.start()
        self.assertTrue(self.provider.started.wait(2))
        self.call('session.stop', sessionId='stop-test')
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertTrue(stopped.is_set())

    def test_dream_updates_real_memory_and_cursor(self):
        self.rt.append_history('Fato duradouro para teste de consolidacao.')
        before = self.rt.agent_loop.context.memory.get_last_dream_cursor()
        self.provider.mode = 'dream'
        result = self.call('dream.run')
        self.assertTrue(result['ok'], result)
        memory = self.rt.agent_loop.context.memory
        self.assertGreater(memory.get_last_dream_cursor(), before)
        self.assertIn('consolidada', memory.read_memory())

    def test_incomplete_dream_does_not_advance_cursor(self):
        from nanobot.bus.events import OutboundMessage
        memory = self.rt.agent_loop.context.memory
        memory.append_history('Nao descartar este fato.')
        before = memory.get_last_dream_cursor()
        response = OutboundMessage(channel='bmo_desktop', chat_id='local', content='Incompleto', metadata={'_stop_reason': 'max_iterations'})
        with patch.object(self.rt.agent_loop, 'process_direct', new=AsyncMock(return_value=response)):
            with self.assertRaises(RuntimeError):
                self.call('dream.run')
        self.assertEqual(memory.get_last_dream_cursor(), before)

    def test_clear_removes_legacy_journal_and_sessions_but_preserves_memory(self):
        self.rt.chat('Conversa a remover.', 'bmo_desktop:erase-test')
        self.rt.append_history('Registro legado sem chave de sessao.')
        self.rt.memory_store.write_memory('Memoria consolidada preservada.')
        self.rt.clear_conversations()
        self.assertEqual(self.rt.memory_store.history_file.read_text(), '')
        self.assertFalse(self.rt.sessions.list_sessions())
        self.assertIn('preservada', self.rt.memory_store.read_memory())

    def test_background_schedules_and_heartbeat_skip_empty(self):
        self.assertTrue(self.call('heartbeat.run')['skipped'])
        self.call('configure', settings={'dreamEnabled': True, 'heartbeatEnabled': True, 'heartbeatMinutes': 5})
        jobs = self.rt._cron_service.list_jobs(include_disabled=True)
        self.assertEqual({j.id for j in jobs}, {'dream', 'heartbeat'})
        self.call('heartbeat.save', text='## Active tasks\n- Verifique a tarefa de teste.')
        result = self.call('heartbeat.run')
        self.assertTrue(result['ok'])
        self.assertIn('Resposta de teste', result['result'])
        self.call('configure', settings={'dreamEnabled': False, 'heartbeatEnabled': False})
        self.assertEqual(self.rt._cron_service.list_jobs(include_disabled=True), [])

    def test_skills_install_disabled_review_enable_delete(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as z:
            z.writestr('SKILL.md', '---\nname: minha-skill\ndescription: Uma skill de teste\n---\n\n# Minha skill\n')
        self.call('skills.install', name='minha-skill', zip=base64.b64encode(output.getvalue()).decode())
        skill = next(s for s in self.call('skills.list')['skills'] if s['name'] == 'minha-skill')
        self.assertFalse(skill['enabled'])
        self.assertIn('Uma skill', self.call('skills.detail', name='minha-skill')['data']['raw_markdown'])
        self.call('skills.enable', name='minha-skill', enabled=True)
        self.assertNotIn('minha-skill', self.features.disabled_skills)
        self.call('skills.delete', name='minha-skill')
        self.assertFalse((self.rt.paths.workspace / 'skills/minha-skill').exists())

    def test_skill_zip_traversal_and_builtin_delete_rejected(self):
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w') as z:
            z.writestr('../escape.txt', 'bad')
            z.writestr('SKILL.md', '# bad')
        with self.assertRaises(ValueError):
            self.call('skills.install', name='unsafe', zip=base64.b64encode(output.getvalue()).decode())
        with self.assertRaises(Exception):
            self.call('skills.delete', name='memory')

    def test_message_delivery_includes_attachment_and_buttons(self):
        file = self.rt.paths.workspace / 'anexo.txt'
        file.write_text('Anexo de teste')
        result = self.call('message.send', text='Mensagem separada', media=[str(file)], buttons=[['Confirmar']])
        self.assertTrue(result['ok'], result)
        delivered = self.call('inbox')['data'][-1]
        self.assertEqual(delivered['text'], 'Mensagem separada')
        self.assertEqual(delivered['media'], [str(file)])
        self.assertEqual(delivered['buttons'], [['Confirmar']])
        self.assertFalse(self.call('message.send', text='Nao enviar', channel='canal-inexistente')['ok'])

    def test_image_generation_writes_valid_artifact_and_preview(self):
        from nanobot.providers.image_generation import GeneratedImageResponse
        from PIL import Image
        output = io.BytesIO()
        Image.new('RGB', (8, 8), 'green').save(output, format='PNG')
        encoded = 'data:image/png;base64,' + base64.b64encode(output.getvalue()).decode()
        class Images:
            async def generate(self, **kwargs):
                return GeneratedImageResponse(images=[encoded], content='', raw={})
        self.call('configure', settings={'imagesEnabled': True})
        with patch('nanobot.agent.tools.image_generation.ImageGenerationTool._provider_client', return_value=Images()):
            result = self.call('images.generate', prompt='Imagem de teste')
            self.assertTrue(result['ok'], result)
            self.assertTrue(Path(result['data']['artifacts'][0]['path']).is_file())
            self.assertTrue(result['images'][0]['url'].startswith('data:image/png;base64,'))
            outside = self.home / 'outside.png'
            outside.write_bytes(output.getvalue())
            self.assertFalse(self.call('images.generate', prompt='Editar', references=[str(outside)])['ok'])

    def test_weather_uses_fixed_host_and_encodes_city(self):
        response = io.BytesIO(json.dumps({'current_condition': [{'temp_C': '25'}]}).encode())
        with patch('urllib.request.urlopen', return_value=contextlib.closing(response)) as fetch:
            result = self.call('weather', city='Sao Paulo/../../?evil=1')
            self.assertEqual(result['data']['current_condition'][0]['temp_C'], '25')
            self.assertTrue(fetch.call_args.args[0].startswith('https://wttr.in/Sao%20Paulo%2F'))

    def test_config_rejects_invalid_intervals_and_channels_no_secret_echo(self):
        with self.assertRaises(ValueError):
            self.call('configure', settings={'heartbeatMinutes': 0})
        result = self.call('channels.save', channels={'telegram': {'enabled': False, 'token': 'private-fixture'}})
        self.assertNotIn('private-fixture', json.dumps(result))
        self.assertFalse(result['data'].get('websocket', {}).get('running', False))
        saved = json.loads((self.home / 'config/nanobot_config.json').read_text())
        self.assertEqual(saved['channels']['telegram']['token'], 'private-fixture')

    def test_sessions_handles_read_search_and_delivery(self):
        self.rt.chat('Informacao sobre jabuticaba.', 'bmo_desktop:target')
        self.rt.chat('Origem da mensagem.', 'bmo_desktop:source')
        from nanobot.session.session_handles import SessionHandleResolver
        handles = _run_async(SessionHandleResolver(self.rt.sessions).alist_all())
        handle = next(h.name for h in handles if h.session_key == 'bmo_desktop:target')
        self.assertIn('@' + handle, self.call('sessions.list', sessionId='source')['data'])
        self.assertTrue(self.call('sessions.read', sessionId='source', target='@' + handle)['ok'])
        self.assertTrue(self.call('sessions.search', sessionId='source', query='jabuticaba')['data']['results'])
        self.assertTrue(self.call('sessions.send', sessionId='source', target='@' + handle, text='Nova mensagem entre sessoes')['ok'])
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            row = _run_async(self.rt.sessions.state.read('bmo_desktop:target'))
            if 'Nova mensagem entre sessoes' in str(row.messages):
                break
            time.sleep(.02)
        else:
            self.fail('Mensagem nao foi entregue a sessao de destino')


if __name__ == '__main__':
    unittest.main()
