"""Activate installed applications through Hyprland, launching only if no window exists."""
import json,re,subprocess,time
from pathlib import Path
_PENDING={}
_GENERIC={'env','sh','bash','dash','zsh','fish','python','python3','node','electron','java','flatpak','snap','gtk-launch','gio','xdg-open','client','app','desktop','application'}

def _get(app,method,*args):
 fn=getattr(app,method,None)
 try:return fn(*args) if fn else None
 except (TypeError,AttributeError):return None

def _key(value):
 value=str(value or '').strip().casefold()
 return value[:-8] if value.endswith('.desktop') else value

def aliases(app):
 result={}
 def add(value,score):
  value=_key(value)
  if value and value not in _GENERIC:result[value]=max(score,result.get(value,0))
 startup=_get(app,'get_startup_wm_class');ident=_get(app,'get_id')
 add(startup,100);add(ident,90);add(_get(app,'get_string','X-Flatpak'),90)
 # Browser web apps deliberately use a different class from the parent browser.
 special=bool(startup and _key(startup).startswith(('crx_','chrome-','msedge-','brave-')))
 if not special:
  executable=Path(str(_get(app,'get_executable') or '')).name
  add(executable,80)
  if ident:add(_key(ident).rsplit('.',1)[-1],50)
 return result

def matching_windows(app,windows):
 names=aliases(app);strong=[];weak=[]
 for index,window in enumerate(windows):
  if not window.get('mapped',True) or not re.fullmatch(r'0x[0-9a-fA-F]+',str(window.get('address',''))):continue
  score=max((names.get(_key(window.get(key)),0) for key in ('class','initialClass')),default=0)
  if score<=0:continue
  history=window.get('focusHistoryID')
  recent=history if isinstance(history,int) and history>=0 else 1000000+index
  (strong if score>=80 else weak).append((recent,index,window))
 return [item[2] for item in sorted(strong or weak,key=lambda item:(item[0],item[1]))]

def hypr(*args):
 from desktop_session import ctl
 return ctl(*args)
def windows():
 try:return json.loads(hypr('-j','clients'))
 except (OSError,ValueError,subprocess.SubprocessError) as error:raise ValueError('Не удалось получить список открытых окон') from error

def focus_window(address):
 if not re.fullmatch(r'0x[0-9a-fA-F]+',str(address)):raise ValueError('Некорректное окно приложения')
 try:
  active=json.loads(hypr('-j','activewindow'))
  if active.get('address')==address:return True
  hypr('dispatch','hl.dsp.focus({ window = '+json.dumps('address:'+address)+' })')
  for attempt in range(12):
   if json.loads(hypr('-j','activewindow')).get('address')==address:return True
   time.sleep(.025)
 except (OSError,ValueError,subprocess.SubprocessError):return False
 return False

def activate_or_launch(app):
 ident=str(_get(app,'get_id') or '')
 for attempt in range(2):
  candidates=matching_windows(app,windows())
  if not candidates:break
  for candidate in candidates:
   if focus_window(candidate['address']):
    _PENDING.pop(ident,None)
    return {'action':'focused','window':candidate['address']}
  # A window may close while the user is pressing its tile. Re-read before launch.
  if attempt==1:raise ValueError('Не удалось переключиться на открытое окно приложения')
 now=time.monotonic()
 if ident in _PENDING and now-_PENDING[ident]<4:return {'action':'starting'}
 _PENDING[ident]=now
 try:
  from gi.repository import Gio
  from desktop_session import environment
  context=Gio.AppLaunchContext()
  for key,value in environment().items():
   if key in ('WAYLAND_DISPLAY','DISPLAY','HYPRLAND_INSTANCE_SIGNATURE','XDG_RUNTIME_DIR','DBUS_SESSION_BUS_ADDRESS'):context.setenv(key,value)
  if not app.launch([],context):raise ValueError('Не удалось запустить приложение')
 except Exception:
  _PENDING.pop(ident,None);raise
 # The short guard prevents double-taps from spawning another window before startup.
 for old in list(_PENDING):
  if now-_PENDING[old]>=4:_PENDING.pop(old,None)
 return {'action':'launched'}
