"""Local read-only telemetry; no network probes."""
from pathlib import Path
import time,shutil
_LAST=None

def extra_metrics():
 global _LAST
 result={'temperatures':[],'storage':[]};now=time.monotonic();rx=tx=0
 try:
  for line in Path('/proc/net/dev').read_text().splitlines()[2:]:
   name,data=line.split(':',1)
   if name.strip()=='lo':continue
   values=data.split();rx+=int(values[0]);tx+=int(values[8])
  if _LAST:
   dt=max(.1,now-_LAST[0]);result['network']={'down':max(0,(rx-_LAST[1])/dt),'up':max(0,(tx-_LAST[2])/dt)}
  else:result['network']={'down':0,'up':0}
  _LAST=(now,rx,tx)
 except (OSError,ValueError):pass
 for root in Path('/sys/class/hwmon').glob('*'):
  try:name=(root/'name').read_text().strip()
  except OSError:continue
  for file in sorted(root.glob('temp*_input')):
   try:
    temp=int(file.read_text())/1000;label=file.with_name(file.name.replace('_input','_label'));title=label.read_text().strip() if label.exists() else name
    if -20<temp<140:result['temperatures'].append({'name':title[:30],'value':round(temp,1)})
   except (OSError,ValueError):pass
 result['temperatures']=result['temperatures'][:12]
 for mount in ('/',str(Path.home())):
  try:
   usage=shutil.disk_usage(mount);result['storage'].append({'name':'Система' if mount=='/' else 'Домашняя папка','used':round(usage.used/usage.total*100),'free':round(usage.free/1024**3,1),'total':round(usage.total/1024**3,1)})
  except OSError:pass
 return result
