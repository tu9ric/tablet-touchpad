"""Resolve the live compositor even when user services predate graphical login."""
import os,json,subprocess,time
from pathlib import Path
_cached=None
_checked=0.
def environment():
 global _cached,_checked
 now=time.monotonic();base=os.environ.copy();runtime=Path(base.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))
 if _cached and now-_checked<2 and (runtime/'hypr'/_cached['instance']/'.socket.sock').exists():
  base.update(HYPRLAND_INSTANCE_SIGNATURE=_cached['instance'],WAYLAND_DISPLAY=_cached['wl_socket']);return base
 try:
  instances=json.loads(subprocess.check_output(['hyprctl','-j','instances'],text=True,stderr=subprocess.DEVNULL,timeout=1))
  instances=[v for v in instances if v.get('instance') and v.get('wl_socket') and (runtime/'hypr'/v['instance']/'.socket.sock').exists()]
  preferred=base.get('HYPRLAND_INSTANCE_SIGNATURE')
  chosen=next((v for v in instances if v['instance']==preferred),None)
  if chosen is None and len(instances)==1:chosen=instances[0]
  if chosen:
   _cached=chosen;_checked=now;base.update(HYPRLAND_INSTANCE_SIGNATURE=chosen['instance'],WAYLAND_DISPLAY=chosen['wl_socket'])
 except (OSError,ValueError,subprocess.SubprocessError):pass
 return base

def ctl(*args,timeout=2):
 try:return subprocess.check_output(['hyprctl',*args],env=environment(),text=True,stderr=subprocess.DEVNULL,timeout=timeout).strip()
 except (OSError,subprocess.SubprocessError) as error:raise ValueError('Графическая сессия Linux ещё не готова. Повторите через несколько секунд') from error
