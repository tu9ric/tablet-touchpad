"""Persist a headless tablet relative to a physical output, without creating it at login."""
import json,os,tempfile
from pathlib import Path
STATE=Path.home()/'.config/tablet-touchpad/screen-layout.json'
def logical_size(m):
 w,h=m['width'],m['height']
 if m.get('transform',0)%2:w,h=h,w
 return [round(w/m['scale']),round(h/m['scale'])]
def atomic(data):
 STATE.parent.mkdir(parents=True,exist_ok=True)
 fd,tmp=tempfile.mkstemp(prefix='.layout-',dir=STATE.parent)
 try:
  with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
  os.replace(tmp,STATE)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def save_layout(ms,positions,commit):
 tablet=next((m for m in ms if m['name']=='TABLETPAD'),None)
 if not tablet:commit();return
 anchor=next(m for m in ms if m['name']!='TABLETPAD')
 ax,ay=positions[anchor['name']];x,y=positions['TABLETPAD']
 data=dict(anchor=anchor['name'],description=anchor.get('description',''),size=logical_size(anchor),offset=[x-ax,y-ay])
 previous=STATE.read_bytes() if STATE.exists() else None
 atomic(json.dumps(data).encode())
 try:commit()
 except Exception:
  if previous is None:STATE.unlink(missing_ok=True)
  else:atomic(previous)
  raise
def tablet_position(screens,fallback):
 try:
  saved=json.loads(STATE.read_text())
  a=next(m for m in screens if m['name']==saved['anchor'] or (saved.get('description') and m.get('description')==saved['description']))
  if logical_size(a)!=saved['size']:raise ValueError('geometry changed')
  dx,dy=saved['offset']
  if not isinstance(dx,int) or not isinstance(dy,int) or max(abs(dx),abs(dy))>30000:raise ValueError('position')
  return a['x']+dx,a['y']+dy
 except (OSError,ValueError,KeyError,StopIteration,TypeError):
  return fallback['x']+logical_size(fallback)[0],fallback['y']
