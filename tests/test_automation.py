import json,base64,time,unittest
from unittest.mock import patch
import automation as a
from input_engine import InputEngine
import test_monitor_input
class AutomationTests(unittest.TestCase):
 def setUp(self):a._RECENT.clear()
 def test_valid_hotkeys_and_reject_shell_and_invalid_modifiers(self):
  for key in ('Ctrl+Shift+s','Alt+Tab','Super+e','Escape','bracketleft','KP_Add'):a.shortcut_parts(key)
  for key in ('Ctrl+Ctrl+x','bash -c rm','Ctrl+;','Super+','Ctrl+A','Meta+s'):
   with self.assertRaises(ValueError):a.shortcut_parts(key)
 def test_validate_entire_macro_before_first_side_effect(self):
  with patch.object(a,'perform') as run:
   with self.assertRaises(ValueError):a.macro({'token':'test-invalid','steps':[{'value':'save'},{'value':'shell:bad'}]})
   run.assert_not_called()
 def test_order_and_duplicate_delivery(self):
  with patch.object(a,'perform') as run,patch.object(a.time,'sleep') as sleep:
   q={'token':'test-macro-123','steps':[{'value':'save'},{'type':'wait','value':.5},{'value':'screenshot'}]}
   self.assertEqual(a.macro(q)['completed'],3);a.macro(q)
   self.assertEqual([c.args[0] for c in run.call_args_list],['save','screenshot']);sleep.assert_called_once_with(.5)
 def test_failed_macro_stops_and_retry_does_not_repeat(self):
  with patch.object(a,'perform',side_effect=[None,ValueError('unavailable')]) as run:
   q={'token':'test-failed-123','steps':[{'value':'save'},{'value':'screenshot'},{'value':'copy'}]}
   with self.assertRaisesRegex(ValueError,'Выполнено 1 из 3'):a.macro(q)
   self.assertEqual(a.macro(q)['completed'],1);self.assertEqual(run.call_count,2)
 def test_bounds_and_uninstalled_paths(self):
  for steps in ([],[{'value':'save'}]*9,[{'type':'wait','value':4}],[{'type':'wait','value':3}]*3,[{'type':'launch','value':'/bin/evil.desktop'}]):
   with self.assertRaises(ValueError):a.validate_steps(steps)
 def test_profile_commands_and_blender_do_not_use_delete(self):
  with patch.object(a,'keypress') as key:
   a.drawing('krita','brush');key.assert_called_with('b')
   a.drawing('gimp','eraser');key.assert_called_with('Shift+e')
   with self.assertRaises(ValueError):a.drawing('blender','brush')
 def test_modifier_release_after_injection_failure(self):
  import subprocess
  with patch.object(a.subprocess,'run',side_effect=[subprocess.TimeoutExpired('wtype',2),None]) as run:
   with self.assertRaises(subprocess.TimeoutExpired):a.keypress('Ctrl+Shift+z')
   self.assertEqual(run.call_args.args[0],['wtype','-m','shift','-m','ctrl'])
 def test_new_gesture_mapping_suppresses_native_and_clicks(self):
  e=test_monitor_input.Tests().router();e.bindings={'3_left':'undo'};actions=[];e.configured_action=actions.append
  p={i:(8000+i*200,3000) for i in range(3)};e.multi_update(0,0,p);e.multi['time']-=.1
  end={i:(3000+i*200,3000) for i in range(3)};e.multi_update(2,0,end);e.multi_update(6,2,end);e.multi_update(1,0,end)
  self.assertEqual(actions,['undo']);self.assertFalse(any(v[0]==5 for v in e.native.events));self.assertFalse(any(v[0]=='button' and v[1][1] for v in e.mouse.events))
 def test_mapping_validation_leaves_old_config_on_invalid(self):
  e=test_monitor_input.Tests().router();e.bindings={'3_left':'native'}
  e.command('V',base64.b64encode(json.dumps({'3_left':'undo'}).encode()).decode());self.assertEqual(e.bindings,{'3_left':'undo'})
  with self.assertRaises(ValueError):e.command('V',base64.b64encode(json.dumps({'2_left':'save'}).encode()).decode())
  self.assertEqual(e.bindings,{'3_left':'undo'})
if __name__=='__main__':unittest.main()
