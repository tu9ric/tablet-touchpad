"""Rank installed apps from local aggregate usage; never read window/document titles."""
from pathlib import Path
import datetime,json,math,sqlite3,subprocess,time,fcntl,os
from contextlib import closing
from app_launcher import aliases,_key
HOME=Path.home();STATE=HOME/'.local/state/tablet-touchpad/app-usage.json'
_cached=None;_cached_at=0

def history_scores():
 focus={};launch={};today=datetime.date.today();cutoff=(today-datetime.timedelta(days=30)).isoformat()
 path=HOME/'.local/state/serpantinum/focustime/focustime.db'
 if path.exists():
  try:
   with closing(sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True,timeout=.15)) as db:
    for date,app,seconds in db.execute('SELECT log_date, app_class, SUM(seconds) FROM focus_log WHERE log_date >= ? GROUP BY log_date, app_class',(cutoff,)):
     try:age=max(0,(today-datetime.date.fromisoformat(str(date)[:10])).days)
     except ValueError:continue
     key=_key(app);focus[key]=focus.get(key,0)+max(0,float(seconds))/60*math.exp(-age/14)
  except (OSError,ValueError,sqlite3.Error):pass
 try:
  data=json.loads(subprocess.check_output(['serpantinum-core','launcher','rank'],text=True,stderr=subprocess.DEVNULL,timeout=.5))
  launch={_key(k):max(0,float(v))*3 for k,v in data.get('launch',{}).items()}
 except (OSError,ValueError,subprocess.SubprocessError):pass
 return focus,launch

def records():
 try:return json.loads(STATE.read_text())
 except (OSError,ValueError):return {}

def record(ident):
 global _cached
 if not ident:return
 try:
  STATE.parent.mkdir(parents=True,exist_ok=True)
  with STATE.with_suffix('.lock').open('a') as lock:
   fcntl.flock(lock,fcntl.LOCK_EX);data=records();item=data.get(ident,{});data[ident]={'count':int(item.get('count',0))+1,'last':time.time()};temporary=STATE.with_suffix('.tmp');temporary.write_text(json.dumps(data));os.replace(temporary,STATE)
  _cached=None
 except (OSError,ValueError,TypeError):pass

def ranking(apps):
 global _cached,_cached_at
 now=time.monotonic();identities=tuple(a.get_id() for a in apps)
 if _cached and now-_cached_at<30 and _cached[0]==identities:return _cached[1],_cached[2]
 focus,launch=history_scores();local=records();ranked=[]
 for app in apps:
  names=set(aliases(app));names.add(_key(app.get_display_name()));score=max((focus.get(k,0) for k in names),default=0)+max((launch.get(k,0) for k in names),default=0)
  item=local.get(app.get_id(),{});age=max(0,(time.time()-float(item.get('last',0)))/86400);score+=max(0,int(item.get('count',0)))*3*math.exp(-age/14)
  if score>0:ranked.append((score,app))
 ranked.sort(key=lambda pair:(-pair[0],pair[1].get_display_name().casefold()));selected=[a for score,a in ranked[:12]];basis='history'
 if not selected:
  from app_launcher import windows,matching_windows
  try:clients=windows();selected=[a for a in apps if matching_windows(a,clients)][:12]
  except ValueError:selected=[]
  basis='open'
 _cached=(identities,selected,basis);_cached_at=now;return selected,basis

def catalog(apps,query='',offset=0,limit=12):
 frequent,basis=ranking(apps);found=[a for a in frequent if str(query).casefold() in a.get_display_name().casefold()];offset=max(0,int(offset));limit=max(1,min(12,int(limit)))
 return {'apps':[{'id':a.get_id(),'name':a.get_display_name()} for a in found[offset:offset+limit]],'more':len(found)>offset+limit,'offset':offset,'basis':basis,'total':len(found)}
