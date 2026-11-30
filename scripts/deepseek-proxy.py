"""Loopback HTTPS tunnel for WSL paths that drop large DeepSeek TCP segments."""

import argparse
import select
import socket
from socketserver import StreamRequestHandler, ThreadingTCPServer


DEEPSEEK = "api.deepseek.com"
SEGMENT_SIZE = 1100


def connect_deepseek():
    last_error = None
    for family, kind, protocol, _, address in socket.getaddrinfo(
            DEEPSEEK, 443, type=socket.SOCK_STREAM):
        upstream = socket.socket(family, kind, protocol)
        try:
            upstream.setsockopt(socket.IPPROTO_TCP, socket.TCP_MAXSEG, SEGMENT_SIZE)
            upstream.settimeout(8)
            upstream.connect(address)
            upstream.settimeout(120)
            return upstream
        except OSError as error:
            upstream.close()
            last_error = error
    raise OSError("cannot connect to DeepSeek") from last_error


class Tunnel(StreamRequestHandler):
    rbufsize = 0
    timeout = 120

    def handle(self):
        self.connection.settimeout(5)
        request = self.rfile.readline(1025).split()
        if request not in ([b"CONNECT", b"api.deepseek.com:443", b"HTTP/1.1"],
                           [b"CONNECT", b"api.deepseek.com:443", b"HTTP/1.0"]):
            self.wfile.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\n\r\n")
            return
        for _ in range(32):
            header = self.rfile.readline(1025)
            if not header or len(header) > 1024:
                return
            if header == b"\r\n":
                break
        else:
            return
        try:
            upstream = connect_deepseek()
        except OSError:
            self.wfile.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
            return
        with upstream:
            self.connection.settimeout(self.timeout)
            self.wfile.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            destinations = {self.connection: upstream, upstream: self.connection}
            while True:
                ready, _, _ = select.select(destinations, [], [], self.timeout)
                if not ready:
                    return
                for source in ready:
                    try:
                        data = source.recv(65536)
                        if not data:
                            return
                        destinations[source].sendall(data)
                    except OSError:
                        return


class LocalServer(ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18468)
    args = parser.parse_args()
    with LocalServer(("127.0.0.1", args.port), Tunnel) as server:
        print("DeepSeek TLS tunnel ready on 127.0.0.1:{}".format(args.port), flush=True)
        server.serve_forever()
