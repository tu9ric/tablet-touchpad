import sys,unittest,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import media_control as m
class MediaTests(unittest.TestCase):
 def test_no_spotify_window_never_sends_shortcut(self):
  with patch.object(m,'ctl',return_value='[]'),patch.object(m.subprocess,'run') as keys:
   with self.assertRaises(ValueError):m.spotify_shortcut('like','spotify:track:abc')
   keys.assert_not_called()
 def test_wrong_focus_never_receives_spotify_shortcut(self):
  def ctl(*args):
   if args==('-j','clients'):return json.dumps([{'class':'Spotify','address':'0xabc'}])
   if args==('-j','activewindow'):return json.dumps({'class':'editor','address':'0xdef'})
   return 'ok'
  with patch.object(m,'ctl',side_effect=ctl),patch.object(m.time,'sleep'),patch.object(m.subprocess,'run') as keys:
   with self.assertRaises(ValueError):m.spotify_shortcut('like','')
   keys.assert_not_called()
 def test_track_change_prevents_favorite_shortcut(self):
  def ctl(*args):
   if args==('-j','clients'):return json.dumps([{'class':'Spotify','address':'0xabc'}])
   if args==('-j','activewindow'):return json.dumps({'class':'Spotify','address':'0xabc'})
   return 'ok'
  with patch.object(m,'ctl',side_effect=ctl),patch.object(m,'snapshot',return_value={'uri':'spotify:track:new'}),patch.object(m.subprocess,'run') as keys:
   with self.assertRaises(ValueError):m.spotify_shortcut('like','spotify:track:old')
   keys.assert_not_called()
 def test_verified_spotify_focus_and_track_send_targeted_shortcut(self):
  def ctl(*args):
   if args==('-j','clients'):return json.dumps([{'class':'Spotify','address':'0xabc'}])
   if args==('-j','activewindow'):return json.dumps({'class':'Spotify','address':'0xabc'})
   return 'ok'
  with patch.object(m,'ctl',side_effect=ctl) as commands,patch.object(m.time,'sleep'),patch.object(m,'snapshot',return_value={'uri':'spotify:track:same'}),patch.object(m.subprocess,'run') as keys:
   m.spotify_shortcut('like','spotify:track:same');keys.assert_not_called();self.assertTrue(any('send_shortcut' in str(call) and 'address:0xabc' in str(call) for call in commands.call_args_list))
 def test_queue_and_liked_leave_spotify_in_foreground(self):
  for action in ('queue','liked'):
   calls=[];active={'class':'editor','address':'0xdef'}
   def ctl(*args):
    calls.append(args)
    if args==('-j','clients'):return json.dumps([{'class':'Spotify','address':'0xabc'}])
    if args==('-j','activewindow'):return json.dumps(active)
    if 'hl.dsp.focus' in args[-1]:active.update({'class':'Spotify','address':'0xabc'})
    return 'ok'
   with patch.object(m,'ctl',side_effect=ctl),patch.object(m.time,'sleep'):
    m.spotify_shortcut(action,'');self.assertEqual(sum('hl.dsp.focus' in str(call) for call in calls),1);self.assertEqual(active['address'],'0xabc')
if __name__=='__main__':unittest.main()
