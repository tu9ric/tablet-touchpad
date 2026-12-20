"""Absolute multi-touch screen for the USB display's finger mode."""
import os,fcntl,struct
class ScreenTouch:
 def __init__(self):
  self.fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK);self.active={};self.tracking=0
  for ev in (1,3):fcntl.ioctl(self.fd,0x40045564,ev)
  fcntl.ioctl(self.fd,0x40045565,330);fcntl.ioctl(self.fd,0x4004556e,1)
  for code,maximum,res in ((0,12000,100),(1,7500,100),(47,9,0),(53,12000,100),(54,7500,100),(57,65535,0)):
   fcntl.ioctl(self.fd,0x40045567,code);fcntl.ioctl(self.fd,0x401c5504,struct.pack('H2xiiiiii',code,0,0,maximum,0,0,res))
  fcntl.ioctl(self.fd,0x405c5503,struct.pack('HHHH80sI',3,0x1234,0x5681,1,b'Tablet Pad Screen Touch',0));fcntl.ioctl(self.fd,0x5501)
 def emit(self,t,c,v):os.write(self.fd,struct.pack('llHHi',0,0,t,c,int(v)))
 def update(self,action,index,points):
  points=points.copy()
  if action in (1,3):points={}
  elif action==6 and index<len(points):points.pop(list(points)[index])
  self.emit(1,330,int(bool(points)))
  for pid,slot in list(self.active.items()):
   if pid not in points:self.emit(3,47,slot);self.emit(3,57,-1);del self.active[pid]
  for pid,(x,y) in points.items():
   if pid not in self.active:
    self.active[pid]=next(i for i in range(10) if i not in self.active.values());self.tracking=(self.tracking+1)%65535
    self.emit(3,47,self.active[pid]);self.emit(3,57,self.tracking)
   else:self.emit(3,47,self.active[pid])
   self.emit(3,53,max(0,min(12000,x)));self.emit(3,54,max(0,min(7500,y)))
  if points:
   x,y=next(iter(points.values()));self.emit(3,0,x);self.emit(3,1,y)
  self.emit(0,0,0)
 def reset(self):self.update(3,0,{})
 def close(self):self.reset();fcntl.ioctl(self.fd,0x5502);os.close(self.fd)
