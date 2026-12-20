import sys,unittest,math
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from receiver import Gestures
class Mouse:
 def __init__(self):self.wheels=[]
 def precise_scroll(self,x,y):self.wheels.append((x,y))
 def button(self,*v):pass
 def move(self,*v):pass
class ScrollTests(unittest.TestCase):
 def swipe(self,dt,invert=False):
  m=Mouse();g=Gestures(m);g.inverted=invert;t=100.
  with patch('receiver.time.monotonic',return_value=t):
   g.update(0,0,{0:(0,0)});g.update(5,1,{0:(0,0),1:(100,0)})
  for n in range(1,6):
   with patch('receiver.time.monotonic',return_value=t+n*dt):g.update(2,0,{0:(0,n*8),1:(100,n*8)})
  return m,g,t+5*dt
 def test_faster_swipe_accelerates_same_distance(self):
  slow,_,_=self.swipe(.1);fast,_,_=self.swipe(.008)
  self.assertGreater(abs(sum(y for x,y in fast.wheels)),abs(sum(y for x,y in slow.wheels))*1.4)
 def test_inertia_decays_stops_and_cancels(self):
  m,g,t=self.swipe(.01)
  with patch('receiver.time.monotonic',return_value=t+.005):g.update(6,1,{0:(0,40),1:(100,40)})
  self.assertGreater(g.inertia_until,0)
  before=len(m.wheels)
  for n in range(1,80):g.tick(t+.005+n/120)
  self.assertGreater(len(m.wheels),before);self.assertEqual(g.inertia_until,0)
  count=len(m.wheels);g.tick(t+10);self.assertEqual(len(m.wheels),count)
  with patch('receiver.time.monotonic',return_value=t+11):g.update(0,0,{0:(0,0)})
  self.assertEqual(g.inertia_until,0)
 def test_inverse_includes_inertia(self):
  results=[]
  for invert in (False,True):
   m,g,t=self.swipe(.01,invert)
   with patch('receiver.time.monotonic',return_value=t+.001):g.update(6,1,{0:(0,40),1:(100,40)})
   for n in range(1,50):g.tick(t+.001+n/120)
   results.append(m.wheels)
  self.assertEqual(results[0],[( -x,-y) for x,y in results[1]])
 def test_stationary_release_does_not_fling(self):
  m,g,t=self.swipe(.01)
  with patch('receiver.time.monotonic',return_value=t+.2):g.update(6,1,{0:(0,40),1:(100,40)})
  self.assertEqual(g.inertia_until,0)
