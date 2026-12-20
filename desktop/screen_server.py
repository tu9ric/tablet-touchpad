#!/usr/bin/env python3
"""Authenticated USB H.264 mirror / extended monitor for Hyprland."""
from pairing import read_code
import argparse,pathlib,socket,socketserver,subprocess,json,threading,struct,re,signal,time,os
from desktop_session import environment
NAME='TABLETPAD'
lock=threading.RLock();clients=0;cleanup_timer=None;processes=set()

def ctl(*args):
 r=subprocess.run(['hyprctl',*args],capture_output=True,text=True,timeout=3,env=environment())
 if r.returncode or r.stdout.strip().startswith('error:'):raise RuntimeError(r.stdout.strip() or r.stderr.strip())
 return r.stdout

def monitors():return json.loads(ctl('-j','monitors'))
def map_pen(output):
 for name in ('tablet-pad-pen','tablet-pad-screen-touch'):
  ctl('eval','hl.device({ name = '+json.dumps(name)+', output = '+json.dumps(output)+' })')
def begin(mode):
 global clients,cleanup_timer
 with lock:
  if cleanup_timer:cleanup_timer.cancel();cleanup_timer=None
  screens=monitors();physical=next((m for m in screens if m['name']!=NAME and m.get('focused')),next(m for m in screens if m['name']!=NAME))
  if mode=='extend':
   if not any(m['name']==NAME for m in screens):ctl('output','create','headless',NAME)
   from tablet_layout import tablet_position
   x,y=tablet_position(screens,physical)
   ctl('eval',f'hl.monitor({{ output = "{NAME}", mode = "1920x1080@60", position = "{x}x{y}", scale = 1 }})')
   output=NAME
  else:
   output=physical['name']
   if any(m['name']==NAME for m in screens):ctl('output','remove',NAME)
  map_pen(output);clients+=1
  return output,physical['name']
def end(fallback):
 global clients,cleanup_timer
 with lock:
  clients=max(0,clients-1)
  if clients:return
  def cleanup():
   with lock:
    if clients:return
    try:map_pen(fallback)
    except Exception:pass
    try:
     if any(m['name']==NAME for m in monitors()):ctl('output','remove',NAME)
    except Exception:pass
  cleanup_timer=threading.Timer(3,cleanup);cleanup_timer.daemon=True;cleanup_timer.start()

def watch_layout():
 # Hyprland reloads monitors.lua after Save. Restore only on a config change;
 # don't fight an interactive layout preview or another display tool.
 import fcntl
 from tablet_layout import STATE,tablet_position
 config=pathlib.Path.home()/'.config/hypr/config/monitors.lua'
 previous=None;pending=0
 while True:
  time.sleep(.5)
  try:
   stamp=tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in (STATE,config))
   if stamp!=previous:pending=time.monotonic()+2
   if not pending or time.monotonic()>pending:previous=stamp;pending=0;continue
   with open(pathlib.Path(os.environ.get('XDG_RUNTIME_DIR','/tmp'))/f'monitor-layout-{os.getuid()}.lock','a') as guard:
    try:fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:continue
    previous=stamp
    with lock:
     if not clients or not STATE.exists():continue
     screens=monitors();tablet=next((m for m in screens if m['name']==NAME),None)
     physical=next((m for m in screens if m['name']!=NAME),None)
     if not tablet or not physical:continue
     x,y=tablet_position(screens,physical)
     if (tablet['x'],tablet['y'])!=(x,y):
      ctl('eval',f'hl.monitor({{output="{NAME}",mode="1920x1080@60",position="{x}x{y}",scale=1}})')
  except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):pass

def access_units(stream):
 # AUD-delimited Annex B units. One compressed frame per network message.
 buffer=bytearray();frame=bytearray()
 while True:
  chunk=os.read(stream.fileno(),65536)
  if not chunk:break
  buffer.extend(chunk)
  starts=[m.start() for m in re.finditer(b'\x00\x00\x00\x01|\x00\x00\x01',buffer)]
  for i in range(len(starts)-1):
   nal=bytes(buffer[starts[i]:starts[i+1]]);prefix=4 if nal.startswith(b'\0\0\0\1') else 3
   if len(nal)<=prefix:continue
   if nal[prefix]&31==9 and frame:
    yield bytes(frame);frame.clear()
   frame.extend(nal)
  if starts:del buffer[:starts[-1]]
 if buffer:frame.extend(buffer)
 if frame:yield bytes(frame)

class Handler(socketserver.StreamRequestHandler):
 def handle(self):
  self.request.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1);self.request.settimeout(8)
  proc=None;fallback=None
  try:
   hello=self.rfile.readline(512).decode('ascii').strip().split('|')
   import hmac
   if len(hello)!=3 or hello[0]!='SCREEN' or not hmac.compare_digest(hello[1],self.server.code) or hello[2] not in ('mirror','extend'):
    self.request.sendall(b'ERROR\n');return
   output,fallback=begin(hello[2])
   # 1080p60 baseline, no B frames or encoder lookahead.
   cmd=['wf-recorder','-y','--no-dmabuf','-D','-o',output,'-r','60','-c','libx264','-p','preset=ultrafast','-p','tune=zerolatency','-p','crf=22','-p','x264-params=aud=1:repeat-headers=1:keyint=30:scenecut=0','-b','0','-x','yuv420p','-F','scale=1920:1080','-m','h264','-f','/dev/stdout']
   proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0,env=environment())
   with lock:processes.add(proc)
   self.request.sendall(b'VIDEO|1920|1080|60\n');print('USB screen started:',hello[2],output,flush=True)
   for frame in access_units(proc.stdout):
    if len(frame)>8*1024*1024:raise ValueError('Oversized frame')
    self.request.sendall(struct.pack('!I',len(frame))+frame)
  except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:print('Screen session ended:',e,flush=True)
  finally:
   if proc:
    with lock:processes.discard(proc)
    proc.terminate()
    try:proc.wait(2)
    except subprocess.TimeoutExpired:proc.kill();proc.wait()
   if fallback:end(fallback)
class Server(socketserver.ThreadingTCPServer):allow_reuse_address=True;daemon_threads=True
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--code-file',default=str(pathlib.Path.home()/'.config/tablet-touchpad/code'));args=p.parse_args()
 with Server(('127.0.0.1',47323),Handler) as server:
  server.code=read_code(args.code_file);print('USB video listening on localhost:47323',flush=True)
  threading.Thread(target=watch_layout,daemon=True).start()
  def terminate(signum,frame):raise KeyboardInterrupt()
  signal.signal(signal.SIGTERM,terminate)
  try:server.serve_forever()
  except KeyboardInterrupt:pass
  finally:
   if cleanup_timer:cleanup_timer.cancel()
   for process in list(processes):
    try:process.terminate()
    except OSError:pass
   try:
    physical=next(m for m in monitors() if m['name']!=NAME);map_pen(physical['name'])
    if any(m['name']==NAME for m in monitors()):ctl('output','remove',NAME)
   except Exception:pass
