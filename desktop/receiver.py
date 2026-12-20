#!/usr/bin/env python3
"""Tablet Touchpad receiver. Python 3 standard library only."""

from pairing import read_code, validate_code
import argparse
import ctypes
import sys

if sys.platform != "win32":
    import fcntl
import os
import secrets
import socket
import struct
import time
import base64
import math
import subprocess


class LinuxMouse:
    def __init__(self):
        self.wheel_x = 0
        self.wheel_y = 0
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        for ev in (1, 2):
            fcntl.ioctl(self.fd, 0x40045564, ev)  # UI_SET_EVBIT
        for key in list(range(1, 256)) + [272, 273, 274]:
            fcntl.ioctl(self.fd, 0x40045565, key)  # UI_SET_KEYBIT
        for rel in (0, 1, 8, 6, 11, 12):
            fcntl.ioctl(self.fd, 0x40045566, rel)
        name = b"Tablet Touchpad"
        data = struct.pack("80sHHHHI", name, 0x03, 0x1234, 0x5678, 1, 0) + bytes(
            64 * 4 * 4
        )
        os.write(self.fd, data)
        fcntl.ioctl(self.fd, 0x5501)
        time.sleep(0.25)

    def emit(self, typ, code, value):
        os.write(self.fd, struct.pack("llHHi", 0, 0, typ, code, value))

    def sync(self):
        self.emit(0, 0, 0)

    def move(self, dx, dy):
        if dx:
            self.emit(2, 0, dx)
        if dy:
            self.emit(2, 1, dy)
        self.sync()

    def scroll(self, x, y):
        if y:
            self.emit(2, 8, y)
        if x:
            self.emit(2, 6, x)
        self.sync()

    def precise_scroll(self, x, y):
        x = int(x)
        y = int(y)
        if x:
            self.emit(2, 12, x)
        if y:
            self.emit(2, 11, y)
        self.wheel_x += x
        self.wheel_y += y
        sx = int(self.wheel_x / 120)
        sy = int(self.wheel_y / 120)
        if sx:
            self.emit(2, 6, sx)
            self.wheel_x -= sx * 120
        if sy:
            self.emit(2, 8, sy)
            self.wheel_y -= sy * 120
        self.sync()

    def shortcut(self, keys):
        for k in keys:
            self.key(k, True)
        for k in reversed(keys):
            self.key(k, False)

    def button(self, n, down):
        self.emit(1, (272, 273, 274)[n], int(down))
        self.sync()

    def key(self, code, down):
        self.emit(1, code, int(down))
        self.sync()

    def text(self, text):
        subprocess.run(["wtype", "-"], input=text, text=True, check=True, timeout=10)

    def special(self, name):
        keys = {
            "BACKSPACE": 14,
            "ENTER": 28,
            "TAB": 15,
            "ESC": 1,
            "LEFT": 105,
            "RIGHT": 106,
            "UP": 103,
            "DOWN": 108,
            "DELETE": 111,
        }
        if name in keys:
            self.key(keys[name], True)
            self.key(keys[name], False)

    def close(self):
        fcntl.ioctl(self.fd, 0x5502)
        os.close(self.fd)


