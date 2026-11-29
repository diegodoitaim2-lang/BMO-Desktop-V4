"""Loopback-only WebSocket chat. Tokens never appear in URLs or logs."""
import asyncio
import json
import secrets
import threading
import urllib.parse

from websockets.asyncio.server import serve
from websockets.exceptions import ConnectionClosed


def allowed_origin(origin):
    if origin in {None, 'null', 'file://', 'app://'}:
        return True
    try:
        parsed = urllib.parse.urlsplit(origin)
        return (parsed.scheme in {'http', 'https'} and parsed.hostname in {'localhost', '127.0.0.1'}
                and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
                and parsed.path in {'', '/'})
    except ValueError:
        return False


class ChatWebSocket:
    def __init__(self, token, process, port=8788):
        self.token, self.process, self.port = token, process, port
        self.loop = None
        self.server = None
        self.thread = None
        self.ready = threading.Event()
        self.error = None
        self.active = 0

    async def handler(self, ws):
        cancel = threading.Event()
        authenticated = False
        try:
            if not allowed_origin(ws.request.headers.get('Origin')):
                await ws.close(code=1008, reason='Origem nao permitida')
                return
            raw = await asyncio.wait_for(ws.recv(), timeout=10)
            request = json.loads(raw)
            if not isinstance(request, dict):
                raise ValueError('Requisicao invalida.')
            token = request.get('token', '')
            if not isinstance(token, str) or not secrets.compare_digest(token.encode(), self.token.encode()):
                await ws.close(code=1008, reason='Nao autorizado')
                return
            if self.active >= 4:
                await ws.close(code=1013, reason='Muitas conversas simultaneas')
                return
            payload = request.get('payload')
            if not isinstance(payload, dict):
                raise ValueError('Mensagem invalida.')
            self.active += 1
            authenticated = True
            await ws.send(json.dumps({'type': 'accepted'}))
            queue = asyncio.Queue(maxsize=512)
            current_loop = asyncio.get_running_loop()
            def enqueue(packet):
                if cancel.is_set():
                    return
                try:
                    queue.put_nowait(packet)
                except asyncio.QueueFull:
                    cancel.set()
            def delta(text):
                if not cancel.is_set():
                    current_loop.call_soon_threadsafe(enqueue, {'type': 'delta', 'text': text})
            def work():
                try:
                    result = self.process(payload, delta, cancel)
                    current_loop.call_soon_threadsafe(enqueue, {'type': 'done', 'data': result})
                except Exception:
                    current_loop.call_soon_threadsafe(enqueue, {'type': 'error', 'error': 'A conversa falhou; consulte o diagnostico do BMO.'})
            worker = asyncio.create_task(asyncio.to_thread(work))
            disconnected = asyncio.create_task(ws.wait_closed())
            pending = None
            try:
                async with asyncio.timeout(310):
                    while True:
                        pending = asyncio.create_task(queue.get())
                        done, _ = await asyncio.wait({pending, disconnected}, return_when=asyncio.FIRST_COMPLETED)
                        if disconnected in done:
                            break
                        packet = pending.result()
                        await ws.send(json.dumps(packet, ensure_ascii=False, default=str))
                        if packet['type'] in {'done', 'error'}:
                            break
            finally:
                cancel.set()
                disconnected.cancel()
                if pending and not pending.done():
                    pending.cancel()
                await asyncio.gather(disconnected, *( [pending] if pending else []), return_exceptions=True)
                # Provider execution observes cancel; do not leave an unbounded async waiter.
                try:
                    await asyncio.wait_for(asyncio.shield(worker), timeout=2)
                except asyncio.TimeoutError:
                    worker.cancel()
        except ConnectionClosed:
            pass
        except (ValueError, TypeError, asyncio.TimeoutError):
            await ws.close(code=1008, reason='Requisicao invalida ou tempo esgotado')
        finally:
            cancel.set()
            if authenticated:
                self.active -= 1

    def start(self):
        def run():
            async def main():
                self.loop = asyncio.get_running_loop()
                try:
                    async with serve(self.handler, '127.0.0.1', self.port, max_size=20 * 1024 * 1024,
                                     compression=None, max_queue=16, logger=None) as server:
                        self.server = server
                        self.port = server.sockets[0].getsockname()[1]
                        self.ready.set()
                        await server.wait_closed()
                except Exception as error:
                    self.error = str(error)
                    self.ready.set()
            asyncio.run(main())
        self.thread = threading.Thread(target=run, name='BMO-WebSocket', daemon=True)
        self.thread.start()
        if not self.ready.wait(10) or self.error:
            raise RuntimeError(self.error or 'WebSocket nao iniciou.')

    def close(self):
        if self.loop and self.server:
            self.loop.call_soon_threadsafe(self.server.close)
        if self.thread:
            self.thread.join(timeout=5)
