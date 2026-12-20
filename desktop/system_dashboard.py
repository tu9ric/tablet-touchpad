"""Read-only btop-style telemetry. No process control or network probes."""
from pathlib import Path
import os,platform,socket,shutil,subprocess,time
from desktop_metrics import extra_metrics
_previous=None
_hardware=None

def cpu_ticks():
 result={}
 for line in Path('/proc/stat').read_text().splitlines():
  parts=line.split()
  if parts and parts[0].startswith('cpu'):result[parts[0]]=list(map(int,parts[1:9]))
 return result

def hardware():
 global _hardware
 if _hardware is not None:return _hardware
 model='CPU';gpus=[]
 try:
  for line in Path('/proc/cpuinfo').read_text().splitlines():
   if line.startswith('model name'):model=line.split(':',1)[1].strip();break
 except OSError:pass
 for card in sorted(Path('/sys/class/drm').glob('card[0-9]*')):
  if '-' in card.name:continue
  device=card/'device'
  if not device.exists():continue
  driver=(device/'driver').resolve().name
  name={'i915':'Intel Graphics','xe':'Intel Graphics','amdgpu':'AMD Graphics','nvidia':'NVIDIA GPU'}.get(driver,driver)
  try:
   pci=device.resolve().name;raw=subprocess.check_output(['lspci','-s',pci],text=True,timeout=.4).strip();name=raw.split(': ',1)[-1]
  except (OSError,subprocess.SubprocessError):pass
  gpus.append({'name':name[:120],'driver':driver,'path':str(device)})
 osname=platform.system()
 try:
  for line in Path('/etc/os-release').read_text().splitlines():
   if line.startswith('PRETTY_NAME='):osname=line.split('=',1)[1].strip('"');break
 except OSError:pass
 _hardware={'cpu_name':model,'gpu_devices':gpus,'os':osname,'kernel':platform.release(),'hostname':socket.gethostname()}
 return _hardware

def gpu_metrics(devices):
 result=[]
 for dev in devices:
  path=Path(dev['path']);item={'name':dev['name'],'driver':dev['driver']}
  try:item['power']=(path/'power/runtime_status').read_text().strip()
  except OSError:pass
  for file,key,divide in [('gpu_busy_percent','usage',1),('mem_info_vram_used','used_mb',1048576),('mem_info_vram_total','total_mb',1048576)]:
   try:item[key]=round(int((path/file).read_text())/divide,1)
   except (OSError,ValueError):pass
  result.append(item)
 if any(d['driver']=='nvidia' and d.get('power')!='suspended' for d in result) and shutil.which('nvidia-smi'):
  try:
   lines=subprocess.check_output(['nvidia-smi','--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total','--format=csv,noheader,nounits'],text=True,stderr=subprocess.DEVNULL,timeout=.6).splitlines()
   for item,line in zip([d for d in result if d['driver']=='nvidia'],lines):
    name,usage,temp,used,total=[v.strip() for v in line.split(',')];item.update(name=name,usage=float(usage),temp=float(temp),used_mb=float(used),total_mb=float(total))
  except (OSError,ValueError,subprocess.SubprocessError):pass
 return result

