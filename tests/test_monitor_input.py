import sys,unittest,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from input_engine import InputEngine
from receiver import Gestures
class Device:
 def __init__(self):self.events=[]
 def update(self,*v):self.events.append(v)
 def reset(self):self.events.append(('reset',))
 def button(self,*v):self.events.append(('button',v))
 def move(self,*v):self.events.append(('move',v))
 def precise_scroll(self,*v):self.events.append(('scroll',v))
class Tests(unittest.TestCase):
 def router(self):
  e=InputEngine.__new__(InputEngine);e.mouse=Device();e.native=Device();e.pen=Device();e.touchscreen=Device();e.gestures=Gestures(e.mouse)
  e.current={};e.target=None;e.multi=None;e.blocked=False;e.mask=31;e.low_latency=True;e.mon_points={};e.mon_max=0;e.mon_drag=False;e.mon_origin={};e.mon_start=0;e.actions=[];e.action=e.actions.append
  return e
 def test_tap_is_absolute_and_does_not_drag(self):
  e=self.router();p={0:(6000,3750)};e.monitor_update(0,0,p);e.monitor_update(1,0,p);e.monitor_hold(time.monotonic()+1)
  self.assertIn((0,0,p),e.touchscreen.events);self.assertIn((1,0,p),e.touchscreen.events)
  self.assertFalse(any(v[0]=='move' for v in e.mouse.events))
 def test_two_finger_swipe_scrolls_without_touch_click(self):
  e=self.router();e.monitor_update(0,0,{0:(5000,3500)});p={0:(5000,3500),1:(6000,3500)};e.monitor_update(5,1,p)
  e.monitor_update(2,0,{0:(5000,3900),1:(6000,3900)});e.monitor_update(6,1,p);e.monitor_update(1,0,{0:(5000,3900)})
  self.assertTrue(any(v[0]=='scroll' for v in e.mouse.events));self.assertFalse(any(isinstance(v[0],int) and v[0]==0 for v in e.touchscreen.events))
 def test_three_four_finger_swipes_share_native_gestures(self):
  for n in (3,4):
   e=self.router();p={i:(8000+i*200,3000) for i in range(n)};e.monitor_update(0,0,p);e.multi['time']-=.1
   end={i:(3000+i*200,3000) for i in range(n)};e.monitor_update(2,0,end);e.monitor_update(1,0,end)
   self.assertTrue(any(v[0]==5 for v in e.native.events));self.assertFalse(any(v[0]=='button' and v[1][1] for v in e.mouse.events))
if __name__=='__main__':unittest.main()
