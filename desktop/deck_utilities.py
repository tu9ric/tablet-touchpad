"""Allowlisted audio, power and foreground-window controls for Deck widgets."""
import json,subprocess,shutil
from desktop_session import environment,ctl

def run(*args):return subprocess.check_output(args,text=True,stderr=subprocess.DEVNULL,timeout=1,env=environment()).strip()
def snapshot():
 result={'microphone':{'available':False},'outputs':[],'power':{'available':False},'window':{}}
 try:
  raw=run('wpctl','get-volume','@DEFAULT_AUDIO_SOURCE@');result['microphone']={'available':True,'volume':round(float(raw.split()[1])*100),'muted':'MUTED' in raw}
 except (OSError,ValueError,subprocess.SubprocessError):pass
 try:
  default=run('pactl','get-default-sink')
  for sink in json.loads(run('pactl','-f','json','list','sinks')):
   result['outputs'].append({'id':str(sink['name']),'name':str(sink.get('description',sink['name']))[:70],'active':sink['name']==default})
 except (OSError,ValueError,KeyError,subprocess.SubprocessError):pass
 try:
  active=run('powerprofilesctl','get');raw=run('powerprofilesctl','list');profiles=[v for v in ('power-saver','balanced','performance') if v+':' in raw]
  result['power']={'available':bool(profiles),'active':active,'profiles':profiles}
 except (OSError,ValueError,subprocess.SubprocessError):pass
 try:
  w=json.loads(ctl('-j','activewindow'));result['window']={'title':str(w.get('title',''))[:100],'app':w.get('class',''),'available':bool(w.get('address'))}
 except ValueError:pass
 return result

def command(q):
 action=q.get('action')
 if action=='mic_mute':run('wpctl','set-mute','@DEFAULT_AUDIO_SOURCE@','toggle')
 elif action=='mic_volume':run('wpctl','set-volume','@DEFAULT_AUDIO_SOURCE@',str(max(0,min(100,int(q['value']))))+'%')
 elif action=='audio_output':
  target=str(q.get('value',''));data=snapshot()
  if not any(o['id']==target for o in data['outputs']):raise ValueError('Аудиовыход больше недоступен')
  run('pactl','set-default-sink',target)
  for stream in json.loads(run('pactl','-f','json','list','sink-inputs')):run('pactl','move-sink-input',str(int(stream['index'])),target)
 elif action=='power_profile':
  value=q.get('value')
  if value not in snapshot()['power'].get('profiles',[]):raise ValueError('Профиль питания недоступен')
  run('powerprofilesctl','set',value)
 elif action in ('window_next','window_previous'):
  from app_launcher import windows,focus_window
  items=[w for w in windows() if w.get('mapped',True) and w.get('address')];active=json.loads(ctl('-j','activewindow')).get('address')
  if not items:raise ValueError('Нет открытых окон')
  index=next((i for i,w in enumerate(items) if w['address']==active),0);target=items[(index+(1 if action=='window_next' else -1))%len(items)]
  if not focus_window(target['address']):raise ValueError('Не удалось переключить окно')
 elif action=='window_fullscreen':ctl('dispatch','hl.dsp.window.fullscreen({ mode = "fullscreen", action = "toggle" })')
 else:raise ValueError('Неизвестное действие виджета')
