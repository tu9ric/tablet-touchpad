"""MPRIS controls and verified foreground-only Spotify keyboard integration."""
import json,subprocess,time
import dbus
PREFIX='org.mpris.MediaPlayer2.';PLAYER='org.mpris.MediaPlayer2.Player';PROPS='org.freedesktop.DBus.Properties';PATH='/org/mpris/MediaPlayer2'

def selected(wanted=None):
 bus=dbus.SessionBus();found=[]
 for name in bus.list_names():
  if not str(name).startswith(PREFIX):continue
  if wanted and str(name)!=wanted:continue
  try:
   obj=bus.get_object(str(name),PATH);props=dbus.Interface(obj,PROPS);data=props.GetAll(PLAYER,timeout=.7);found.append((str(name),obj,props,data))
  except dbus.DBusException:continue
 if not found:raise ValueError('Откройте плеер на компьютере')
 return min(found,key=lambda v:(v[3].get('PlaybackStatus')!='Playing','spotify' not in v[0].lower()))
def snapshot(wanted=None):
 try:
  name,obj,props,p=selected(wanted);m=p.get('Metadata',{});url=str(m.get('xesam:url',''));track=str(m.get('mpris:trackid',''))
  try:root=props.GetAll('org.mpris.MediaPlayer2',timeout=.5)
  except dbus.DBusException:root={}
  spotify='spotify' in name.lower() or 'spotify' in url
  video=not spotify and any(v in (name+' '+url).lower() for v in ('vlc','mpv','chromium','chrome','firefox','.mp4','.mkv','.webm','youtube','video'))
  return {'available':True,'playing':p.get('PlaybackStatus')=='Playing','player':name,'player_name':str(root.get('Identity',name.removeprefix(PREFIX))),'spotify':spotify,'kind':'spotify' if spotify else 'video' if video else 'audio','title':str(m.get('xesam:title','Без названия')),'artist':', '.join(map(str,m.get('xesam:artist',[]))),'album':str(m.get('xesam:album','')),'uri':url,'track':track,'length':max(0,int(m.get('mpris:length',0))/1000000),'position':max(0,int(p.get('Position',0))/1000000),'can_seek':bool(p.get('CanSeek',False)),'can_previous':bool(p.get('CanGoPrevious',True)),'can_next':bool(p.get('CanGoNext',True)),'can_play':bool(p.get('CanPlay',True)),'can_pause':bool(p.get('CanPause',True)),'can_control':bool(p.get('CanControl',True)),'can_shuffle':'Shuffle' in p,'can_repeat':'LoopStatus' in p,'can_rate':float(p.get('MaximumRate',1))>float(p.get('MinimumRate',1)),'min_rate':float(p.get('MinimumRate',1)),'max_rate':float(p.get('MaximumRate',1)),'rate':float(p.get('Rate',1)),'can_fullscreen':bool(root.get('CanSetFullscreen',False)),'fullscreen':bool(root.get('Fullscreen',False)),'can_raise':bool(root.get('CanRaise',False)),'shuffle':bool(p.get('Shuffle',False)),'loop':str(p.get('LoopStatus','None'))}
 except (ValueError,dbus.DBusException):return {'available':False}
from desktop_session import ctl,environment
def spotify_shortcut(action,expected):
 clients=json.loads(ctl('-j','clients'));target=next((w for w in clients if str(w.get('class','')).lower()=='spotify'),None)
 if not target:raise ValueError('Для этой команды откройте настольное окно Spotify')
 before=json.loads(ctl('-j','activewindow'));address=target['address'];keys={'like':('alt','shift','b'),'queue':('alt','shift','q'),'liked':('alt','shift','s')}
 if action not in keys:raise ValueError('Неизвестная команда Spotify')
 ctl('dispatch','hl.dsp.focus({ window = '+json.dumps('address:'+address)+' })')
 try:
  for n in range(10):
   active=json.loads(ctl('-j','activewindow'))
   if active.get('address')==address:break
   time.sleep(.025)
  if active.get('address')!=address or str(active.get('class','')).lower()!='spotify':raise ValueError('Не удалось выбрать окно Spotify')
  if expected and snapshot('org.mpris.MediaPlayer2.spotify').get('uri')!=expected:raise ValueError('Трек сменился. Повторите нажатие')
  # Native targeted delivery works with Spotify's XWayland window, independently
  # of the active keyboard layout. No transient virtual keyboard is created.
  key=keys[action][2]
  result=ctl('dispatch','hl.dsp.send_shortcut({ mods = "ALT SHIFT", key = '+json.dumps(key)+', window = '+json.dumps('address:'+address)+' })')
  if result.strip()!='ok':raise ValueError('Spotify не получил сочетание клавиш')
  time.sleep(.15)
 finally:
  try:
   if action=='like' and before.get('address') and before['address']!=address and json.loads(ctl('-j','activewindow')).get('address')==address:ctl('dispatch','hl.dsp.focus({ window = '+json.dumps('address:'+before['address'])+' })')
  except Exception:pass

def command(q):
 action=q.get('action');name,obj,props,p=selected(q.get('player'));api=dbus.Interface(obj,PLAYER);metadata=p.get('Metadata',{})
 if action in ('play-pause','previous','next'):getattr(api,{'play-pause':'PlayPause','previous':'Previous','next':'Next'}[action])(timeout=1)
 elif action in ('seek','seek_delta'):
  if not p.get('CanSeek',False):raise ValueError('Этот плеер не поддерживает перемотку')
  if q.get('track') and str(metadata.get('mpris:trackid',''))!=q['track']:raise ValueError('Трек сменился. Повторите перемотку')
  if action=='seek':
   length=float(metadata.get('mpris:length',0))/1000000;position=max(0,min(length,float(q['value'])));api.SetPosition(dbus.ObjectPath(str(metadata['mpris:trackid'])),dbus.Int64(position*1000000),timeout=1)
  else:api.Seek(dbus.Int64(max(-60,min(60,float(q['value'])))*1000000),timeout=1)
 elif action=='rate':
  value=float(q['value'])
  if not float(p.get('MinimumRate',1))<=value<=float(p.get('MaximumRate',1)):raise ValueError('Эта скорость недоступна в плеере')
  props.Set(PLAYER,'Rate',dbus.Double(value),timeout=1)
 elif action=='fullscreen':
  root=props.GetAll('org.mpris.MediaPlayer2',timeout=.5)
  if not root.get('CanSetFullscreen',False):raise ValueError('Плеер не предоставляет управление полным экраном')
  props.Set('org.mpris.MediaPlayer2','Fullscreen',dbus.Boolean(not root.get('Fullscreen',False)),timeout=1)
 elif action=='raise':
  root=props.GetAll('org.mpris.MediaPlayer2',timeout=.5)
  if not root.get('CanRaise',False):raise ValueError('Плеер не поддерживает переход к окну')
  dbus.Interface(obj,'org.mpris.MediaPlayer2').Raise(timeout=1)
 elif action=='stop':api.Stop(timeout=1)
 elif action=='shuffle':props.Set(PLAYER,'Shuffle',dbus.Boolean(not bool(p.get('Shuffle',False))),timeout=1)
 elif action=='repeat':props.Set(PLAYER,'LoopStatus',dbus.String({'None':'Playlist','Playlist':'Track','Track':'None'}.get(str(p.get('LoopStatus')),'None')),timeout=1)
 elif action in ('like','queue','liked'):
  if 'spotify' not in name.lower():raise ValueError('Эта команда доступна для приложения Spotify')
  spotify_shortcut(action,q.get('uri'))
 else:raise ValueError('Неизвестная команда плеера')
