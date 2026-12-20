import sys,unittest,json,tempfile,os
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import desktop_session as session
import deck_utilities as utilities
import media_control as media
class SessionTests(unittest.TestCase):
 def setUp(self):session._cached=None;session._checked=0
 def test_service_started_before_login_discovers_current_instance(self):
  with tempfile.TemporaryDirectory() as root:
   socket=Path(root)/'hypr'/'new-session'/'.socket.sock';socket.parent.mkdir(parents=True);socket.touch()
   data=[{'instance':'new-session','wl_socket':'wayland-7'}]
   with patch.dict(os.environ,{'XDG_RUNTIME_DIR':root,'HYPRLAND_INSTANCE_SIGNATURE':'stale','WAYLAND_DISPLAY':'stale'}),patch.object(session.subprocess,'check_output',return_value=json.dumps(data)):
    env=session.environment();self.assertEqual(env['HYPRLAND_INSTANCE_SIGNATURE'],'new-session');self.assertEqual(env['WAYLAND_DISPLAY'],'wayland-7')
 def test_no_arbitrary_choice_between_two_live_sessions(self):
  with tempfile.TemporaryDirectory() as root:
   data=[]
   for name in ('one','two'):
    sock=Path(root)/'hypr'/name/'.socket.sock';sock.parent.mkdir(parents=True);sock.touch();data.append({'instance':name,'wl_socket':'wayland-'+name})
   with patch.dict(os.environ,{'XDG_RUNTIME_DIR':root,'HYPRLAND_INSTANCE_SIGNATURE':'gone'}),patch.object(session.subprocess,'check_output',return_value=json.dumps(data)):
    self.assertEqual(session.environment()['HYPRLAND_INSTANCE_SIGNATURE'],'gone')
 def test_closed_cached_instance_is_replaced(self):
  with tempfile.TemporaryDirectory() as root:
   session._cached={'instance':'old','wl_socket':'wayland-old'};session._checked=session.time.monotonic()
   sock=Path(root)/'hypr'/'new'/'.socket.sock';sock.parent.mkdir(parents=True);sock.touch()
   with patch.dict(os.environ,{'XDG_RUNTIME_DIR':root}),patch.object(session.subprocess,'check_output',return_value=json.dumps([{'instance':'new','wl_socket':'wayland-2'}])):
    self.assertEqual(session.environment()['HYPRLAND_INSTANCE_SIGNATURE'],'new')
class UtilitiesTests(unittest.TestCase):
 def test_unknown_commands_never_execute(self):
  with patch.object(utilities,'run') as run,self.assertRaises(ValueError):utilities.command({'action':'shutdown'})
  run.assert_not_called()
 def test_mic_volume_is_bounded(self):
  with patch.object(utilities,'run') as run:
   utilities.command({'action':'mic_volume','value':999});self.assertEqual(run.call_args.args[-1],'100%')
 def test_output_must_be_present(self):
  with patch.object(utilities,'snapshot',return_value={'outputs':[{'id':'good'}]}),patch.object(utilities,'run') as run,self.assertRaises(ValueError):utilities.command({'action':'audio_output','value':'bad'})
  run.assert_not_called()
 def test_output_switch_moves_existing_streams(self):
  def run(*args):return '[{"index":4},{"index":8}]' if args[-1]=='sink-inputs' else ''
  with patch.object(utilities,'snapshot',return_value={'outputs':[{'id':'headphones'}]}),patch.object(utilities,'run',side_effect=run) as command:
   utilities.command({'action':'audio_output','value':'headphones'});self.assertEqual(command.call_args.args,('pactl','move-sink-input','8','headphones'))
 def test_unavailable_power_profile_never_runs(self):
  with patch.object(utilities,'snapshot',return_value={'power':{'profiles':['balanced']}}),patch.object(utilities,'run') as run,self.assertRaises(ValueError):utilities.command({'action':'power_profile','value':'performance'})
  run.assert_not_called()
class MediaCapabilitiesTests(unittest.TestCase):
 def test_unsupported_rate_is_rejected(self):
  props=Mock()
  with patch.object(media,'selected',return_value=('player',Mock(),props,{'MinimumRate':1,'MaximumRate':1})),patch.object(media.dbus,'Interface'),self.assertRaises(ValueError):media.command({'action':'rate','value':2})
  props.Set.assert_not_called()
 def test_fullscreen_requires_player_support(self):
  props=Mock();props.GetAll.return_value={'CanSetFullscreen':False}
  with patch.object(media,'selected',return_value=('player',Mock(),props,{})),patch.object(media.dbus,'Interface'),self.assertRaises(ValueError):media.command({'action':'fullscreen'})
  props.Set.assert_not_called()
 def test_video_classification_and_real_capabilities(self):
  props=Mock();props.GetAll.return_value={'Identity':'VLC','CanSetFullscreen':True}
  data={'Metadata':{'xesam:title':'Movie','mpris:length':90000000},'CanSeek':True,'MinimumRate':.5,'MaximumRate':2,'CanGoNext':False}
  with patch.object(media,'selected',return_value=('org.mpris.MediaPlayer2.vlc',Mock(),props,data)):
   result=media.snapshot();self.assertEqual(result['kind'],'video');self.assertTrue(result['can_fullscreen']);self.assertTrue(result['can_rate']);self.assertFalse(result['can_next'])
if __name__=='__main__':unittest.main()
