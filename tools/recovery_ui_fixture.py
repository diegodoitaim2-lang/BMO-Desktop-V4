"""Isolated UI test backend. Never uses the user's home or a real AI provider."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT)]
_home = tempfile.TemporaryDirectory(prefix='bmo-ui-fixture-')
os.environ['BMO_HOME'] = _home.name
os.environ['OPENROUTER_API_KEY'] = 'bmo-ui-test-not-a-real-key'
from nanobot.providers.base import LLMProvider, LLMResponse
import nanobot.providers.factory as factory


class FixtureProvider(LLMProvider):
    def get_default_model(self):
        return 'ui-fixture'

    async def chat(self, messages, **kwargs):
        return LLMResponse(content='Resposta real do fluxo de teste.')

    async def chat_stream(self, messages, on_content_delta=None, **kwargs):
        if 'UI_HOLD' in str(messages[-1]):
            await asyncio.sleep(30)
        for text in ['Resposta real ', 'do fluxo ', 'de teste.']:
            if on_content_delta:
                await on_content_delta(text)
            await asyncio.sleep(.1)
        return LLMResponse(content='Resposta real do fluxo de teste.')


factory.make_provider = lambda config: FixtureProvider(provider_name='ui-fixture')
import bmo_backend as backend
backend.wakeword_loop = lambda: None
backend.speak_text = lambda *args, **kwargs: {'ok': True, 'durationMs': 0}
backend.play_ui_sound = lambda *args, **kwargs: {'ok': True}
_handle_chat = backend.BmoHandler.handle_chat
def traced_chat(*args, **kwargs):
    try:
        return _handle_chat(*args, **kwargs)
    except Exception:
        traceback.print_exc()
        raise
backend.BmoHandler.handle_chat = traced_chat

if __name__ == '__main__':
    backend.main()
