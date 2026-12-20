"""Validated gesture actions, drawing profiles and bounded sequential macros."""
import json,re,subprocess,threading,time
from desktop_session import environment
ACTIONS={'off','native','workspace_next','workspace_prev','window_next','window_prev','fullscreen','desktop','escape','media_play','media_next','media_prev','mute','sound_off','sound_on','media_pause','media_resume','volume_up','volume_down','undo','redo','save','copy','paste','screenshot','clipboard'}
DRAWING={
 'krita':{'brush':'b','eraser':'e','size_up':'bracketright','size_down':'bracketleft','zoom_in':'plus','zoom_out':'minus','fit':'2','rotate_reset':'5','color_picker':'p'},
 'gimp':{'brush':'p','eraser':'Shift+e','size_up':'bracketright','size_down':'bracketleft','zoom_in':'plus','zoom_out':'minus','fit':'Ctrl+Shift+j','rotate_reset':'exclam','color_picker':'o'},
 'blender':{'zoom_in':'KP_Add','zoom_out':'KP_Subtract','fit':'Home','rotate_reset':'KP_1'},
 'generic':{'brush':'b','eraser':'e','size_up':'bracketright','size_down':'bracketleft','zoom_in':'Ctrl+plus','zoom_out':'Ctrl+minus','fit':'Ctrl+0','rotate_reset':'0','color_picker':'i'}}
KEYS=set('abcdefghijklmnopqrstuvwxyz0123456789')|{'Tab','Escape','Return','BackSpace','Delete','Left','Right','Up','Down','Home','End','Page_Up','Page_Down','space','plus','minus','bracketleft','bracketright','exclam','KP_Add','KP_Subtract','KP_1'}|{f'F{i}' for i in range(1,13)}
MODS={'Ctrl':'ctrl','Shift':'shift','Alt':'alt','Super':'logo'}
_LOCK=threading.Lock();_RECENT={};_DESKTOP=None
def shortcut_parts(value):
 if not isinstance(value,str) or len(value)>80:raise ValueError('Некорректное сочетание клавиш')
 parts=value.split('+');mods=parts[:-1];key=parts[-1]
 if key not in KEYS or len(mods)>4 or len(set(mods))!=len(mods) or any(m not in MODS for m in mods):raise ValueError('Используйте Ctrl, Shift, Alt, Super и одну клавишу')
 return mods,key

def valid_action(action):
 if not isinstance(action,str):raise ValueError('Некорректное действие')
 if action.startswith('key:'):shortcut_parts(action[4:])
 elif action not in ACTIONS:raise ValueError('Неизвестное действие')
 return action

def keypress(value):
 mods,key=shortcut_parts(value);args=['wtype']
 for m in mods:args+=['-M',MODS[m]]
 args+=['-k',key]
 for m in reversed(mods):args+=['-m',MODS[m]]
 try:subprocess.run(args,check=True,capture_output=True,timeout=2,env=environment())
 finally:
  # Release even if injection fails halfway through; do not leave Ctrl/Alt stuck.
  if mods:subprocess.run(['wtype']+sum((['-m',MODS[m]] for m in reversed(mods)),[]),capture_output=True,timeout=2,env=environment())