class WindowsMouse:
    def __init__(self):
        self.u = ctypes.windll.user32

    def move(self, dx, dy):
        self.u.mouse_event(0x0001, dx, dy, 0, 0)

    def scroll(self, x, y):
        if y:
            self.u.mouse_event(0x0800, 0, 0, y * 120, 0)
        if x:
            self.u.mouse_event(0x1000, 0, 0, x * 120, 0)

    def button(self, n, down):
        flags = ((0x0002, 0x0004), (0x0008, 0x0010), (0x0020, 0x0040))
        self.u.mouse_event(flags[n][0 if down else 1], 0, 0, 0, 0)

    def key(self, code, down):
        mapping = {
            29: 0x11,
            42: 0x10,
            56: 0x12,
            15: 0x09,
            28: 0x0D,
            106: 0x27,
            105: 0x25,
        }
        self.u.keybd_event(mapping[code], 0, 0 if down else 2, 0)

    def precise_scroll(self, x, y):
        if y:
            self.u.mouse_event(0x0800, 0, 0, int(y), 0)
        if x:
            self.u.mouse_event(0x1000, 0, 0, int(x), 0)

    def shortcut(self, keys):
        mapping = {125: 0x5B, 87: 0x7A, 56: 0x12, 15: 9, 32: 0x44, 164: 0xB3}
        vks = [0x7A] if tuple(keys) == (125, 87) else [mapping[k] for k in keys]
        for vk in vks:
            self.u.keybd_event(vk, 0, 0, 0)
        for vk in reversed(vks):
            self.u.keybd_event(vk, 0, 2, 0)

    def swipe(self, fingers, dx, dy):
        if abs(dx) < 1200 and abs(dy) < 1200:
            return
        if abs(dx) > abs(dy):
            keys = (
                [0x11, 0x5B, 0x27 if dx < 0 else 0x25]
                if fingers >= 4
                else [0x12] + ([0x10] if dx > 0 else []) + [0x09]
            )
        else:
            keys = [0x5B, 0x09 if dy < 0 else 0x44]
        for vk in keys:
            self.u.keybd_event(vk, 0, 0, 0)
        for vk in reversed(keys):
            self.u.keybd_event(vk, 0, 2, 0)

    def text(self, text):
        # Send Unicode through Windows SendInput; independent of keyboard layout.
        ULONG_PTR = ctypes.c_size_t

        class KI(ctypes.Structure):
            _fields_ = [
                ("vk", ctypes.c_ushort),
                ("scan", ctypes.c_ushort),
                ("flags", ctypes.c_ulong),
                ("time", ctypes.c_ulong),
                ("extra", ULONG_PTR),
            ]

        class U(ctypes.Union):
            _fields_ = [
                ("ki", KI),
                (
                    "padding",
                    ctypes.c_byte * (32 if ctypes.sizeof(ULONG_PTR) == 8 else 24),
                ),
            ]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", ctypes.c_ulong), ("u", U)]

        data = text.encode("utf-16-le")
        for off in range(0, len(data), 2):
            scan = int.from_bytes(data[off : off + 2], "little")
            for flags in (4, 6):
                event = INPUT()
                event.type = 1
                event.u.ki = KI(0, scan, flags, 0, 0)
                if self.u.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) != 1:
                    raise OSError("SendInput failed")

    def special(self, name):
        keys = {
            "BACKSPACE": 8,
            "ENTER": 13,
            "TAB": 9,
            "ESC": 27,
            "LEFT": 37,
            "RIGHT": 39,
            "UP": 38,
            "DOWN": 40,
            "DELETE": 46,
        }
        if name in keys:
            self.u.keybd_event(keys[name], 0, 0, 0)
            self.u.keybd_event(keys[name], 0, 2, 0)

    def close(self):
        pass


class WindowsMulti:
    def __init__(self, mouse):
        self.mouse = mouse
        self.start = None
        self.last = None
        self.fingers = 0
        self.fired = False

    def update(self, action, index, points):
        if action in (0, 3):
            self.start = None
            self.last = None
            self.fingers = 0
            self.fired = False
        if len(points) >= 3 and action not in (1, 3):
            center = (
                sum(p[0] for p in points.values()) / len(points),
                sum(p[1] for p in points.values()) / len(points),
            )
            if self.start is None or len(points) > self.fingers:
                self.start = center
            self.last = center
            self.fingers = max(self.fingers, len(points))
        if action in (1, 6) and self.start and self.last and not self.fired:
            self.mouse.swipe(
                self.fingers, self.last[0] - self.start[0], self.last[1] - self.start[1]
            )
            self.fired = True
        if action == 1:
            self.start = None


