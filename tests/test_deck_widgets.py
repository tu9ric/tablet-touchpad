import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import deck_backend as d
class Widgets(unittest.TestCase):
 def test_workspace_rejects_unknown_target(self):
  with patch.object(d,'desktop_state',return_value={'items':[{'id':1}]}),patch.object(d,'run') as command:
   with self.assertRaises(ValueError):d.handle({'op':'workspace','value':999})
   command.assert_not_called()
 def test_quick_actions_are_allowlisted(self):
  with patch.object(d.subprocess,'Popen') as launch:
   with self.assertRaises(ValueError):d.handle({'op':'quick','action':'shutdown'})
   launch.assert_not_called()
 def test_system_percentages_and_space_are_sane(self):
  s=d.system_stats();self.assertEqual(set(s),{'cpu','ram','ram_gb','disk','free_gb'})
  for key in ('cpu','ram','disk'):self.assertTrue(0<=s[key]<=100)
  self.assertGreaterEqual(s['free_gb'],0)
 def test_obsolete_monitor_widget_command_removed(self):
  with self.assertRaises(ValueError):d.handle({'op':'monitors'})
 def test_drawing_redo_uses_ctrl_shift_and_releases_modifiers(self):
  with patch.object(d,'run') as command,patch.object(d,'state',return_value={}):
   d.handle({'op':'shortcut','action':'redo'});command.assert_called_once_with('wtype','-M','ctrl','-M','shift','-k','z','-m','shift','-m','ctrl')
if __name__=='__main__':unittest.main()
