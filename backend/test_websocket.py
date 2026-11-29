import asyncio
import json
import threading
import time
import unittest

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed
from chat_websocket import ChatWebSocket


class WebSocketTest(unittest.TestCase):
    def test_stream_requires_auth_and_preserves_delta_order(self):
        calls = []
        def process(payload, delta, cancel):
            calls.append(payload)
            delta('Ola ')
            delta('BMO')
            return {'reply': 'Ola BMO', 'sessionId': 'test'}
        server = ChatWebSocket('test-token', process, port=0)
        server.start()
        async def check():
            async with connect(f'ws://127.0.0.1:{server.port}', origin='http://localhost.evil.test') as ws:
                with self.assertRaises(ConnectionClosed):
                    await ws.recv()
            async with connect(f'ws://127.0.0.1:{server.port}', origin='null') as ws:
                await ws.send(json.dumps({'token': 'wrong', 'payload': {}}))
                with self.assertRaises(ConnectionClosed):
                    await ws.recv()
            self.assertEqual(calls, [])
            async with connect(f'ws://127.0.0.1:{server.port}', origin='null') as ws:
                await ws.send(json.dumps({'token': 'test-token', 'payload': {'message': 'Oi'}}))
                packets = [json.loads(await ws.recv()) for _ in range(4)]
                self.assertEqual([p['type'] for p in packets], ['accepted', 'delta', 'delta', 'done'])
                self.assertEqual(''.join(p.get('text', '') for p in packets), 'Ola BMO')
                self.assertEqual(packets[-1]['data']['sessionId'], 'test')
            self.assertEqual(len(calls), 1)
        try:
            asyncio.run(check())
        finally:
            server.close()

    def test_disconnect_signals_cancellation(self):
        stopped = threading.Event()
        def process(payload, delta, cancel):
            cancel.wait(3)
            if cancel.is_set():
                stopped.set()
            return {'reply': ''}
        server = ChatWebSocket('test-token', process, port=0)
        server.start()
        async def check():
            async with connect(f'ws://127.0.0.1:{server.port}') as ws:
                await ws.send(json.dumps({'token': 'test-token', 'payload': {'message': 'Oi'}}))
                self.assertEqual(json.loads(await ws.recv())['type'], 'accepted')
                await asyncio.sleep(.03)
        try:
            asyncio.run(check())
            self.assertTrue(stopped.wait(2))
        finally:
            server.close()


if __name__ == '__main__':
    unittest.main()
