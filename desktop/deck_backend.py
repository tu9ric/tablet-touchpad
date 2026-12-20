"""Allowlisted desktop controls for authenticated TabletPad connections."""
import base64,json,subprocess,time,threading,os,shutil,datetime,io
from pathlib import Path
from desktop_session import environment
from concurrent.futures import ThreadPoolExecutor
POOL=ThreadPoolExecutor(max_workers=1,thread_name_prefix='deck')
HOME=Path.home()

def run(*args):
 return subprocess.check_output(args,stderr=subprocess.DEVNULL,text=True,timeout=2,env=environment()).strip()
def percent(value):return max(0,min(100,int(value)))
def theme():
 try:return json.loads((HOME/'.local/state/serpantinum/qs_colors.json').read_text())
 except (OSError,ValueError):return {}
def apps():
 from gi.repository import Gio
 return sorted([a for a in Gio.AppInfo.get_all() if a.should_show() and a.get_id()],key=lambda a:a.get_display_name().casefold())
def app_info(ident):
 # Only expose entries already installed in the user's desktop application registry.
 return next((a for a in apps() if a.get_id()==ident),None)
_CPU=None
def system_stats():
 global _CPU
 result={}
 try:
  values=list(map(int,Path('/proc/stat').read_text().splitlines()[0].split()[1:9]));total=sum(values);idle=values[3]+values[4]
  if _CPU and total>_CPU[0]:result['cpu']=percent(100*(1-(idle-_CPU[1])/(total-_CPU[0])))
  else:result['cpu']=0
  _CPU=(total,idle)
  memory={line.split(':')[0]:int(line.split()[1]) for line in Path('/proc/meminfo').read_text().splitlines() if len(line.split())>=2}
  result['ram']=percent(100*(1-memory['MemAvailable']/memory['MemTotal']))
  result['ram_gb']=round((memory['MemTotal']-memory['MemAvailable'])/1024/1024,1)
  disk=shutil.disk_usage(HOME);result['disk']=percent(100*disk.used/disk.total);result['free_gb']=round(disk.free/1024**3,1)
 except (OSError,ValueError,KeyError):pass
 return result
def desktop_state():
 try:
  workspaces=json.loads(run('hyprctl','-j','workspaces'));active=json.loads(run('hyprctl','-j','activeworkspace'))
  by_id={w['id']:w for w in workspaces if w['id']>0}
  for ident in range(1,11):by_id.setdefault(ident,{'id':ident,'name':str(ident),'windows':0})
  return {'active':active['id'],'name':active['name'],'items':[{'id':w['id'],'name':w['name'],'windows':w.get('windows',0)} for w in sorted(by_id.values(),key=lambda w:w['id'])]}
 except Exception:return {'items':[]}
def state():
 result={'system':system_stats(),'workspaces':desktop_state(),'theme':theme(),'media':{'available':False},'volume':None,'brightness':None}
 try:
  v=run('wpctl','get-volume','@DEFAULT_AUDIO_SINK@');result.update(volume=percent(float(v.split()[1])*100),muted='MUTED' in v)
 except Exception:pass
 try:
  paths=sorted(Path('/sys/class/backlight').glob('*'))
  if paths:
   p=paths[0];result['brightness']=percent(int((p/'brightness').read_text())/int((p/'max_brightness').read_text())*100)
 except Exception:pass
 from media_control import snapshot
 result['media']=snapshot()
 from desktop_metrics import extra_metrics
 result.update(extra_metrics())
 for p in sorted(Path('/sys/class/power_supply').glob('*'),key=lambda p:not p.name.startswith('BAT')):
  try:
   if (p/'type').read_text().strip()=='Battery' and (p/'capacity').exists():
    result['battery']=percent((p/'capacity').read_text());result['charging']=(p/'status').read_text().strip();break
  except (OSError,ValueError):continue
 return result
