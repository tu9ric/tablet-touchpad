import sys,unittest,tempfile,datetime,sqlite3,json
from pathlib import Path
from contextlib import closing
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'desktop'))
import app_usage as usage

def app(ident,name,startup=None):
 a=Mock();a.get_id.return_value=ident;a.get_display_name.return_value=name;a.get_startup_wm_class.return_value=startup or name;a.get_executable.return_value=name;a.get_string.return_value=None;return a
class UsageTests(unittest.TestCase):
 def setUp(self):usage._cached=None
 def test_ranking_only_includes_installed_apps_with_usage(self):
  apps=[app('browser.desktop','Browser'),app('editor.desktop','Editor'),app('unused.desktop','Unused')]
  with patch.object(usage,'history_scores',return_value=({'browser':100,'editor':5,'removed':9999},{})),patch.object(usage,'records',return_value={}):
   result=usage.catalog(apps);self.assertEqual([a['id'] for a in result['apps']],['browser.desktop','editor.desktop']);self.assertEqual(result['basis'],'history')
 def test_search_does_not_expand_into_the_entire_catalog(self):
  apps=[app('browser.desktop','Browser'),app('unused.desktop','Unused')]
  with patch.object(usage,'history_scores',return_value=({'browser':100},{})),patch.object(usage,'records',return_value={}):self.assertEqual(usage.catalog(apps,'Unused')['apps'],[])
 def test_frequent_list_is_capped_at_twelve(self):
  apps=[app(str(i)+'.desktop','App'+str(i)) for i in range(25)]
  with patch.object(usage,'history_scores',return_value=({('app'+str(i)):i+1 for i in range(25)},{})),patch.object(usage,'records',return_value={}):
   first=usage.catalog(apps,limit=8);second=usage.catalog(apps,offset=8,limit=8);self.assertEqual(len(first['apps']),8);self.assertEqual(len(second['apps']),4);self.assertFalse(second['more']);self.assertEqual(first['apps'][0]['id'],'24.desktop')
 def test_aggregate_focus_query_never_needs_window_titles(self):
  with tempfile.TemporaryDirectory() as root:
   dbpath=Path(root)/'.local/state/serpantinum/focustime/focustime.db';dbpath.parent.mkdir(parents=True)
   with closing(sqlite3.connect(dbpath)) as db:
    db.execute('create table focus_log(log_date text,app_class text,seconds integer)');db.execute('insert into focus_log values(?,?,?)',(datetime.date.today().isoformat(),'Browser',3600));db.commit()
   with patch.object(usage,'HOME',Path(root)),patch.object(usage.subprocess,'check_output',return_value='{"launch":{}}'):
    focus,launch=usage.history_scores();self.assertEqual(focus['browser'],60)
 def test_open_app_fallback_does_not_fill_with_unused_apps(self):
  import app_launcher
  with patch.object(usage,'history_scores',return_value=({},{})),patch.object(usage,'records',return_value={}),patch.object(app_launcher,'windows',return_value=[{'address':'0x1','class':'Browser'}]):
   result=usage.catalog([app('browser.desktop','Browser'),app('unused.desktop','Unused')]);self.assertEqual(len(result['apps']),1);self.assertEqual(result['basis'],'open')
 def test_open_counts_persist_without_titles_or_urls(self):
  with tempfile.TemporaryDirectory() as root,patch.object(usage,'STATE',Path(root)/'usage.json'):
   usage.record('browser.desktop');usage.record('browser.desktop');data=json.loads(usage.STATE.read_text());self.assertEqual(data['browser.desktop']['count'],2);self.assertEqual(set(data['browser.desktop']),{'count','last'})
if __name__=='__main__':unittest.main()
