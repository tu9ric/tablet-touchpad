import pathlib, subprocess, time
adb=str(pathlib.Path(__file__).parent/'platform-tools'/'adb')
def run(*args):
 return subprocess.run([adb,*args],capture_output=True,text=True,timeout=8)
while True:
 try:
  devices=run('devices').stdout.splitlines()[1:]
  for line in devices:
   parts=line.split()
   if len(parts)<2 or parts[1]!='device': continue
   serial=parts[0]
   # USB devices only; do not change other ADB transports.
   details=run('-s',serial,'get-devpath').stdout.strip()
   if not details.startswith('usb:'): continue
   mapping=run('-s',serial,'reverse','--list').stdout
   for port in ('47322','47323'):
    if f'tcp:{port} tcp:{port}' in mapping: continue
    r=run('-s',serial,'reverse',f'tcp:{port}',f'tcp:{port}')
    if r.returncode==0: print('USB touchpad tunnel ready',flush=True)
 except (OSError,subprocess.TimeoutExpired): pass
 time.sleep(4)
