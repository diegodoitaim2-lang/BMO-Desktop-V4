"""Desktop controls for the pinned Nanobot API. No arbitrary Python/RPC entrypoint."""
from __future__ import annotations

import base64
import asyncio
import io
import json
import re
import shutil
import stat
import tempfile
import threading
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

DEFAULTS = {'dreamEnabled': False, 'dreamMinutes': 60, 'heartbeatEnabled': False,
            'heartbeatMinutes': 30, 'commandsEnabled': False, 'allowRuntimeChanges': False,
            'cliAppsEnabled': False,
            'filesEnabled': True, 'webEnabled': True,
            'imagesEnabled': False, 'imageProvider': 'openrouter',
            'imageModel': 'openai/gpt-5.4-image-2'}
# Fixed read-only command forms. Do not turn interpreters into unrestricted shells.
COMMANDS = {'python-version': 'python --version', 'node-version': 'node --version',
            'git-status': 'git status --short'}
ALLOW_PATTERNS = [r'^python --version$', r'^node --version$', r'^git status --short$']


def atomic_json(path: Path, value: Any):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


class Features:
    def __init__(self, runtime):
        self.rt = runtime
        self.path = runtime.paths.app_data / 'config' / 'bmo_features.json'
        self.lock = threading.RLock()
        self.settings = dict(DEFAULTS)
        if self.path.exists():
            saved = json.loads(self.path.read_text(encoding='utf-8-sig'))
            self.settings.update({k: v for k, v in saved.items() if k in DEFAULTS})
        self.background_results = {}
        self.background_lock = asyncio.Lock()
        self.background_task = None
        self.disabled_skills = set(runtime._config.agents.defaults.disabled_skills)

    def run(self, coroutine):
        from backend.nanobot_runtime import _run_async
        return _run_async(coroutine)

    def configure(self, changes):
        if not isinstance(changes, dict) or set(changes) - set(DEFAULTS):
            raise ValueError('Configuracoes desconhecidas.')
        next_settings = {**self.settings, **changes}
        for key in ('dreamEnabled', 'heartbeatEnabled', 'commandsEnabled', 'allowRuntimeChanges', 'imagesEnabled', 'cliAppsEnabled', 'filesEnabled', 'webEnabled'):
            if type(next_settings[key]) is not bool:
                raise ValueError('Permissoes devem ser verdadeiras ou falsas.')
        for key in ('dreamMinutes', 'heartbeatMinutes'):
            value = next_settings[key]
            if type(value) is not int or not 1 <= value <= 10080:
                raise ValueError('Intervalo deve ficar entre 1 e 10080 minutos.')
        for key in ('imageProvider', 'imageModel'):
            if not isinstance(next_settings[key], str) or not 1 <= len(next_settings[key]) <= 200:
                raise ValueError('Provedor/modelo de imagem invalido.')
        old = self.settings
        self.settings = next_settings
        try:
            self.apply()
            atomic_json(self.path, self.settings)
        except Exception:
            self.settings = old
            self.apply()
            raise
        return self.status()

    def apply(self):
        """Register only affected controls; never replace the active session owner."""
        from nanobot.agent.tools.context import ToolContext
        from nanobot.agent.tools.runtime_control import AgentRuntimeControl
        from nanobot.agent.tools.self import MyTool
        from nanobot.agent.tools.shell import ExecTool
        from nanobot.agent.tools.cli_apps import CliAppsTool
        from nanobot.agent.tools.exec_session import ExecSessionTool, ListExecSessionsTool
        from nanobot.agent.tools.image_generation import register_image_generation_tool
        from nanobot.cron.types import CronJob, CronPayload, CronSchedule
        rt, cfg = self.rt, self.rt._config
        cfg.tools.exec.enable = self.settings['commandsEnabled']
        cfg.tools.exec.allow_patterns = ALLOW_PATTERNS.copy()
        cfg.tools.exec.max_runtime = 30
        cfg.tools.cli_apps.enable = self.settings['cliAppsEnabled']
        cfg.tools.file.enable = self.settings['filesEnabled']
        cfg.tools.web.enable = self.settings['webEnabled']
        cfg.tools.my.enable = True
        cfg.tools.my.allow_set = self.settings['allowRuntimeChanges']
        cfg.tools.image_generation.enabled = self.settings['imagesEnabled']
        cfg.tools.image_generation.provider = self.settings['imageProvider']
        cfg.tools.image_generation.model = self.settings['imageModel']
        ctx = ToolContext(config=cfg.tools, network=cfg.network, workspace=str(rt.paths.workspace),
                          bus=rt._agent_loop.bus, sessions=rt.sessions,
                          exec_session_manager=rt._agent_loop._exec_session_manager,
                          runtime_control=AgentRuntimeControl(rt._agent_loop), timezone='America/Sao_Paulo')
        for cls, name in ((MyTool, 'my'), (ExecTool, 'exec'),
                          (CliAppsTool, 'run_cli_app'),
                          (ExecSessionTool, 'exec_session'), (ListExecSessionsTool, 'list_exec_sessions')):
            if cls.enabled(ctx):
                rt.registry.register(cls.create(ctx))
            else:
                rt.registry.unregister(name)
        from nanobot.agent.tools.loader import ToolLoader
        for cls in ToolLoader().discover():
            if getattr(cls, 'config_key', None) in {'file', 'web'}:
                tool = cls.create(ctx)
                if cls.enabled(ctx):
                    rt.registry.register(tool)
                else:
                    rt.registry.unregister(tool.name)
        register_image_generation_tool(cfg, rt.registry, workspace=rt.paths.workspace)
        async def schedules():
            for name in ('dream', 'heartbeat'):
                if self.settings[name + 'Enabled']:
                    rt._cron_service.register_system_job(CronJob(
                        id=name, name=name,
                        schedule=CronSchedule(kind='every', every_ms=self.settings[name + 'Minutes'] * 60000),
                        payload=CronPayload(kind='system_event')))
                else:
                    rt._cron_service.remove_system_job(name)
        self.run(schedules())

    def tool(self, name, params, session='local', *, allow_goal=False):
        if not isinstance(session, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', session):
            raise ValueError('Identificador de conversa invalido.')
        result = self.rt.execute_tool(name, params, 'bmo_desktop:' + session, allow_goal=allow_goal)
        if result.get('ok') and isinstance(result.get('result'), str):
            try:
                result['data'] = json.loads(result['result'])
            except ValueError:
                pass
        return result

    def status(self):
        return {'ok': True, 'settings': self.settings.copy(), 'background': dict(self.background_results),
                'commands': list(COMMANDS), 'tools': self.rt.tool_names,
                'heartbeatText': (self.rt.paths.workspace / 'HEARTBEAT.md').read_text(encoding='utf-8')
                if (self.rt.paths.workspace / 'HEARTBEAT.md').is_file() else ''}

    async def background(self, name):
        async with self.background_lock:
            self.background_task = asyncio.current_task()
            try:
                return await self._background(name)
            finally:
                self.background_task = None

    async def _background(self, name):
        """Shared by manual controls and the actual cron callbacks."""
        import time
        from nanobot.agent.memory import MemoryStore
        loop = self.rt._agent_loop
        if name == 'dream':
            memory = loop.context.memory
            batch = memory.build_dream_prompt()
            if batch is None:
                result = {'ok': True, 'skipped': True, 'result': 'Nenhuma memoria nova para consolidar.'}
            else:
                prompt, cursor = batch
                response = await loop.process_direct(prompt, session_key=memory.dream_session_key(),
                                                     ephemeral=True, tools=memory.build_dream_tools())
                if not MemoryStore.dream_run_completed(response):
                    raise RuntimeError('Consolidacao incompleta; cursor preservado.')
                memory.set_last_dream_cursor(cursor)
                memory.compact_history()
                result = {'ok': True, 'cursor': cursor, 'result': response.content or ''}
        elif name == 'heartbeat':
            file = self.rt.paths.workspace / 'HEARTBEAT.md'
            content = file.read_text(encoding='utf-8') if file.exists() else ''
            active = []
            in_active = False
            for line in content.splitlines():
                value = line.strip()
                if value.startswith('## '):
                    in_active = value[3:].casefold() in {'active tasks', 'tarefas ativas'}
                elif in_active and value and not value.startswith(('<!--', '#', '- [x]', '- [X]')):
                    active.append(value)
            if not active:
                result = {'ok': True, 'skipped': True, 'result': 'Nenhuma tarefa ativa.'}
            else:
                response = await loop.process_direct('Execute as tarefas periodicas abaixo e relate o resultado:\n' + '\n'.join(active),
                                                     session_key='bmo_desktop:heartbeat', channel='bmo_desktop', chat_id='heartbeat')
                result = {'ok': True, 'result': response.content if response else ''}
        else:
            raise ValueError('Rotina desconhecida.')
        self.background_results[name] = {**result, 'at': int(time.time())}
        return result

    def skills(self):
        from nanobot.webui.skills_api import webui_skills_payload
        result = webui_skills_payload(self.rt.paths.workspace, disabled_skills=self.disabled_skills)
        for item in result['skills']:
            item.update(id=item['name'], title=item['name'], status='carregada' if item['enabled'] and item['available'] else 'desativada')
        return {'ok': True, **result}

    def install_zip(self, name, encoded):
        if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 80:
            raise ValueError('Nome da skill invalido.')
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 10 * 1024 * 1024:
            raise ValueError('ZIP excede 10 MiB.')
        root = self.rt.paths.workspace.resolve() / 'skills'
        root.mkdir(exist_ok=True)
        if root.is_symlink() or not root.resolve().is_relative_to(self.rt.paths.workspace.resolve()):
            raise ValueError('Pasta de skills fora da area permitida.')
        target = root / name
        if target.exists() or target.is_symlink():
            raise ValueError('Skill ja existe; remova antes de instalar outra versao.')
        with zipfile.ZipFile(io.BytesIO(raw)) as archive, tempfile.TemporaryDirectory(dir=root, prefix='.bmo-install-') as staging:
            entries = archive.infolist()
            if len(entries) > 1000 or sum(item.file_size for item in entries) > 40 * 1024 * 1024:
                raise ValueError('ZIP excede os limites de arquivos/tamanho.')
            for entry in entries:
                path = Path(entry.filename.replace('\\', '/'))
                if path.is_absolute() or '..' in path.parts or ':' in entry.filename or stat.S_ISLNK(entry.external_attr >> 16):
                    raise ValueError('Caminho inseguro no ZIP.')
            archive.extractall(staging)
            folder = Path(staging)
            if not (folder / 'SKILL.md').is_file():
                folders = [p for p in folder.iterdir() if p.is_dir()]
                if len(folders) != 1 or not (folders[0] / 'SKILL.md').is_file():
                    raise ValueError('ZIP deve conter SKILL.md na raiz ou em uma unica pasta.')
                folder = folders[0]
            folder.rename(target)
        self.disabled_skills.add(name)
        self.rt._agent_loop.context.skills.disabled_skills.add(name)
        self._save_disabled()
        return {'ok': True, 'result': 'Skill instalada e desativada. Revise antes de ativar.', **self.skills()}

    def _save_disabled(self):
        from nanobot.config.loader import load_config, save_config
        cfg = load_config(self.rt.paths.config)
        cfg.agents.defaults.disabled_skills = sorted(self.disabled_skills)
        save_config(cfg, self.rt.paths.config)
        # BMO regenerates its runtime config from this saved user config.
        path = self.rt.paths.app_data / 'config' / 'nanobot_config.json'
        value = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
        value.setdefault('agents', {}).setdefault('defaults', {})['disabledSkills'] = sorted(self.disabled_skills)
        atomic_json(path, value)

    def handle(self, payload):
        if payload.get('action') == 'session.stop':
            session = payload.get('sessionId') or 'local'
            if not isinstance(session, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', session):
                raise ValueError('Identificador de conversa invalido.')
            async def stop():
                from nanobot.bus.events import InboundMessage
                await self.rt._agent_loop.bus.publish_inbound(InboundMessage(
                    channel='bmo_desktop', sender_id='user', chat_id=session, content='/stop'))
                return {'ok': True, 'result': 'Interrupcao solicitada.'}
            self.rt.stop_session(session)
            return self.run(stop())
        with self.lock:
            action = payload.get('action', 'status')
            session = payload.get('sessionId') or 'local'
            if not isinstance(session, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', session):
                raise ValueError('Identificador de conversa invalido.')
            if action == 'status':
                return self.status()
            if action == 'inbox':
                return {'ok': True, 'data': self.rt.desktop_channels.inbox()}
            if action == 'message.send':
                return self.tool('message', {'content': str(payload.get('text', '')),
                                             'channel': str(payload.get('channel') or 'bmo_desktop'),
                                             'chat_id': str(payload.get('target') or 'local'),
                                             'media': payload.get('media') or [], 'buttons': payload.get('buttons') or []}, session)
            if action == 'channels.status':
                return {'ok': True, 'data': self.rt.desktop_channels.manager.get_status()}
            if action == 'channels.update':
                name = str(payload.get('id', ''))
                if name not in {row['id'] for row in self.rt.channels_list()} or name == 'websocket':
                    raise ValueError('Canal nao configuravel por este painel.')
                values = payload.get('secrets') or {}
                if not isinstance(values, dict) or type(payload.get('enabled')) is not bool:
                    raise ValueError('Configuracao do canal invalida.')
                mapping = {'Bot Token': 'token' if name in {'telegram', 'discord'} else 'botToken',
                           'Allow From (user IDs)': 'allowFrom', 'Group Policy (open/mention)': 'groupPolicy',
                           'Channel IDs (opcional)': 'allowFrom', 'Bridge URL': 'bridgeUrl', 'Bridge Token': 'bridgeToken',
                           'SMTP Server': 'smtpHost', 'SMTP Port': 'smtpPort', 'Email Address': 'smtpUsername',
                           'Password': 'smtpPassword', 'App ID': 'appId', 'App Password': 'appPassword',
                           'Tenant ID': 'tenantId', 'Homeserver URL': 'homeserver', 'Access Token': 'accessToken',
                           'Room ID': 'allowFrom', 'Phone Number': 'account', 'Signal URL': 'httpUrl',
                           'Signing Secret': 'signingSecret', 'Channel ID': 'allowFrom', 'App Key': 'clientId',
                           'App Secret': 'appSecret', 'Agent ID': 'agentId', 'Webhook URL': 'webhookUrl',
                           'Corp ID': 'corpId', 'Secret': 'secret'}
                current = self.rt._config.channels.model_dump(mode='json', by_alias=True)
                current.pop('websocket', None)
                section = dict(current.get(name, {}))
                section['enabled'] = payload['enabled']
                for label, value in values.items():
                    if not value:
                        continue
                    key = mapping.get(label)
                    if key is None:
                        raise ValueError('Campo desconhecido; use a configuracao avancada do canal.')
                    if key == 'allowFrom':
                        value = [item.strip() for item in str(value).split(',') if item.strip()]
                    if key == 'smtpPort':
                        value = int(value)
                    section[key] = value
                current[name] = section
                return self.handle({'action': 'channels.save', 'channels': current})
            if action == 'channels.save':
                channels = payload.get('channels')
                if not isinstance(channels, dict) or 'websocket' in channels:
                    raise ValueError('Informe canais validos; o transporte desktop e gerenciado pelo BMO.')
                from nanobot.config.schema import ChannelsConfig
                from backend.desktop_channels import DesktopChannels
                updated = ChannelsConfig.model_validate(channels)
                old = self.rt._config.channels
                async def restart():
                    await self.rt.desktop_channels.stop()
                    self.rt._config.channels = updated
                    try:
                        self.rt.desktop_channels = DesktopChannels(self.rt)
                        await self.rt.desktop_channels.start()
                    except Exception:
                        self.rt._config.channels = old
                        self.rt.desktop_channels = DesktopChannels(self.rt)
                        await self.rt.desktop_channels.start()
                        raise
                self.run(restart())
                # Persist credentials only in the user's config; never return them.
                for path in {self.rt.paths.config, self.rt.paths.app_data / 'config/nanobot_config.json'}:
                    value = json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}
                    value['channels'] = channels
                    atomic_json(path, value)
                return {'ok': True, 'data': self.rt.desktop_channels.manager.get_status()}
            if action == 'configure':
                return self.configure(payload.get('settings', {}))
            if action == 'heartbeat.save':
                text = str(payload.get('text', ''))
                if len(text) > 50000:
                    raise ValueError('Texto muito longo.')
                (self.rt.paths.workspace / 'HEARTBEAT.md').write_text(text, encoding='utf-8')
                return self.status()
            if action in {'dream.run', 'heartbeat.run'}:
                return self.run(self.background(action.split('.')[0]))
            if action == 'goal.status':
                async def goal():
                    row = await self.rt.sessions.state.read_metadata('bmo_desktop:' + session)
                    from nanobot.session.goal_state import goal_state_raw
                    return {'ok': True, 'goal': goal_state_raw(row['metadata']) if row else None}
                return self.run(goal())
            if action in {'goal.create', 'goal.update'}:
                params = {'objective': str(payload.get('objective', '')), 'ui_summary': str(payload.get('summary', ''))}
                if action == 'goal.update':
                    params.update(action=payload.get('operation'), recap=str(payload.get('recap', '')))
                return self.tool('create_goal' if action == 'goal.create' else 'update_goal', params, session, allow_goal=True)
            if action == 'subagents.list':
                return {'ok': True, 'data': [row for row in self.rt.subagent_items() if row['sessionKey'] == 'bmo_desktop:' + session]}
            if action == 'subagents.create':
                return self.tool('subagent', {'action': 'create', 'task': str(payload.get('task', '')),
                                             'label': str(payload.get('label', '')) or None, 'wait': False}, session)
            if action in {'subagents.check', 'subagents.send', 'subagents.cancel'}:
                params = {'action': action.split('.')[1], 'task_id': str(payload.get('id', ''))}
                if action == 'subagents.send':
                    params['message'] = str(payload.get('text', ''))
                return self.tool('subagent', params, session)
            if action == 'sessions.list':
                from nanobot.session.session_handles import SessionHandleResolver
                handles = self.run(SessionHandleResolver(self.rt.sessions).alist_all())
                data = ['@' + handle.name for handle in handles if handle.session_key != 'bmo_desktop:' + session]
                return {'ok': True, 'result': json.dumps(data), 'data': data}
            if action == 'sessions.search':
                return self.tool('search_sessions', {'query': str(payload.get('query', ''))}, session)
            if action == 'sessions.read':
                return self.tool('read_session', {'session_key': str(payload.get('target', ''))}, session)
            if action == 'sessions.send':
                return self.tool('send_session_message', {'to': str(payload.get('target', '')), 'content': str(payload.get('text', '')), 'expect_reply': False}, session)
            if action == 'runtime.inspect':
                return self.tool('my', {'action': 'check', 'key': str(payload.get('key') or '').removeprefix('scratchpad.') or None}, session)
            if action in {'files.schema', 'files.execute'}:
                name = payload.get('name')
                if name not in {'read_file', 'write_file', 'edit_file', 'apply_patch', 'find_files', 'grep', 'rg', 'list_dir'}:
                    raise ValueError('Ferramenta de arquivo invalida.')
                if action == 'files.schema':
                    return self.rt.tool_info(name)
                params = payload.get('params', {})
                if not isinstance(params, dict):
                    raise ValueError('Parametros devem ser um objeto JSON.')
                return self.tool(name, params, session)
            if action == 'execution.sessions':
                return self.tool('list_exec_sessions', {}, session)
            if action in {'execution.poll', 'execution.terminate'}:
                return self.tool('exec_session', {'session_id': str(payload.get('id', '')),
                                                  'terminate': action == 'execution.terminate', 'timeout_ms': 0}, session)
            if action == 'scratchpad.set':
                key = str(payload.get('key', ''))
                if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,60}', key):
                    raise ValueError('Nome da anotacao invalido.')
                return self.tool('my', {'action': 'set', 'key': key, 'value': payload.get('value')}, session)
            if action == 'command.run':
                command = COMMANDS.get(payload.get('command'))
                if command is None:
                    raise ValueError('Comando fora da lista permitida.')
                return self.tool('exec', {'command': command}, session)
            if action.startswith('apps.'):
                from nanobot.apps.cli import CliAppManager, CliAppsRuntimeConfig
                manager = CliAppManager(workspace=self.rt.paths.workspace, runtime=CliAppsRuntimeConfig(install_timeout=120, run_timeout=30))
                if action == 'apps.list':
                    return {'ok': True, 'data': manager.installed_payload()}
                if action == 'apps.catalog':
                    self.run(manager.refresh_catalog_cache(force_refresh=True))
                    return {'ok': True, 'data': manager.payload(cache_only=True)}
                if action == 'apps.run':
                    args = payload.get('args', [])
                    if not isinstance(args, list) or any(not isinstance(x, str) for x in args):
                        raise ValueError('Argumentos devem ser uma lista de textos.')
                    result = self.tool('run_cli_app', {'name': str(payload.get('name', '')), 'args': args, 'timeout': 30}, session)
                    text = result.get('result', '')
                    code = re.search(r"^CLI app '.+' exited (\d+)\.", text)
                    if (code and int(code.group(1)) != 0) or 'timed out after' in text.split('\n')[0]:
                        result.update(ok=False, error=text)
                    return result
                if action in {'apps.install', 'apps.update', 'apps.uninstall', 'apps.test'}:
                    if not self.settings['cliAppsEnabled']:
                        raise ValueError('Ative a permissao de aplicativos antes de alterar instalacoes.')
                    method = getattr(manager, action.split('.')[1])
                    result = method(str(payload.get('name', '')))
                    last = result.get('last_action', {})
                    return {'ok': last.get('ok', True), 'data': result, 'error': last.get('message') if last.get('ok') is False else None}
                raise ValueError('Acao de aplicativo desconhecida.')
            if action == 'images.generate':
                result = self.tool('generate_image', {'prompt': str(payload.get('prompt', '')), 'reference_images': payload.get('references', []),
                                                      'aspect_ratio': payload.get('ratio') or '1:1', 'count': 1}, session)
                if result.get('ok'):
                    from nanobot.config.paths import get_media_dir
                    previews = []
                    for item in result.get('data', {}).get('artifacts', []):
                        file = Path(item['path']).resolve()
                        if file.is_relative_to(get_media_dir().resolve()) and file.stat().st_size <= 15 * 1024 * 1024:
                            previews.append({'id': item['id'], 'path': str(file),
                                             'url': 'data:' + item['mime'] + ';base64,' + base64.b64encode(file.read_bytes()).decode()})
                    result['images'] = previews
                return result
            if action == 'weather':
                city = str(payload.get('city', '')).strip()
                if not city or len(city) > 100:
                    raise ValueError('Informe uma cidade valida.')
                url = 'https://wttr.in/' + urllib.parse.quote(city, safe='') + '?format=j1&lang=pt&m'
                with urllib.request.urlopen(url, timeout=15) as response:
                    raw = response.read(1024 * 1024 + 1)
                if len(raw) > 1024 * 1024:
                    raise ValueError('Resposta de clima excede o limite.')
                return {'ok': True, 'data': json.loads(raw), 'source': 'wttr.in'}
            if action == 'skills.list':
                return self.skills()
            if action == 'skills.detail':
                from nanobot.webui.skills_api import webui_skill_detail_payload
                return {'ok': True, 'data': webui_skill_detail_payload(self.rt.paths.workspace, str(payload.get('name', '')), disabled_skills=self.disabled_skills)}
            if action == 'skills.install':
                return self.install_zip(payload.get('name'), payload.get('zip', ''))
            if action == 'skills.create':
                name = str(payload.get('name', '')).strip()
                description = str(payload.get('description', '')).strip()
                if not description or len(description) > 10000:
                    raise ValueError('Informe instrucoes com ate 10000 caracteres.')
                output = io.BytesIO()
                with zipfile.ZipFile(output, 'w') as archive:
                    archive.writestr('SKILL.md', '---\nname: ' + name + '\ndescription: ' + json.dumps(description[:200], ensure_ascii=False) + '\n---\n\n' + description + '\n')
                return self.install_zip(name, base64.b64encode(output.getvalue()).decode())
            if action == 'clawhub.search':
                from backend.clawhub_adapter import run
                return {'ok': True, 'result': run('search', payload.get('query', ''), self.rt.paths.workspace)}
            if action == 'clawhub.install':
                from backend.clawhub_adapter import run
                name = payload.get('name', '')
                with tempfile.TemporaryDirectory(prefix='bmo-clawhub-') as staging:
                    run('install', name, Path(staging))
                    local_name = str(name).lstrip('@').replace('/', '-')
                    folder = Path(staging) / 'skills' / str(name)
                    if not folder.is_dir():
                        folder = Path(staging) / 'skills' / str(name).rsplit('/', 1)[-1]
                    if not folder.is_dir():
                        raise RuntimeError('Instalador nao produziu a skill solicitada.')
                    if folder.is_symlink() or not folder.resolve().is_relative_to(Path(staging).resolve()):
                        raise ValueError('Pasta da skill fora da area temporaria permitida.')
                    output = io.BytesIO()
                    with zipfile.ZipFile(output, 'w') as archive:
                        for file in folder.rglob('*'):
                            if file.is_symlink():
                                raise ValueError('Skill contem um link nao permitido.')
                            if file.is_file():
                                archive.write(file, file.relative_to(folder))
                    return self.install_zip(local_name, base64.b64encode(output.getvalue()).decode())
            if action in {'skills.enable', 'skills.delete'}:
                from nanobot.webui.skills_api import delete_webui_skill, set_webui_skill_enabled
                if action == 'skills.delete':
                    result = delete_webui_skill(self.rt.paths.workspace, str(payload.get('name', '')), disabled_skills=self.disabled_skills, config_path=self.rt.paths.config)
                else:
                    if type(payload.get('enabled')) is not bool:
                        raise ValueError('Informe se a skill deve ser ativada.')
                    result = set_webui_skill_enabled(self.rt.paths.workspace, str(payload.get('name', '')), enabled=payload['enabled'],
                                                    disabled_skills=self.disabled_skills, config_path=self.rt.paths.config)
                self.rt._agent_loop.context.skills.disabled_skills = self.disabled_skills.copy()
                self.rt._agent_loop.subagents.disabled_skills = self.disabled_skills.copy()
                self._save_disabled()
                return {'ok': True, **result}
            if action == 'skills.search':
                from nanobot.webui.skills_marketplace import search_marketplace_skills
                return {'ok': True, **self.run(search_marketplace_skills(str(payload.get('query', '')), self.rt.paths.workspace))}
            raise ValueError('Acao de recurso desconhecida.')