def perform(action):
 valid_action(action)
 if action in ('off','native'):return
 if action.startswith('key:'):keypress(action[4:]);return
 if action in ('undo','redo','save','copy','paste','escape'):
  keypress({'undo':'Ctrl+z','redo':'Ctrl+Shift+z','save':'Ctrl+s','copy':'Ctrl+c','paste':'Ctrl+v','escape':'Escape'}[action]);return
 from deck_backend import run,handle
 if action.startswith('workspace_'):
  from desktop_session import ctl
  ctl('dispatch','hl.dsp.focus({ workspace = '+json.dumps('r+1' if action.endswith('next') else 'r-1')+' })')
 elif action.startswith('window_'):
  if action=='window_next':run('hyprctl','dispatch','hl.dsp.window.cycle_next()')
  else:keypress('Alt+Shift+Tab')
 elif action=='fullscreen':keypress('Super+F11')
 elif action=='desktop':
  from desktop_session import ctl
  global _DESKTOP
  active=json.loads(ctl('-j','activeworkspace'))
  if active['name']=='tablet-desktop':dest=_DESKTOP or '1'
  else:_DESKTOP=active['name'];dest='name:tablet-desktop'
  ctl('dispatch','hl.dsp.focus({ workspace = '+json.dumps(dest)+' })')
 elif action in ('media_pause','media_resume'):
  from media_control import selected,PLAYER
  import dbus
  try:_,obj,_,_=selected(None)
  except ValueError:
   if action=='media_pause':return
   raise
  getattr(dbus.Interface(obj,PLAYER),'Pause' if action=='media_pause' else 'Play')(timeout=1)
 elif action in ('sound_off','sound_on'):run('wpctl','set-mute','@DEFAULT_AUDIO_SINK@','1' if action=='sound_off' else '0')
 elif action.startswith('media_'):handle({'op':'media','action':{'media_play':'play-pause','media_next':'next','media_prev':'previous'}[action]})
 elif action=='mute':run('wpctl','set-mute','@DEFAULT_AUDIO_SINK@','toggle')
 elif action in ('volume_up','volume_down'):run('wpctl','set-volume','-l','1','@DEFAULT_AUDIO_SINK@','5%+' if action.endswith('up') else '5%-')
 elif action in ('screenshot','clipboard'):handle({'op':'quick','action':action})

def drawing(profile,action):
 if action in ('undo','redo','save'):perform(action);return
 if profile not in DRAWING or action not in DRAWING[profile]:raise ValueError('Неизвестная команда рисования')
 keypress(DRAWING[profile][action])

def validate_steps(steps):
 if not isinstance(steps,list) or not 1<=len(steps)<=8:raise ValueError('В макросе должно быть от 1 до 8 шагов')
 result=[];delay=0
 for step in steps:
  if not isinstance(step,dict):raise ValueError('Некорректный шаг')
  kind=step.get('type','action');value=step.get('value')
  if kind=='action':valid_action(value)
  elif kind=='launch':
   if not isinstance(value,str) or len(value)>200 or not value.endswith('.desktop') or '/' in value or '\x00' in value:raise ValueError('Выберите установленное приложение')
  elif kind=='wait':
   if type(value) not in (int,float) or not 0<=value<=3:raise ValueError('Пауза — от 0 до 3 секунд')
   delay+=value
  else:raise ValueError('Неизвестный шаг макроса')
  result.append({'type':kind,'value':value})
 if delay>6:raise ValueError('Суммарная пауза — не более 6 секунд')
 return result

def macro(q):
 steps=validate_steps(q.get('steps'));token=q.get('token')
 if not isinstance(token,str) or not re.fullmatch(r'[A-Za-z0-9-]{8,80}',token):raise ValueError('Нет идентификатора запуска')
 if not _LOCK.acquire(blocking=False):raise ValueError('Другой макрос ещё выполняется')
 completed=0
 try:
  if token in _RECENT:return {'notice':'Этот запуск уже обработан','completed':_RECENT[token]}
  # Mark before execution: retry after a partial failure must never repeat destructive keystrokes.
  _RECENT[token]=0
  for step in steps:
   kind,value=step['type'],step['value']
   if kind=='wait':time.sleep(value)
   elif kind=='launch':
    from deck_backend import app_info
    from app_launcher import activate_or_launch,matching_windows,windows,focus_window
    app=app_info(value)
    if app is None:raise ValueError('Приложение не установлено: '+value)
    activate_or_launch(app)
    deadline=time.monotonic()+4
    while True:
     candidates=matching_windows(app,windows())
     if candidates and focus_window(candidates[0]['address']):break
     if time.monotonic()>=deadline:raise ValueError('Окно приложения не появилось; оставшиеся шаги отменены')
     time.sleep(.1)
   else:perform(value)
   completed+=1;_RECENT[token]=completed
  return {'notice':'Макрос выполнен · шагов: '+str(completed),'completed':completed}
 except Exception as e:raise ValueError(f'Выполнено {completed} из {len(steps)}. '+str(e)[:100]) from e
 finally:
  while len(_RECENT)>128:_RECENT.pop(next(iter(_RECENT)))
  _LOCK.release()
