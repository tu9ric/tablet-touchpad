"""Absolute Linux pen tablet: pressure, tilt, hover and barrel buttons."""
import os,fcntl,struct
class PenTablet:
    def __init__(self):
        self.fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK)
        for ev in (1,3):fcntl.ioctl(self.fd,0x40045564,ev)
        for key in (320,321,330,331,332):fcntl.ioctl(self.fd,0x40045565,key)
        for prop in (0,1):fcntl.ioctl(self.fd,0x4004556e,prop)
        for code,lo,hi,res in ((0,0,12000,100),(1,0,7500,100),(24,0,4095,0),(25,0,255,0),(26,-90,90,1),(27,-90,90,1)):
            fcntl.ioctl(self.fd,0x40045567,code)
            fcntl.ioctl(self.fd,0x401c5504,struct.pack('H2xiiiiii',code,0,lo,hi,0,0,res))
        fcntl.ioctl(self.fd,0x405c5503,struct.pack('HHHH80sI',3,0x1234,0x5680,1,b'Tablet Pad Pen',0))
        fcntl.ioctl(self.fd,0x5501)
    def emit(self,t,c,v):os.write(self.fd,struct.pack('llHHi',0,0,t,c,v))
    def update(self,values):
        x,y,pressure,tiltx,tilty,proximity,down,buttons,eraser=values
        self.emit(1,320,int(bool(proximity) and not eraser));self.emit(1,321,int(bool(proximity) and bool(eraser)))
        self.emit(3,0,max(0,min(12000,x)));self.emit(3,1,max(0,min(7500,y)))
        self.emit(3,24,max(0,min(4095,pressure)) if down else 0)
        self.emit(3,25,0 if down else (10 if proximity else 255))
        self.emit(3,26,max(-90,min(90,tiltx)));self.emit(3,27,max(-90,min(90,tilty)))
        self.emit(1,330,int(bool(down)));self.emit(1,331,int(bool(buttons&32)));self.emit(1,332,int(bool(buttons&64)));self.emit(0,0,0)
    def reset(self):self.update((0,0,0,0,0,0,0,0,0))
    def close(self):self.reset();fcntl.ioctl(self.fd,0x5502);os.close(self.fd)
