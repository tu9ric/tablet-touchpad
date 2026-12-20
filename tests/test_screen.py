import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
from screen_touch import ScreenTouch
from screen_server import access_units
class Tests(unittest.TestCase):
 def test_touch_lifecycle_and_cancel_release_contacts(self):
  d=ScreenTouch.__new__(ScreenTouch);d.active={};d.tracking=0;events=[];d.emit=lambda *e:events.append(e)
  d.update(0,0,{0:(6000,3750)});d.update(5,1,{0:(6000,3750),2:(7000,4000)})
  self.assertEqual(len(d.active),2)
  d.update(6,1,{0:(6000,3750),2:(7000,4000)});self.assertEqual(list(d.active),[0])
  d.update(3,0,{});self.assertFalse(d.active);self.assertIn((1,330,0),events);self.assertEqual(sum(e==(3,57,-1) for e in events),2)
 def test_annex_b_frames_are_not_split_at_slice_boundaries(self):
  start=b'\0\0\0\1';nal=lambda n,data:start+bytes([n])+data
  data=nal(9,b'a')+nal(7,b'sps')+nal(8,b'pps')+nal(5,b'one')+nal(5,b'two')+nal(9,b'b')+nal(1,b'next')
  with tempfile.TemporaryFile() as f:
   f.write(data);f.seek(0);frames=list(access_units(f))
  self.assertEqual(len(frames),2);self.assertIn(b'one',frames[0]);self.assertIn(b'two',frames[0]);self.assertIn(b'next',frames[1])
if __name__=='__main__':unittest.main()
