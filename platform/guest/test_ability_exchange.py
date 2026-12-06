import json
import tempfile
import threading
import unittest
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from ability_exchange import Handler, origin, request


CAPTURE = 'captures/sample/rgb.jpg'
RESULT = {'status': 'completed', 'payload': {'artifact_candidates': [
    {'exchange_path': CAPTURE, 'media_type': 'image/jpeg'},
]}}


class Ability(BaseHTTPRequestHandler):
    def do_POST(self):
        result = json.dumps(RESULT).encode()
        self.rfile.read(int(self.headers['Content-Length']))
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(result)))
        self.end_headers()
        self.wfile.write(result)


class ExchangeTest(unittest.TestCase):
    def test_passes_through_completion_after_receiving_capture(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory).resolve()
            host = root / 'host'
            guest = root / 'guest'
            captured = host / 'legacy-instance' / CAPTURE
            captured.parent.mkdir(parents=True)
            guest.mkdir()
            captured.write_bytes(b'camera bytes')
            token = 'test-only-camera-exchange-token'

            def serve(handler, **settings):
                server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), handler))
                for name, value in settings.items():
                    setattr(server, name, value)
                threading.Thread(target=server.serve_forever, daemon=True).start()
                stack.callback(server.shutdown)
                return origin(f'http://127.0.0.1:{server.server_port}')

            ability = serve(Ability)
            host_endpoint = serve(Handler, mode='serve', root=host, token=token)
            proxy = serve(Handler, mode='proxy', root=guest, token=token,
                          ability=ability, exchange=host_endpoint)
            self.assertEqual(request(host_endpoint, 'GET', '/' + CAPTURE, 5, 10000)[0], 403)
            self.assertEqual(request(host_endpoint, 'GET', '/captures/%2e%2e/secret.jpg', 5, 10000,
                                     headers={'Authorization': 'Bearer ' + token})[0], 404)
            self.assertFalse((guest / CAPTURE).exists())
            status, _, result = request(proxy, 'POST', '/api/ability/test/api/task/status', 5, 10000,
                                        body=b'{"task_id":"test"}')
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(result), RESULT)
            self.assertEqual((guest / CAPTURE).read_bytes(), b'camera bytes')


if __name__ == '__main__':
    unittest.main()