class Gestures:
    def __init__(self, mouse):
        self.mouse = mouse
        self.points = {}
        self.start = {}
        self.start_time = 0
        self.max_fingers = 0
        self.moved = False
        self.drag = False
        self.last_tap = 0
        self.scroll_x = 0.0
        self.scroll_y = 0.0
        self.inverted = False
        self.move_x = 0.0
        self.move_y = 0.0
        self.scroll_time = 0.0
        self.scroll_velocity = (0.0, 0.0)
        self.inertia_until = 0.0
        self.inertia_time = 0.0

    def emit_scroll(self, x, y):
        self.scroll_x += x
        self.scroll_y += y
        sx, sy = int(self.scroll_x), int(self.scroll_y)
        if sx or sy:
            self.mouse.precise_scroll(sx, sy)
            self.scroll_x -= sx
            self.scroll_y -= sy

    def tick(self, now):
        if not self.inertia_until:
            return
        dt = max(0, min(0.04, now - self.inertia_time))
        self.inertia_time = now
        if now >= self.inertia_until:
            self.inertia_until = 0
            return
        vx, vy = self.scroll_velocity
        decay = math.exp(-dt / 0.15)
        self.emit_scroll(vx * 0.15 * (1 - decay), vy * 0.15 * (1 - decay))
        self.scroll_velocity = (vx * decay, vy * decay)
        if max(abs(vx), abs(vy)) < 8:
            self.inertia_until = 0

    def update(self, action, index, points):
        now = time.monotonic()
        if action in (0, 3, 5):
            self.inertia_until = 0
            self.scroll_velocity = (0.0, 0.0)
            self.scroll_time = now
        if action == 3:  # cancel
            if self.drag:
                self.mouse.button(0, False)
            self.drag = False
            self.points = {}
            self.max_fingers = 0
            self.last_tap = 0
            return
        if action in (0, 5):
            if action == 0:
                self.start_time = now
                self.start = {}
                self.max_fingers = 0
                self.moved = False
                self.scroll_x = self.scroll_y = 0.0
                if now - self.last_tap < 0.35:
                    self.drag = True
                    self.mouse.button(0, True)
                    self.last_tap = 0
            elif self.drag:
                self.mouse.button(0, False)
                self.drag = False
            self.max_fingers = max(self.max_fingers, len(points))
            self.start.update(points)
            self.points = points.copy()
            return
        if action == 2:
            if not self.points:
                self.points = points.copy()
                return
            if len(points) == 1 and len(self.points) == 1 and self.max_fingers == 1:
                pid = next(iter(points))
                old = self.points.get(pid)
                if old:
                    dx = points[pid][0] - old[0]
                    dy = points[pid][1] - old[1]
                    self.move_x += dx * 1.5
                    self.move_y += dy * 1.5
                    mx = int(self.move_x)
                    my = int(self.move_y)
                    self.move_x -= mx
                    self.move_y -= my
                    if mx or my:
                        self.mouse.move(mx, my)
            elif len(points) == 2 and len(self.points) == 2:
                ids = points.keys() & self.points.keys()
                if len(ids) == 2:
                    dx = sum(points[i][0] - self.points[i][0] for i in ids) / 2
                    dy = sum(points[i][1] - self.points[i][1] for i in ids) / 2
                    if math.hypot(dx, dy) > 2:
                        self.moved = True
                    direction = -1 if self.inverted else 1
                    dt = max(0.008, min(0.08, now - self.scroll_time))
                    speed = math.hypot(dx, dy) / dt
                    gain = 1 + 1.6 * max(0, min(1, (speed - 80) / 1100))
                    sx, sy = (
                        direction * dx / 35 * 120 * gain,
                        -direction * dy / 35 * 120 * gain,
                    )
                    self.emit_scroll(sx, sy)
                    alpha = 1 - math.exp(-dt / 0.035)
                    vx, vy = self.scroll_velocity
                    self.scroll_velocity = (
                        max(-12000, min(12000, vx + (sx / dt - vx) * alpha)),
                        max(-12000, min(12000, vy + (sy / dt - vy) * alpha)),
                    )
                    self.scroll_time = now
            for pid, p in points.items():
                if pid in self.start and (
                    abs(p[0] - self.start[pid][0]) > 16
                    or abs(p[1] - self.start[pid][1]) > 16
                ):
                    self.moved = True
            self.points = points.copy()
            return
        if action in (1, 6):
            if (
                len(self.points) == 2
                and self.max_fingers == 2
                and self.moved
                and now - self.scroll_time < 0.075
            ):
                self.inertia_time = now
                self.inertia_until = now + 0.55
            if action == 1:
                if self.drag:
                    self.mouse.button(0, False)
                    self.drag = False
                elif not self.moved and now - self.start_time < 0.3:
                    n = {1: 0, 2: 1, 3: 2}.get(self.max_fingers)
                    if n is not None:
                        self.mouse.button(n, True)
                        self.mouse.button(n, False)
                        self.last_tap = now if n == 0 else 0
                self.points = {}
            else:
                ids = list(points)
                if index < len(ids):
                    points.pop(ids[index], None)
                self.points = points.copy()