def snapshot():
 global _previous
 now=time.monotonic();ticks=cpu_ticks();cores=max(1,len(ticks)-1);previous=_previous;oldticks=previous['ticks'] if previous else {};dt=max(.01,now-previous['time']) if previous else 1
 core_loads=[]
 for name,values in ticks.items():
  old=oldticks.get(name,values);total=sum(values)-sum(old);idle=values[3]+values[4]-old[3]-old[4];usage=max(0,min(100,100*(1-idle/total))) if total>0 else 0
  if name=='cpu':cpu=round(usage,1)
  else:core_loads.append(round(usage,1))
 memory={line.split(':')[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if len(line.split())>=2}
 ram_total=memory.get('MemTotal',1);ram_used=ram_total-memory.get('MemAvailable',0);swap_total=memory.get('SwapTotal',0);swap_used=swap_total-memory.get('SwapFree',0)
 freq=[]
 try:
  for line in Path('/proc/cpuinfo').read_text().splitlines():
   if line.startswith('cpu MHz'):freq.append(float(line.split(':',1)[1]))
 except (OSError,ValueError):pass
 procs={};processes=[];page=os.sysconf('SC_PAGE_SIZE');total_delta=sum(ticks['cpu'])-sum(oldticks.get('cpu',ticks['cpu']));oldproc=previous['processes'] if previous else {}
 for directory in Path('/proc').iterdir():
  if not directory.name.isdigit():continue
  try:
   raw=(directory/'stat').read_text();end=raw.rfind(')');fields=raw[end+2:].split();name=raw[raw.index('(')+1:end];pid=int(directory.name);used=int(fields[11])+int(fields[12]);rss=max(0,int(fields[21]))*page;procs[pid]=used;delta=max(0,used-oldproc.get(pid,used));load=100*delta*cores/total_delta if total_delta>0 else 0;processes.append({'pid':pid,'name':name[:48],'cpu':round(load,1),'memory_mb':round(rss/1048576,1)})
  except (OSError,ValueError,IndexError):continue
 processes.sort(key=lambda p:(-p['cpu'],-p['memory_mb']))
 networks=[];netcounts={};oldnet=previous['network'] if previous else {}
 for line in Path('/proc/net/dev').read_text().splitlines()[2:]:
  try:
   name,data=line.split(':',1);name=name.strip()
   if name=='lo':continue
   values=data.split();rx,tx=int(values[0]),int(values[8]);netcounts[name]=(rx,tx);old=oldnet.get(name,(rx,tx));networks.append({'name':name,'down':round(max(0,(rx-old[0])/dt)),'up':round(max(0,(tx-old[1])/dt)),'rx_gb':round(rx/1024**3,2),'tx_gb':round(tx/1024**3,2)})
  except (ValueError,IndexError):continue
 disks=[];seen=set()
 for line in Path('/proc/mounts').read_text().splitlines():
  parts=line.split()
  if len(parts)<3 or parts[2] not in ('ext4','btrfs','xfs','vfat','exfat','ntfs3','ntfs','zfs','bcachefs','ext3','ext2'):continue
  mount=parts[1].replace('\\040',' ')
  try:
   key=os.stat(mount).st_dev
   if key in seen:continue
   seen.add(key);usage=shutil.disk_usage(mount);disks.append({'mount':mount,'device':parts[0],'type':parts[2],'used':round(usage.used/usage.total*100,1),'free_gb':round(usage.free/1024**3,1),'total_gb':round(usage.total/1024**3,1)})
  except OSError:pass
 diskcounts={};disk_read=disk_write=0
 try:
  physical={p.name for p in Path('/sys/block').iterdir() if not p.name.startswith(('loop','ram','zram','dm-'))}
  for line in Path('/proc/diskstats').read_text().splitlines():
   v=line.split()
   if len(v)>9 and v[2] in physical:disk_read+=int(v[5])*512;disk_write+=int(v[9])*512
 except (OSError,ValueError):pass
 olddisk=previous.get('disk',(disk_read,disk_write)) if previous else (disk_read,disk_write)
 battery={}
 for path in sorted(Path('/sys/class/power_supply').glob('*'),key=lambda p:not p.name.startswith('BAT')):
  try:
   if (path/'type').read_text().strip()=='Battery' and (path/'capacity').exists():battery={'percent':int((path/'capacity').read_text()),'status':(path/'status').read_text().strip()};break
  except (OSError,ValueError):pass
 info=hardware();extra=extra_metrics()
 result={'cpu':cpu,'cores':core_loads,'threads':cores,'frequency_mhz':round(sum(freq)/len(freq)) if freq else None,'memory':{'total_gb':round(ram_total/1024**3,2),'used_gb':round(ram_used/1024**3,2),'percent':round(ram_used/ram_total*100,1),'swap_total_gb':round(swap_total/1024**3,2),'swap_used_gb':round(swap_used/1024**3,2)},'process_count':len(processes),'processes':processes[:10],'network':networks[:5],'disks':disks[:8],'temperatures':extra['temperatures'],'gpu':gpu_metrics(info['gpu_devices']),'load':list(os.getloadavg()),'uptime':round(float(Path('/proc/uptime').read_text().split()[0])),'sampled':previous is not None,'battery':battery,'disk_io':{'read':max(0,round((disk_read-olddisk[0])/dt)),'write':max(0,round((disk_write-olddisk[1])/dt))}}
 result.update({k:v for k,v in info.items() if k!='gpu_devices'});_previous={'time':now,'ticks':ticks,'processes':procs,'network':netcounts,'disk':(disk_read,disk_write)};return result
