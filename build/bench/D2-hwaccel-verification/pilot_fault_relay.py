"""A loopback-only fault fixture for the single Pilot WebSocket belonging to a test guest."""
import select
import socket
import socketserver
import threading


class PilotRelay(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port, destination):
        self.destination = ("127.0.0.1", destination)
        self.lock = threading.Lock()
        self.live = {}
        self.count = 0
        super().__init__(("127.0.0.1", port), PilotConnection)

    def current(self):
        with self.lock:
            if len(self.live) != 1:
                return None
            return next(iter(self.live))

    def disconnect(self, number):
        with self.lock:
            assert list(self.live) == [number], "private Pilot connection changed"
            for endpoint in self.live[number]:
                try:
                    endpoint.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass


class PilotConnection(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        header = b""
        while b"\r\n" not in header and len(header) < 8192:
            piece = self.request.recv(2048)
            if not piece:
                return
            header += piece
        if header.split(b"\r\n", 1)[0] != b"GET /ws/pilot HTTP/1.1":
            return
        with socket.create_connection(self.server.destination, timeout=5) as upstream:
            upstream.sendall(header)
            sockets = (self.request, upstream)
            with self.server.lock:
                self.server.count += 1
                number = self.server.count
                self.server.live[number] = sockets
            try:
                while True:
                    readable, _, _ = select.select(sockets, [], [], 1)
                    for endpoint in readable:
                        data = endpoint.recv(65536)
                        if not data:
                            return
                        (upstream if endpoint is self.request else self.request).sendall(data)
            except OSError:
                pass
            finally:
                with self.server.lock:
                    self.server.live.pop(number, None)