def addresses():
    result = set()
    try:
        host = socket.gethostname()
        result.update(a[4][0] for a in socket.getaddrinfo(host, None, socket.AF_INET))
    except OSError:
        pass
    return (
        ", ".join(sorted(a for a in result if not a.startswith("127.")))
        or "узнайте IP сетевого адаптера"
    )


def main():
    ap = argparse.ArgumentParser(description="Tablet Touchpad receiver")
    ap.add_argument("--port", type=int, default=47321)
    ap.add_argument(
        "--code", default=None, help="fixed shared code; default is random per launch"
    )
    ap.add_argument(
        "--code-file", default=None, help="read shared code from a private file"
    )
    args = ap.parse_args()
    if args.code_file:
        code = read_code(args.code_file)
    elif args.code is not None:
        code = validate_code(args.code)
    else:
        code = secrets.token_hex(4)
        print(f"Код: {code}", flush=True)
    try:
        mouse = WindowsMouse() if sys.platform == "win32" else LinuxMouse()
    except Exception as e:
        sys.exit(
            f"Не удалось создать виртуальную мышь: {e}\nLinux: разрешите доступ к /dev/uinput (см. README)."
        )
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("0.0.0.0", args.port))
    sock.settimeout(0.5)
    print(f"IP ноутбука: {addresses()}\nПорт: {args.port}", flush=True)
    native = None
    if sys.platform != "win32":
        from native_pad import NativePad

        native = NativePad()
    from input_engine import InputEngine

    pen = None
    if native:
        from pen_tablet import PenTablet

        pen = PenTablet()
    touchscreen = None
    if native:
        from screen_touch import ScreenTouch

        touchscreen = ScreenTouch()
    engine = InputEngine(mouse, native, pen, Gestures(mouse), touchscreen)
    last_seq = {}
    try:
        while True:
            try:
                raw, peer = sock.recvfrom(1024)
            except socket.timeout:
                continue
            try:
                parts = raw.decode("ascii").split("|")
                if parts[0] != code or len(parts) < 3:
                    continue
                seq = int(parts[1])
                if seq <= last_seq.get(peer, -1):
                    continue
                if parts[2] in ("T", "K", "O", "G", "P", "R", "L", "A", "B", "H", "V"):
                    if len(parts) != 4:
                        continue
                    value = (
                        base64.b64decode(parts[3], validate=True).decode("utf-8")
                        if parts[2] == "T"
                        else parts[3]
                    )
                    engine.command(parts[2], value)
                    last_seq[peer] = seq
                    continue
                if len(parts) < 5:
                    continue
                seq, action, index, count = map(int, parts[1:5])
                if count < 1 or count > 10 or len(parts) != 5 + count:
                    continue
                points = {}
                for part in parts[5:]:
                    pid, x, y = map(int, part.split(","))
                    points[pid] = (x, y)
                if peer not in last_seq:
                    print(f"Authenticated tablet: {peer[0]}", flush=True)
                last_seq[peer] = seq
                engine.touch(action, index, points)
            except (ValueError, UnicodeError, subprocess.SubprocessError, OSError) as e:
                print(f"Input error: {e}", flush=True)
                continue
    except KeyboardInterrupt:
        pass
    finally:
        engine.close()
        if pen:
            pen.close()
        if touchscreen:
            touchscreen.close()
        if native:
            native.close()
        mouse.close()
        sock.close()


if __name__ == "__main__":
    main()
