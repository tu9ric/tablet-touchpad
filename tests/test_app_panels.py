import sys,unittest,tempfile,json
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import app_panels as panels

def app(ident):
 a=Mock();a.get_id.return_value=ident;a.get_display_name.return_value=ident;return a
class PanelTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.file=patch.object(panels,'FILE',Path(self.tmp.name)/'panels.json');self.file.start();self.apps=[app(str(i)+'.desktop') for i in range(35)];self.rank=patch.object(panels,'ranking',return_value=(self.apps[:12],'history'));self.rank.start()
 def tearDown(self):self.rank.stop();self.file.stop();self.tmp.cleanup()
 def command(self,action,app='20.desktop',panel='one',**kw):return panels.command(self.apps,dict(panel=panel,action=action,app=app,**kw))
 def test_pin_adds_other_installed_app_and_puts_it_first(self):
  state=self.command('pin');self.assertEqual(state['apps'][0],{'id':'20.desktop','name':'20.desktop','pinned':True})
 def test_hide_and_restore_are_reversible(self):
  self.command('hide',app='0.desktop');self.assertNotIn('0.desktop',[a['id'] for a in panels.catalog(self.apps,'one')['apps']]);self.command('restore',app='0.desktop');self.assertEqual(panels.catalog(self.apps,'one')['apps'][0]['id'],'0.desktop')
 def test_pins_are_independent_per_panel(self):
  self.command('pin');self.assertNotIn('20.desktop',[a['id'] for a in panels.catalog(self.apps,'two')['apps']])
 def test_order_survives_reload(self):
  self.command('pin',app='20.desktop');self.command('pin',app='21.desktop');self.command('move',app='21.desktop',direction=-1);self.assertEqual(panels.load()['one']['pinned'],['21.desktop','20.desktop'])
 def test_unpin_returns_frequent_app_to_automatic_section(self):
  self.command('pin',app='0.desktop');state=self.command('unpin',app='0.desktop');self.assertFalse(next(a for a in state['apps'] if a['id']=='0.desktop')['pinned'])
 def test_unknown_app_and_unknown_actions_are_rejected(self):
  with self.assertRaises(ValueError):self.command('pin',app='/bin/sh')
  with self.assertRaises(ValueError):self.command('shell')
 def test_pagination_covers_pins_and_frequent_without_gaps(self):
  for n in range(12,27):self.command('pin',app=str(n)+'.desktop')
  result=[]
  for offset in (0,12,24):result.extend(a['id'] for a in panels.catalog(self.apps,'one',offset=offset,limit=12)['apps'])
  self.assertEqual(len(result),27);self.assertEqual(len(set(result)),27)
if __name__=='__main__':unittest.main()
