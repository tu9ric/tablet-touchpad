"""Linux type-B multitouch touchpad for native compositor gestures."""
import os, fcntl, struct, time
class NativePad:
    def __init__(self):
        self.fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK)
        self.active={}; self.tracking=0
        for ev in (1,3): fcntl.ioctl(self.fd,0x40045564,ev)
        for k in (272,330,325,333,334,335,328): fcntl.ioctl(self.fd,0x40045565,k)
        for prop in (0,2): fcntl.ioctl(self.fd,0x4004556e,prop)
        for code,maximum,res in ((0,12000,100),(1,7500,100),(47,9,0),(53,12000,100),(54,7500,100),(57,65535,0)):
            fcntl.ioctl(self.fd,0x40045567,code)
            # uinput_abs_setup: u16 code, padding, input_absinfo.
            fcntl.ioctl(self.fd,0x401c5504,struct.pack('H2xiiiiii',code,0,0,maximum,0,0,res))
        setup=struct.pack('HHHH80sI',3,0x1234,0x5679,1,b'Tablet Pad Gestures',0)
        fcntl.ioctl(self.fd,0x405c5503,setup)
        fcntl.ioctl(self.fd,0x5501)
    def emit(self,t,c,v): os.write(self.fd,struct.pack('llHHi',0,0,t,c,int(v)))
    def update(self,action,index,points):
        points=points.copy()
        if action in (1,3): points={}
        elif action==6 and index<len(points): points.pop(list(points)[index])
        if len(points)<3: points={}
        n=len(points)
        self.emit(1,330,int(n>0))
        for key,count in ((325,1),(333,2),(334,3),(335,4),(328,5)):
            self.emit(1,key,int(n==count))
        for pid,slot in list(self.active.items()):
            if pid not in points:
                self.emit(3,47,slot); self.emit(3,57,-1); del self.active[pid]
        for pid,(x,y) in points.items():
            if pid not in self.active:
                slot=next(s for s in range(10) if s not in self.active.values())
                self.active[pid]=slot; self.tracking=(self.tracking+1)%65535
                self.emit(3,47,slot); self.emit(3,57,self.tracking)
            else: self.emit(3,47,self.active[pid])
            self.emit(3,53,max(0,min(12000,x))); self.emit(3,54,max(0,min(7500,y)))
        if points:
            x,y=next(iter(points.values())); self.emit(3,0,x); self.emit(3,1,y)
        self.emit(0,0,0)
    def close(self):
        self.update(3,0,{}); fcntl.ioctl(self.fd,0x5502); os.close(self.fd)
