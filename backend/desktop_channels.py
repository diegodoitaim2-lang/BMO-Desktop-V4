"""Connect official channel delivery to a durable desktop inbox."""
import asyncio
import json
import time
import uuid

from nanobot.channels.base import BaseChannel
from nanobot.channels.manager import ChannelManager
from backend.bmo_features import atomic_json


class DesktopChannel(BaseChannel):
    name = 'bmo_desktop'
    display_name = 'BMO Desktop'
    send_progress = False
    send_tool_hints = False
    show_reasoning = False

    def __init__(self, bus, file):
        super().__init__({}, bus)
        self.file = file
        self.stopped = asyncio.Event()

    async def start(self):
        self._running = True
        await self.stopped.wait()

    async def stop(self):
        self._running = False
        self.stopped.set()

    async def send(self, msg):
        if msg.event is not None and any(word in type(msg.event).__name__ for word in ('Progress', 'Stream', 'Reasoning')):
            return
        if not msg.content and not msg.media and not msg.buttons:
            return
        rows = json.loads(self.file.read_text(encoding='utf-8')) if self.file.exists() else []
        rows.append({'id': uuid.uuid4().hex, 'text': msg.content, 'media': msg.media,
                     'buttons': msg.buttons, 'chatId': msg.chat_id, 'at': int(time.time())})
        atomic_json(self.file, rows[-200:])


class DesktopChannels:
    def __init__(self, runtime):
        self.rt = runtime
        self.file = runtime.paths.app_data / 'history' / 'inbox.json'
        # The desktop already owns a token-authenticated WebSocket transport.
        # Never activate the upstream browser gateway's default listener here.
        setattr(runtime._config.channels, 'websocket', {'enabled': False})
        self.manager = ChannelManager(runtime._config, runtime._agent_loop.bus,
                                      session_manager=runtime.sessions, cron_service=runtime._cron_service,
                                      config_path=runtime.paths.config)
        self.manager.channels['bmo_desktop'] = DesktopChannel(runtime._agent_loop.bus, self.file)
        self.task = None

    async def start(self):
        self.task = asyncio.create_task(self.manager.start_all(), name='BMO-channel-dispatch')
        message = self.rt.registry.get('message')
        if message is not None:
            async def deliver(msg):
                channel = self.manager.get_channel(msg.channel)
                if channel is None or not channel.is_running:
                    raise ValueError('Canal indisponivel; mensagem nao enviada.')
                await channel.send(msg)
            message.set_send_callback(deliver)
        await asyncio.sleep(0)

    async def stop(self):
        await self.manager.stop_all()
        if self.task:
            self.task.cancel()
            await asyncio.gather(self.task, return_exceptions=True)

    def inbox(self):
        return json.loads(self.file.read_text(encoding='utf-8')) if self.file.exists() else []
