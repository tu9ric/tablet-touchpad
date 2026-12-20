#!/usr/bin/env python3
"""Local ADB TCP to touchpad UDP bridge. Run next to receiver.py."""

from pairing import read_code
import argparse
import hmac
import socket
import socketserver
import subprocess
import json
import threading
from deck_backend import Endpoint


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.request.settimeout(5)
        send_lock = threading.Lock()

        def send(data):
            with send_lock:
                self.request.sendall(data)

        deck = Endpoint(send)
        try:
            hello = self.rfile.readline(1025).rstrip(b"\r\n")
            if not hmac.compare_digest(hello, b"HELLO|" + self.server.code):
                self.wfile.write(b"ERROR\n")
                self.wfile.flush()
                return
            self.wfile.write(b"OK\n")
            self.wfile.flush()
            try:
                monitors = json.loads(
                    subprocess.check_output(["hyprctl", "-j", "monitors"], timeout=1)
                )
                m = next((m for m in monitors if m.get("focused")), monitors[0])
                self.wfile.write(f"DISPLAY|{m['width']}|{m['height']}\n".encode())
                self.wfile.flush()
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
            self.request.settimeout(None)
            self.request.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            print("USB client authenticated", flush=True)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
                while True:
                    line = self.rfile.readline(1025)
                    if not line or len(line) > 1024:
                        break
                    parts = line.rstrip(b"\r\n").split(b"|")
                    if (
                        len(parts) == 4
                        and parts[0] == self.server.code
                        and parts[2] == b"Q"
                    ):
                        send(b"PONG|" + parts[3] + b"\n")
                        udp.sendto(
                            parts[0] + b"|" + parts[1] + b"|H|0",
                            ("127.0.0.1", self.server.udp_port),
                        )
                    elif (
                        len(parts) == 4
                        and parts[0] == self.server.code
                        and parts[2] == b"J"
                    ):
                        deck.submit(parts[3])
                    else:
                        udp.sendto(
                            line.rstrip(b"\r\n"), ("127.0.0.1", self.server.udp_port)
                        )
        except (OSError, ValueError):
            pass
        finally:
            deck.close()


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--code-file", required=True)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--tcp-port", type=int, default=47322)
    ap.add_argument("--udp-port", type=int, default=47321)
    args = ap.parse_args()
    with Server((args.bind, args.tcp_port), Handler) as server:
        server.code = read_code(args.code_file).encode("ascii")
        server.udp_port = args.udp_port
        print(f"USB bridge listening on {args.bind}:{args.tcp_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
