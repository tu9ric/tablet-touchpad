import sys,unittest,base64,json,time
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import deck_backend as d
class BackendTests(unittest.TestCase):
 def test_no_arbitrary_command_or_unknown_launch(self):
  with self.assertRaises(ValueError):d.handle({'op':'shell','cmd':'touch /tmp/not-permitted'})
  with patch.object(d,'apps',return_value=[]),self.assertRaises(ValueError):d.handle({'op':'launch','app':'/bin/sh'})
 def test_command_values_clamped_and_media_allowlist(self):
  with patch.object(d,'run') as run,patch.object(d,'state',return_value={}):
   d.handle({'op':'volume','value':900});run.assert_called_with('wpctl','set-volume','@DEFAULT_AUDIO_SINK@','100%')
   d.handle({'op':'brightness','value':-200});run.assert_called_with('brightnessctl','-q','set','1%')
   with self.assertRaises(ValueError):d.handle({'op':'media','action':'--help'})
 def test_invalid_frame_reports_error_and_worker_remains_usable(self):
  replies=[];e=d.Endpoint(replies.append);e.submit(b'invalid')
  for n in range(50):
   if replies:break
   time.sleep(.01)
  self.assertIn('error',json.loads(base64.b64decode(replies[0].split(b'|')[1])))
  with patch.object(d,'handle',return_value={'media':{}}):
   e.submit(base64.b64encode(json.dumps({'request':7}).encode()))
   for n in range(50):
    if len(replies)>1:break
    time.sleep(.01)
  self.assertEqual(json.loads(base64.b64decode(replies[1].split(b'|')[1]))['request'],7)
  e.close()
 def test_launcher_catalog_uses_requested_capacity_without_skipping_apps(self):
  from unittest.mock import Mock
  apps=[]
  for i in range(60):
   app=Mock();app.get_display_name.return_value='App '+str(i);app.get_id.return_value='app'+str(i)+'.desktop';apps.append(app)
  with patch.object(d,'apps',return_value=apps):
   first=d.handle({'op':'apps','offset':0,'limit':18});second=d.handle({'op':'apps','offset':18,'limit':18})
   self.assertEqual(len(first['apps']),18);self.assertEqual(second['apps'][0]['id'],'app18.desktop');self.assertTrue(second['more']);self.assertEqual(len(d.handle({'op':'apps','limit':999})['apps']),40);self.assertEqual(len(d.handle({'op':'apps'})['apps']),25)
if __name__=='__main__':unittest.main()
