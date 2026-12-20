#!/usr/bin/env python3
"""Low-latency BLE GATT input, paired with the tablet's high-priority LE link."""
from pairing import read_code
import argparse,pathlib,socket,hmac,json,subprocess
import dbus,dbus.service,dbus.mainloop.glib
from gi.repository import GLib
BASE='/org/tabletpad/ble';SERVICE='d5dfe6c0-6a4b-4a56-9cb1-4ad339793c78';RX='d5dfe6c0-6a4b-4a56-9cb1-4ad339793c79';TX='d5dfe6c0-6a4b-4a56-9cb1-4ad339793c7a'
PROPS='org.freedesktop.DBus.Properties';CHAR='org.bluez.GattCharacteristic1';SERV='org.bluez.GattService1'
parser=argparse.ArgumentParser();parser.add_argument('--code-file',default=str(pathlib.Path.home()/'.config/tablet-touchpad/code'));args=parser.parse_args();code=read_code(args.code_file).encode("ascii")
from deck_backend import Endpoint
sessions={}
notification_size=20
class Node(dbus.service.Object):
 def __init__(self,path,interface,props):super().__init__(bus,path);self.path=path;self.interface=interface;self.props=props
 @dbus.service.method(PROPS,in_signature='s',out_signature='a{sv}')
 def GetAll(self,interface):return self.props if interface==self.interface else {}
 @dbus.service.signal(PROPS,signature='sa{sv}as')
 def PropertiesChanged(self,interface,changed,invalidated):pass
class Notify(Node):
 @dbus.service.method(CHAR,in_signature='',out_signature='')
 def StartNotify(self):self.props['Notifying']=dbus.Boolean(True)
 @dbus.service.method(CHAR,in_signature='',out_signature='')
 def StopNotify(self):self.props['Notifying']=dbus.Boolean(False)
 def send(self,data):
  # Negotiated MTU is >= 247; still keep notifications below the default MTU.
  for offset in range(0,len(data),notification_size):self.PropertiesChanged(CHAR,{'Value':dbus.Array(data[offset:offset+notification_size],signature='y')},[])
class Input(Node):
 @dbus.service.method(CHAR,in_signature='aya{sv}',out_signature='')
 def WriteValue(self,value,options):
  global notification_size
  notification_size=max(20,min(244,int(options.get('mtu',23))-3))
  notify.send(b'ACK\n')
  device=str(options.get('device','unknown'))
  if device not in sessions:sessions[device]={'buffer':bytearray(),'auth':False,'udp':socket.socket(socket.AF_INET,socket.SOCK_DGRAM)}
  s=sessions[device]
  if 'deck' not in s:s['deck']=Endpoint(lambda data: GLib.idle_add(lambda: (notify.send(data),False)[1]))
  s['buffer'].extend(bytes(value))
  if len(s['buffer'])>4096:s['buffer'].clear();return
  while b'\n' in s['buffer']:
   line,_,rest=s['buffer'].partition(b'\n');s['buffer']=bytearray(rest)
   if not s['auth'] or line.startswith(b'HELLO|'):
    s['auth']=False
    if hmac.compare_digest(line,b'HELLO|'+code):
     s['auth']=True;notify.send(b'OK\n'+display);print('BLE input authenticated',flush=True)
    else:notify.send(b'ERROR\n')
   else:
    parts=line.split(b'|')
    if len(parts)<3 or not hmac.compare_digest(parts[0],code):continue
    if len(parts)==4 and parts[2]==b'Q':
     notify.send(b'PONG|'+parts[3]+b'\n');s['udp'].sendto(parts[0]+b'|'+parts[1]+b'|H|0',('127.0.0.1',47321))
    elif len(parts)==4 and parts[2]==b'J':s['deck'].submit(parts[3])
    else:s['udp'].sendto(line,('127.0.0.1',47321))
class Application(dbus.service.Object):
 @dbus.service.method('org.freedesktop.DBus.ObjectManager',out_signature='a{oa{sa{sv}}}')
 def GetManagedObjects(self):return {dbus.ObjectPath(n.path):{n.interface:n.props} for n in nodes}
class Advertisement(Node):
 @dbus.service.method('org.bluez.LEAdvertisement1',in_signature='',out_signature='')
 def Release(self):loop.quit()

dbus.mainloop.glib.DBusGMainLoop(set_as_default=True);bus=dbus.SystemBus()
try:
 monitors=json.loads(subprocess.check_output(['hyprctl','-j','monitors'],timeout=1));m=next((m for m in monitors if m.get('focused')),monitors[0]);display=f"DISPLAY|{m['width']}|{m['height']}\n".encode()
except Exception:display=b'DISPLAY|1920|1080\n'
service=Node(BASE+'/service',SERV,{'UUID':SERVICE,'Primary':dbus.Boolean(True),'Characteristics':dbus.Array([BASE+'/service/rx',BASE+'/service/tx'],signature='o')})
rx=Input(BASE+'/service/rx',CHAR,{'UUID':RX,'Service':dbus.ObjectPath(service.path),'Flags':dbus.Array(['write-without-response','write'],signature='s'),'Descriptors':dbus.Array([],signature='o')})
notify=Notify(BASE+'/service/tx',CHAR,{'UUID':TX,'Service':dbus.ObjectPath(service.path),'Flags':dbus.Array(['notify'],signature='s'),'Notifying':dbus.Boolean(False),'Descriptors':dbus.Array([],signature='o')})
nodes=[service,rx,notify];app=Application(bus,BASE)
advert=Advertisement(BASE+'/advert','org.bluez.LEAdvertisement1',{'Type':'peripheral','ServiceUUIDs':dbus.Array([SERVICE],signature='s'),'LocalName':'TabletPad'})
adapter=bus.get_object('org.bluez','/org/bluez/hci0')
def fail(e):print('BLE registration failed:',e,flush=True);loop.quit()
def registered():
 dbus.Interface(adapter,'org.bluez.LEAdvertisingManager1').RegisterAdvertisement(advert.path,{},reply_handler=lambda:print('BLE low-latency service ready',flush=True),error_handler=fail)
dbus.Interface(adapter,'org.bluez.GattManager1').RegisterApplication(BASE,{},reply_handler=registered,error_handler=fail)
loop=GLib.MainLoop()
bus.add_signal_receiver(lambda name,old,new:loop.quit() if not new else None,dbus_interface='org.freedesktop.DBus',signal_name='NameOwnerChanged',arg0='org.bluez')
loop.run()
