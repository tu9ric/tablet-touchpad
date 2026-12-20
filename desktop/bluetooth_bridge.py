#!/usr/bin/env python3
"""Direct authenticated RFCOMM transport using the BlueZ Profile API."""
from pairing import read_code
import dbus, dbus.service, dbus.mainloop.glib
from gi.repository import GLib
import socket,threading,hmac,json,subprocess,argparse,pathlib
UUID='d5dfe6c0-6a4b-4a56-9cb1-4ad339793c77'
PATH='/org/tabletpad/Profile'
from deck_backend import Endpoint
connections={}
def relay(device, fd):
    with socket.socket(fileno=fd) as bt, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
        connections[device]=bt
        authenticated=False;last_seq=0
        send_lock=threading.Lock()
        def send(data):
            with send_lock:bt.sendall(data)
        deck=Endpoint(send)
        try:
            bt.setsockopt(socket.SOL_SOCKET,socket.SO_PRIORITY,6)
            try:bt.setsockopt(274,9,bytes([1]))
            except OSError:pass
            bt.settimeout(8)
            reader=bt.makefile('rb')
            hello=reader.readline(1025).rstrip(b'\r\n')
            if not hmac.compare_digest(hello,b'HELLO|'+code):bt.sendall(b'ERROR\n');return
            bt.sendall(b'OK\n');authenticated=True
            print('Bluetooth direct input authenticated',flush=True)
            try:
                monitors=json.loads(subprocess.check_output(['hyprctl','-j','monitors'],timeout=1))
                m=next((m for m in monitors if m.get('focused')),monitors[0]);bt.sendall(f"DISPLAY|{m['width']}|{m['height']}\n".encode())
            except (OSError,ValueError,subprocess.SubprocessError):pass
            while True:
                line=reader.readline(1025)
                if not line or len(line)>1024:break
                parts=line.rstrip(b'\r\n').split(b'|')
                if len(parts)<3 or not hmac.compare_digest(parts[0],code):continue
                try:last_seq=int(parts[1])
                except ValueError:continue
                if len(parts)==4 and parts[2]==b'Q':
                    send(b'PONG|'+parts[3]+b'\n');udp.sendto(parts[0]+b'|'+parts[1]+b'|H|0',('127.0.0.1',47321))
                elif len(parts)==4 and parts[2]==b'J':deck.submit(parts[3])
                else:udp.sendto(line.rstrip(b'\r\n'),('127.0.0.1',47321))
        except OSError:pass
        finally:
            deck.close()
            if authenticated:udp.sendto(code+b'|'+str(last_seq+1).encode()+b'|R|0',('127.0.0.1',47321))
            connections.pop(device,None)
class Profile(dbus.service.Object):
    @dbus.service.method('org.bluez.Profile1',in_signature='',out_signature='')
    def Release(self): pass
    @dbus.service.method('org.bluez.Profile1',in_signature='oha{sv}',out_signature='')
    def NewConnection(self,device,fd,properties):
        threading.Thread(target=relay,args=(str(device),fd.take()),daemon=True).start()
    @dbus.service.method('org.bluez.Profile1',in_signature='o',out_signature='')
    def RequestDisconnection(self,device):
        s=connections.get(str(device))
        if s:
            try: s.shutdown(socket.SHUT_RDWR)
            except OSError: pass

parser=argparse.ArgumentParser();parser.add_argument('--code-file',default=str(pathlib.Path.home()/'.config/tablet-touchpad/code'));args=parser.parse_args()
code=read_code(args.code_file).encode("ascii")
dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
bus=dbus.SystemBus()
profile=Profile(bus,PATH)
manager=dbus.Interface(bus.get_object('org.bluez','/org/bluez'),'org.bluez.ProfileManager1')
manager.RegisterProfile(PATH,UUID,{'Name':'Tablet Touchpad','Role':'server','Channel':dbus.UInt16(23),
    'RequireAuthentication':dbus.Boolean(True),'RequireAuthorization':dbus.Boolean(False)})
print('Bluetooth touchpad profile registered',flush=True)
GLib.MainLoop().run()