_CACHE=None;_AT=0.;ICONS={}
def handle(q):
 global _CACHE,_AT
 op=q.get('op','state');activation=None
 if op=='macro':
  from automation import macro
  return macro(q)
 if op=='gesture_action':
  from automation import perform
  perform(q.get('action'))
  return {'notice':'Действие выполнено'}
 if op=='drawing':
  from automation import drawing
  drawing(q.get('profile'),q.get('action'))
  return {'notice':'Команда рисования передана'}
 if op in ('utility_state','utility'):
  from deck_utilities import snapshot,command
  if op=='utility':command(q)
  return {'utilities':snapshot()}
 if op=='system_detail':
  from system_dashboard import snapshot
  return {'system_detail':snapshot()}
 if op=='workspace_overview':
  from workspace_previews import overview
  return {'workspace_overview':overview()}
 if op=='workspace_snapshot':
  from workspace_previews import snapshot
  return {'workspace_snapshot':snapshot(q['value'])}
 if op=='workspace_select':
  from workspace_previews import select
  return {'workspace_overview':select(q['value'])}
 if op=='frequent_apps':
  from app_panels import catalog
  return catalog(apps(),q.get('panel','default'),str(q.get('search',''))[:100],q.get('offset',0),q.get('limit',12))
 if op=='app_panel':
  from app_panels import command
  return {'app_panel':command(apps(),q)}
 if op=='apps':
  term=str(q.get('search',''))[:100].casefold();offset=max(0,min(10000,int(q.get('offset',0))));limit=max(1,min(40,int(q.get('limit',25))))
  found=[a for a in apps() if term in a.get_display_name().casefold()]
  return {'apps':[{'id':a.get_id(),'name':a.get_display_name()} for a in found[offset:offset+limit]],'more':len(found)>offset+limit,'offset':offset,'search':term}
 if op=='icon':
  ident=str(q.get('app',''))
  if ident not in ICONS:
   a=app_info(ident)
   if not a:raise ValueError('Приложение не найдено')
   import gi
   gi.require_version('Gtk','3.0')
   from gi.repository import Gtk
   session=environment()
   for key in ('WAYLAND_DISPLAY','DISPLAY','HYPRLAND_INSTANCE_SIGNATURE'):
    if key in session:os.environ[key]=session[key]
   Gtk.init_check()
   from gi.repository import GdkPixbuf
   icon_theme=Gtk.IconTheme.get_default()
   info=icon_theme.lookup_by_gicon(a.get_icon(),192,0) if a.get_icon() else None
   pixbuf=info.load_icon() if info else None
   if pixbuf is None and a.get_icon():
    # AppImage launchers sometimes install only a 1024px hicolor file without
    # updating the theme index. Resolve installed icon names directly as well.
    names=a.get_icon().get_names() if hasattr(a.get_icon(),'get_names') else []
    for name in names:
     if '/' in name:continue
     for root in (HOME/'.local/share/icons',Path('/usr/share/icons'),Path('/usr/local/share/icons')):
      candidates=[p for suffix in ('.png','.svg','.xpm') for p in root.glob('hicolor/*/apps/'+name+suffix)]
      if candidates:
       try:pixbuf=GdkPixbuf.Pixbuf.new_from_file_at_scale(str(candidates[0]),192,192,True)
       except Exception:continue
       break
     if pixbuf:break
   if pixbuf is None:
    info=icon_theme.lookup_icon('application-x-executable',192,0)
    if info:pixbuf=info.load_icon()
   data=''
   if pixbuf:
    pixbuf=pixbuf.scale_simple(192,192,GdkPixbuf.InterpType.BILINEAR)
    ok,png=pixbuf.save_to_bufferv('png',[],[])
    if ok:
     try:
      from PIL import Image
      image=Image.open(io.BytesIO(png));out=io.BytesIO();image.save(out,format='WEBP',quality=85,method=4);png=out.getvalue()
      if len(png)>6000:
       image.thumbnail((128,128));out=io.BytesIO();image.save(out,format='WEBP',quality=85,method=4);png=out.getvalue()
     except ImportError:pass
    if ok and len(png)>16000:
     pixbuf=pixbuf.scale_simple(96,96,GdkPixbuf.InterpType.BILINEAR);ok,png=pixbuf.save_to_bufferv('png',[],[])
    if ok and len(png)<=16000:data=base64.b64encode(png).decode()
   ICONS[ident]=data
  return {'app':ident,'icon':ICONS[ident]}
 if op=='launch':
  a=app_info(str(q.get('app','')))
  if not a:raise ValueError('Приложение не найдено')
  from app_launcher import activate_or_launch
  activation=activate_or_launch(a)
  if activation.get('action')!='starting':
   from app_usage import record
   record(a.get_id())
 elif op=='volume':run('wpctl','set-volume','@DEFAULT_AUDIO_SINK@',str(percent(q['value']))+'%')
 elif op=='mute':run('wpctl','set-mute','@DEFAULT_AUDIO_SINK@','toggle')
 elif op=='brightness':run('brightnessctl','-q','set',str(max(1,percent(q['value'])))+'%')
 elif op=='media':
  from media_control import command
  command(q)
 elif op=='shortcut':
  key={'copy':'c','paste':'v','undo':'z','save':'s','redo':'z','select_all':'a'}.get(q.get('action'))
  if not key:raise ValueError('Неизвестное сочетание клавиш')
  if q.get('action')=='redo':run('wtype','-M','ctrl','-M','shift','-k',key,'-m','shift','-m','ctrl')
  else:run('wtype','-M','ctrl','-k',key,'-m','ctrl')
 elif op=='workspace':
  target=int(q['value']);items=desktop_state()['items']
  if not any(w['id']==target for w in items):raise ValueError('Рабочий стол больше недоступен')
  run('hyprctl','dispatch','hl.dsp.focus({ workspace = '+json.dumps(str(target))+' })')
  for attempt in range(12):
   if json.loads(run('hyprctl','-j','activeworkspace'))['id']==target:break
   time.sleep(.015)
 elif op=='quick':
  action=q.get('action')
  if action=='screenshot':
   folder=HOME/'Pictures/Screenshots';folder.mkdir(parents=True,exist_ok=True)
   output=folder/('TabletPad-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.png')
   run('grim',str(output))
  elif action=='lock':subprocess.Popen(['serpantinum','lock'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,env=environment())
  elif action=='clipboard':
   subprocess.Popen(['serpantinum','msg','toggle','clipboard'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True,env=environment())
  else:raise ValueError('Неизвестное быстрое действие')
 elif op!='state':raise ValueError('Неизвестный виджет')
 if op!='state' or _CACHE is None or time.monotonic()-_AT>.8:_CACHE=state();_AT=time.monotonic()
 result=dict(_CACHE)
 if activation is not None:result['app_activation']=activation
 if op=='quick' and q.get('action')=='screenshot':result['notice']='Снимок сохранён в Pictures/Screenshots'
 if op=='media' and q.get('action')=='like':result['notice']='Команда избранного передана в Spotify'
 return result
class Endpoint:
 def __init__(self,send):self.send=send;self.closed=False;self.pending=0;self.lock=threading.Lock()
 def close(self):self.closed=True
 def submit(self,payload):
  if len(payload)>900:return
  with self.lock:
   if self.closed or self.pending>=4:return
   self.pending+=1
  def work():
   q={}
   try:
    q=json.loads(base64.b64decode(payload,validate=True))
    if not isinstance(q,dict):raise ValueError('Некорректный запрос')
    result=handle(q);result['request']=q.get('request',0)
   except Exception as e:
    op=q.get('op','') if isinstance(q,dict) else ''
    message=str(e)[:160] if isinstance(e,ValueError) else {'media':'Плеер не выполнил команду','volume':'Не удалось изменить громкость','mute':'Не удалось переключить звук','brightness':'Регулировка яркости недоступна на компьютере','launch':'Не удалось открыть приложение','icon':'Не удалось загрузить иконку','workspace':'Не удалось переключить рабочий стол','quick':'Быстрое действие недоступно'}.get(op,'Компьютер не смог выполнить запрос')
    result={'error':message,'op':op,'request':q.get('request',0) if isinstance(q,dict) else 0}
   with self.lock:self.pending-=1
   if not self.closed:
    try:self.send(b'DECK|'+base64.b64encode(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode())+b'\n')
    except (OSError,ValueError):self.closed=True
  POOL.submit(work)
