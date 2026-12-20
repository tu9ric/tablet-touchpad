"""Hyprland workspace previews without activating or moving any workspace."""
from pathlib import Path
import subprocess,json,time,base64,io,re
from PIL import Image,ImageDraw
HELPER=Path(__file__).with_name('workspace-capture')
_CACHE={}
from desktop_session import ctl,environment
def overview():
 workspaces=json.loads(ctl('-j','workspaces'));monitors=json.loads(ctl('-j','monitors'));clients=json.loads(ctl('-j','clients'));active=json.loads(ctl('-j','activeworkspace'))
 monitors={m['name']:m for m in monitors};items=[]
 for w in sorted(workspaces,key=lambda w:(w['id'],w['name'])):
  if w.get('type')=='special' or w['name'].startswith('special:'):continue
  m=monitors.get(w.get('monitor'),{});width=m.get('width',1920);height=m.get('height',1080)
  if m.get('transform',0)%2:width,height=height,width
  scale=m.get('scale',1);wins=[]
  for c in clients:
   if c.get('workspace',{}).get('id')!=w['id'] or not c.get('mapped',True):continue
   wins.append({'title':str(c.get('title',''))[:100],'app':str(c.get('class',''))[:80],'x':round(c.get('at',[0,0])[0]-m.get('x',0)),'y':round(c.get('at',[0,0])[1]-m.get('y',0)),'w':c.get('size',[100,100])[0],'h':c.get('size',[100,100])[1]})
  items.append({'id':w['id'],'name':w['name'],'monitor':w.get('monitor',''),'width':round(width/scale),'height':round(height/scale),'windows':wins,'active':w['id']==active['id']})
 return {'items':items,'active':active['id'],'generated':int(time.time()*1000)}
def select(ident):
 items=overview()['items'];item=next((w for w in items if w['id']==int(ident)),None)
 if not item:raise ValueError('Этот рабочий стол больше не существует')
 target=str(item['id']) if item['name']==str(item['id']) else 'name:'+item['name']
 ctl('dispatch','hl.dsp.focus({ workspace = '+json.dumps(target)+' })')
 result=overview()
 for attempt in range(8):
  if result['active']==item['id']:break
  time.sleep(.015);result=overview()
 return result
def layout_image(w):
 image=Image.new('RGB',(480,270),'#130d07');draw=ImageDraw.Draw(image);sx=480/max(1,w['width']);sy=270/max(1,w['height'])
 for win in w['windows']:
  x,y=win['x']*sx,win['y']*sy;right,bottom=x+win['w']*sx,y+win['h']*sy;draw.rounded_rectangle((x,y,max(x+2,right),max(y+2,bottom)),radius=4,fill='#302921',outline='#f6bc70',width=2);draw.text((x+5,y+5),win['app'][:24],fill='#ede0d4')
 return image
def snapshot(ident):
 data=overview();w=next((w for w in data['items'] if w['id']==int(ident)),None)
 if not w:raise ValueError('Этот рабочий стол больше не существует')
 key=(w['id'],w['name']);now=time.monotonic();cached=_CACHE.get(key)
 if cached and now-cached[0]<2:return cached[1].copy()
 mode='capture'
 try:
  raw=subprocess.check_output([str(HELPER),w['name']],stderr=subprocess.DEVNULL,timeout=3.3,env=environment())
  if len(raw)>200*1024*1024:raise ValueError('Frame too large')
  image=Image.open(io.BytesIO(raw)).convert('RGB');match=re.search(rb'# transform (\d+)',raw[:100]);transform=int(match[1]) if match else 0
  transforms={1:Image.Transpose.ROTATE_270,2:Image.Transpose.ROTATE_180,3:Image.Transpose.ROTATE_90,4:Image.Transpose.FLIP_LEFT_RIGHT,5:Image.Transpose.TRANSPOSE,6:Image.Transpose.FLIP_TOP_BOTTOM,7:Image.Transpose.TRANSVERSE}
  if transform in transforms:image=image.transpose(transforms[transform])
 except (OSError,ValueError,subprocess.SubprocessError):image=layout_image(w);mode='layout'
 output=io.BytesIO()
 for size,quality in [((480,270),52),((360,203),35),((320,180),25),((240,135),18),((192,108),10)]:
  image.thumbnail(size,Image.Resampling.LANCZOS);output=io.BytesIO();image.save(output,format='WEBP',quality=quality,method=3)
  if len(output.getvalue())<=12000:break
 result={'id':w['id'],'name':w['name'],'image':base64.b64encode(output.getvalue()).decode(),'mode':mode,'captured':int(time.time()*1000),'width':image.width,'height':image.height};_CACHE[key]=(now,result)
 for old in list(_CACHE):
  if old not in {(x['id'],x['name']) for x in data['items']}:_CACHE.pop(old,None)
 return result.copy()
