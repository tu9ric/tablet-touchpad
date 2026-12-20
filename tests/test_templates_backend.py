import unittest,json,base64,io
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import workspace_previews as preview
import system_dashboard as dashboard
from PIL import Image
class TemplateBackendTests(unittest.TestCase):
 def test_actual_workspaces_only_no_synthetic_empty_desktops(self):
  ws=[{'id':2,'name':'2','monitor':'DP','type':'normal'},{'id':-5,'name':'code','monitor':'DP','type':'normal'},{'id':-90,'name':'special:term','monitor':'DP','type':'special'}]
  monitor=[{'name':'DP','width':1920,'height':1080,'scale':1,'x':100,'y':20}]
  clients=[{'workspace':{'id':2},'mapped':True,'at':[120,50],'size':[600,400],'class':'editor'}]
  def ctl(*args):return json.dumps({'workspaces':ws,'monitors':monitor,'clients':clients,'activeworkspace':{'id':2}}[args[1]])
  with patch.object(preview,'ctl',side_effect=ctl):
   data=preview.overview();self.assertEqual({w['id'] for w in data['items']},{2,-5});self.assertEqual(next(w for w in data['items'] if w['id']==2)['windows'][0]['x'],20)
 def test_snapshot_rejects_removed_workspace(self):
  with patch.object(preview,'overview',return_value={'items':[]}),self.assertRaises(ValueError):preview.snapshot(999)
 def test_named_workspace_selection_is_validated(self):
  with patch.object(preview,'overview',return_value={'items':[{'id':-5,'name':'code'}],'active':-5}),patch.object(preview,'ctl') as ctl:
   preview.select(-5);self.assertEqual(ctl.call_args.args,('dispatch','hl.dsp.focus({ workspace = "name:code" })'))
 def test_fallback_is_explicit_and_image_payload_is_bounded(self):
  frame={'id':88,'name':'88','width':1920,'height':1080,'windows':[{'x':10,'y':10,'w':1000,'h':600,'app':'editor'}]}
  with patch.object(preview,'overview',return_value={'items':[frame]}),patch.object(preview.subprocess,'check_output',side_effect=OSError('unavailable')):
   result=preview.snapshot(88);self.assertEqual(result['mode'],'layout');raw=base64.b64decode(result['image']);self.assertLessEqual(len(raw),12000);self.assertGreater(Image.open(io.BytesIO(raw)).width,100)
 def test_real_system_dashboard_fields_are_sane(self):
  data=dashboard.snapshot();self.assertGreater(data['threads'],0);self.assertEqual(len(data['cores']),data['threads']);self.assertGreater(data['memory']['total_gb'],0);self.assertGreaterEqual(data['memory']['percent'],0);self.assertLessEqual(data['memory']['percent'],100);self.assertGreater(data['process_count'],0);self.assertIn('disk_io',data);self.assertIsInstance(data['gpu'],list)
if __name__=='__main__':unittest.main()
