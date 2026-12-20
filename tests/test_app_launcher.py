import sys,unittest,json
from pathlib import Path
from unittest.mock import patch,Mock,ANY
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import app_launcher as launcher
class App:
 def __init__(self,ident='sample.desktop',startup='Sample',executable='/usr/bin/sample'):
  self.ident=ident;self.startup=startup;self.executable=executable;self.launch=Mock(return_value=True)
 def get_id(self):return self.ident
 def get_startup_wm_class(self):return self.startup
 def get_executable(self):return self.executable
 def get_string(self,key):return None

def window(address='0x123',name='Sample',recent=0,**kw):return dict(address=address,**{'class':name},focusHistoryID=recent,**kw)
class AppLauncherTests(unittest.TestCase):
 def setUp(self):launcher._PENDING.clear()
 def test_existing_window_activated_without_launch(self):
  app=App()
  with patch.object(launcher,'windows',return_value=[window(workspace={'id':5})]),patch.object(launcher,'focus_window',return_value=True) as focus:
   result=launcher.activate_or_launch(app);self.assertEqual(result['action'],'focused');focus.assert_called_once_with('0x123');app.launch.assert_not_called()
 def test_most_recent_window_selected(self):
  app=App();found=launcher.matching_windows(app,[window('0x1',recent=3),window('0x2',recent=1),window('0x3',recent=-1)])
  self.assertEqual([w['address'] for w in found],['0x2','0x1','0x3'])
 def test_executable_alias_matches_vscode_on_wayland(self):
  app=App('com.microsoft.VSCode.desktop','com.microsoft.VSCode','/usr/bin/code')
  self.assertEqual(len(launcher.matching_windows(app,[window(name='code')])),1)
 def test_snap_desktop_entry_matches_spotify(self):
  app=App('spotify_spotify.desktop','spotify','/var/lib/snapd/snap/bin/spotify')
  self.assertEqual(len(launcher.matching_windows(app,[window(name='Spotify')])),1)
 def test_unrelated_window_title_and_generic_wrapper_are_not_matched(self):
  app=App('org.example.Editor.desktop',None,'flatpak')
  self.assertEqual(launcher.matching_windows(app,[window(name='flatpak',title='Editor'),window(name='browser',title='org.example.Editor')]),[])
 def test_browser_web_app_does_not_activate_parent_browser(self):
  app=App('chrome-webapp.desktop','crx_mywebapp','/usr/bin/google-chrome')
  self.assertEqual(launcher.matching_windows(app,[window(name='google-chrome')]),[])
 def test_unmapped_and_invalid_addresses_are_rejected(self):
  self.assertEqual(launcher.matching_windows(App(),[window(mapped=False),window(address='0x1;bad')]),[])
 def test_app_launches_when_no_window_exists_and_double_tap_is_guarded(self):
  app=App()
  with patch.object(launcher,'windows',return_value=[]):
   self.assertEqual(launcher.activate_or_launch(app)['action'],'launched');self.assertEqual(launcher.activate_or_launch(app)['action'],'starting');app.launch.assert_called_once_with([],ANY)
 def test_focus_failure_does_not_create_duplicate(self):
  app=App()
  with patch.object(launcher,'windows',return_value=[window()]),patch.object(launcher,'focus_window',return_value=False),self.assertRaises(ValueError):launcher.activate_or_launch(app)
  app.launch.assert_not_called()
 def test_closed_window_race_rechecked_before_launch(self):
  app=App()
  with patch.object(launcher,'windows',side_effect=[[window()],[]]),patch.object(launcher,'focus_window',return_value=False):self.assertEqual(launcher.activate_or_launch(app)['action'],'launched')
  app.launch.assert_called_once()
 def test_window_focus_uses_validated_hyprland_selector(self):
  with patch.object(launcher,'hypr',side_effect=[json.dumps({'address':'0x2'}),'ok',json.dumps({'address':'0x1'})]) as ctl:
   self.assertTrue(launcher.focus_window('0x1'));self.assertEqual(ctl.call_args_list[1].args,('dispatch','hl.dsp.focus({ window = "address:0x1" })'))
if __name__=='__main__':unittest.main()
