"""Relay camera files for an unmodified Pilot using a Linux AbilityFramework."""

import argparse
import hmac
import http.client
import json
import os
import re
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit


MAX_JSON = 4 << 20
MAX_IMAGE = 32 << 20
IMAGE_TYPES = {'.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.png': 'image/png'}


def capture_path(value):
    parts = value.split('/')
    if (len(parts) < 2 or parts[0] != 'captures'
            or any(part in ('.', '..') or not re.fullmatch(r'[\w.-]+', part, re.ASCII) for part in parts)
            or Path(parts[-1]).suffix.lower() not in IMAGE_TYPES):
        raise ValueError('expected a relative camera capture path')
    return Path(*parts)


def locate_capture(root, relative):
    # Older workers prepend their instance UUID on disk but omit it in the handle.
    def find(path):
        resolved = path.resolve()
        if not resolved.is_relative_to(root):
            raise ValueError('camera capture escaped the exchange directory')
        return resolved if resolved.is_file() else None

    direct = find(root / relative)
    if direct is not None:
        return direct
    matches = {found for parent in root.iterdir() if parent.is_dir() and not parent.is_symlink()
               if (found := find(parent / relative)) is not None}
    if len(matches) != 1:
        raise FileNotFoundError(relative)
    return matches.pop()


def origin(url):
    parsed = urlsplit(url)
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username is not None
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise ValueError('expected an HTTP(S) origin')
    return parsed


def request(endpoint, method, path, timeout, maximum, body=None, headers=None):
    connection_type = http.client.HTTPSConnection if endpoint.scheme == 'https' else http.client.HTTPConnection
    connection = connection_type(endpoint.hostname, endpoint.port, timeout=timeout)
    try:
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        value = response.read(maximum + 1)
        if len(value) > maximum:
            raise ValueError('upstream reply exceeded the size limit')
        return response.status, response.getheader('Content-Type', 'application/octet-stream'), value
    finally:
        connection.close()


def receive_capture(root, exchange, token, value):
    relative = capture_path(value)
    target = root / relative
    if not target.resolve().is_relative_to(root):
        raise ValueError('local camera capture escaped the exchange directory')
    if target.is_file():
        return
    status, _, data = request(exchange, 'GET', '/' + quote(value), 5, MAX_IMAGE,
                              headers={'Authorization': 'Bearer ' + token})
    if status != 200:
        raise ValueError(f'camera exchange returned HTTP {status}')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(data)
            output.close()
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def log_request(self, code='-', size='-'):
        # Active Ability tasks are polled frequently. Keep routine requests out of serial logs.
        if isinstance(code, int) and code >= 400:
            super().log_request(code, size)

    def reply(self, status, media_type, data):
        self.send_response(status)
        self.send_header('Content-Type', media_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.server.mode == 'proxy':
            self.forward()
            return
        token = self.headers.get('Authorization', '')
        if not hmac.compare_digest(token.encode(), ('Bearer ' + self.server.token).encode()):
            self.send_error(403)
            return
        try:
            relative = capture_path(unquote(self.path.removeprefix('/')))
            source = locate_capture(self.server.root, relative)
            with source.open('rb') as file:
                data = file.read(MAX_IMAGE + 1)
            if len(data) > MAX_IMAGE:
                self.send_error(413)
                return
        except (OSError, ValueError):
            self.send_error(404)
            return
        self.reply(200, IMAGE_TYPES[relative.suffix.lower()], data)

    def do_POST(self):
        if self.server.mode == 'proxy':
            self.forward()
        else:
            self.send_error(405)

    def forward(self):
        try:
            if not self.path.startswith('/api/') or self.headers.get('Transfer-Encoding'):
                raise ValueError('expected an AbilityFramework API request')
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 <= length <= MAX_JSON:
                raise ValueError('invalid AbilityFramework request size')
            body = self.rfile.read(length) if self.command == 'POST' else None
            headers = {'Content-Type': 'application/json'} if body is not None else None
            status, media_type, result = request(self.server.ability, self.command, self.path, 25, MAX_JSON,
                                                  body, headers)
        except (OSError, ValueError, http.client.HTTPException) as exc:
            self.log_error('AbilityFramework request failed: %s', exc)
            self.send_error(502)
            return
        if status == 200 and self.path.endswith('/api/task/status'):
            self.fetch_captures(result)
        self.reply(status, media_type, result)

    def fetch_captures(self, result):
        try:
            status = json.loads(result)
        except (ValueError, UnicodeError):
            return
        if not isinstance(status, dict) or status.get('status') != 'completed':
            return
        payload = status.get('payload')
        candidates = payload.get('artifact_candidates') if isinstance(payload, dict) else None
        if not isinstance(candidates, list):
            return
        for candidate in candidates:
            path = candidate.get('exchange_path') if isinstance(candidate, dict) else None
            if not isinstance(path, str):
                continue
            try:
                receive_capture(self.server.root, self.server.exchange, self.server.token, path)
            except (OSError, ValueError, http.client.HTTPException) as exc:
                self.log_error('could not import camera capture: %s', exc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest='mode', required=True)
    for name, port in (('serve', 18198), ('proxy', 18199)):
        command = subparsers.add_parser(name)
        command.add_argument('--port', type=int, default=port)
        command.add_argument('--root', type=Path, required=True)
        command.add_argument('--token-file', type=Path, required=True)
        if name == 'proxy':
            command.add_argument('--ability-url', type=origin, required=True)
            command.add_argument('--exchange-url', type=origin, required=True)
    args = parser.parse_args()
    token = args.token_file.read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'[A-Za-z0-9_-]{24,}', token):
        parser.error('token file must contain a URL-safe secret of at least 24 characters')
    root = args.root.resolve()
    if args.mode == 'proxy':
        root.mkdir(parents=True, exist_ok=True)
    if not root.is_dir():
        parser.error('capture root does not exist')
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        server.mode, server.root, server.token = args.mode, root, token
        if args.mode == 'proxy':
            server.ability, server.exchange = args.ability_url, args.exchange_url
        server.serve_forever()


if __name__ == '__main__':
    main()
