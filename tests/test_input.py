import sys,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from receiver import Gestures
from input_engine import InputEngine
class Mouse:
 def __init__(self):self.events=[]
 def button(self,*v):self.events.append(('button',v))
 def move(self,*v):self.events.append(('move',v))
 def precise_scroll(self,*v):self.events.append(('wheel',v))
class Native:
 def __init__(self):self.events=[]
 def update(self,*v):self.events.append(v)
class Tests(unittest.TestCase):
 def router(self):
  e=InputEngine.__new__(InputEngine);e.mouse=Mouse();e.native=Native();e.gestures=Gestures(e.mouse);e.multi=None;e.blocked=False;e.mask=31;e.low_latency=True;e.actions=[];e.action=e.actions.append;return e
 def test_three_finger_tap_never_clicks_or_pastes(self):
  e=self.router();e.gestures.drag=True;e.multi_update(0,0,{0:(10,10)})
  pts={i:(5000+i*300,3000) for i in range(3)}
  e.multi_update(5,2,pts);e.multi_update(6,2,pts);e.multi_update(1,0,{0:(10,10)})
  self.assertFalse(any(k=='button' and value[1] for k,value in e.mouse.events));self.assertEqual(e.actions,[])
  self.assertFalse(any(event[0]==5 for event in e.native.events))
 def test_vertical_actions_toggle_and_do_not_switch_workspaces(self):
  for n,index in ((3,0),(3,1),(4,2),(4,3)):
   for enabled in (False,True):
    e=self.router();e.mask=(1<<index) if enabled else 0
    pts={i:(5000+i*300,5000) for i in range(n)};e.multi_update(0,0,pts);e.multi['time']-=.1
    end={i:(5000+i*300,2000 if index%2==0 else 7000) for i in range(n)};e.multi_update(2,0,end);e.multi_update(6,0,end)
    self.assertEqual(len(e.actions),int(enabled));self.assertFalse(any(event[0]==5 for event in e.native.events))
 def test_four_finger_tap_has_independent_switch(self):
  for enabled in (False,True):
   e=self.router();e.mask=16 if enabled else 0;pts={i:(4000+i*400,3000) for i in range(4)}
   e.multi_update(0,0,pts);e.multi_update(6,0,pts)
   self.assertEqual(e.actions,['PLAY'] if enabled else [])
 def test_horizontal_is_native_and_never_shortcut(self):
  e=self.router();pts={i:(7000+i*200,3000) for i in range(4)};e.multi_update(0,0,pts);e.multi['time']-=.1
  end={i:(3000+i*200,3000) for i in range(4)};e.multi_update(2,0,end);e.multi_update(6,0,end)
  self.assertTrue(any(event[0]==5 for event in e.native.events));self.assertEqual(e.actions,[])
 def test_inverse_reverses_precise_scroll(self):
  values=[]
  for invert in (False,True):
   m=Mouse();g=Gestures(m);g.inverted=invert;g.update(0,0,{0:(0,0)});g.update(5,1,{0:(0,0),1:(100,0)});g.update(2,0,{0:(0,7),1:(100,7)})
   values.append(next(v[1] for k,v in m.events if k=='wheel'))
  self.assertEqual(values[0],-values[1]);self.assertLess(abs(values[0]),120)
 def test_fractional_pointer_motion_is_not_lost(self):
  m=Mouse();g=Gestures(m);g.update(0,0,{0:(0,0)})
  for i in range(1,101):g.update(2,0,{0:(i*.2,0)})
  self.assertAlmostEqual(sum(v[0] for k,v in m.events if k=='move'),30,delta=1)
if __name__=='__main__':unittest.main()
