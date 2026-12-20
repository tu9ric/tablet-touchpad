"""Bounded motion queue, 120 Hz interpolation and gesture isolation."""
import collections,math,threading,time,subprocess,json
from concurrent.futures import ThreadPoolExecutor

class InputEngine:
    def __init__(self,mouse,native,pen,gestures,touchscreen=None):
        self.mouse=mouse;self.native=native;self.pen=pen;self.gestures=gestures;self.touchscreen=touchscreen;self.touch_active=False
        self.queue=collections.deque();self.condition=threading.Condition();self.running=True
        self.current={};self.target=None;self.blocked=False;self.multi=None;self.mask=31;self.bindings={}
        self.worker=ThreadPoolExecutor(max_workers=1);self.desktop=None
        self.last_seen=time.monotonic();self.frames=0;self.pen_state=None;self.pen_active=False;self.low_latency=True;self.mon_points={};self.mon_max=0;self.mon_start=0;self.mon_origin={};self.mon_drag=False;self.mon_tap_points=None;self.mon_tap_deadline=0
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def enqueue(self,kind,value,motion=False):
        with self.condition:
            if motion and self.queue and self.queue[-1][0]==kind and self.queue[-1][2]:self.queue[-1]=(kind,value,True)
            else:self.queue.append((kind,value,motion))
            self.condition.notify()
    def touch(self,a,i,p):self.enqueue('touch',(a,i,p),a==2)
    def command(self,k,value):
        if k=='H':self.last_seen=time.monotonic()
        elif k=='L':self.low_latency=value=='1'
        elif k=='O':
            self.gestures.inertia_until=0;self.gestures.inverted=value=='1'
        elif k=='V':
            import base64
            from automation import valid_action
            data=json.loads(base64.b64decode(value,validate=True))
            allowed={str(n)+'_'+d for n in (3,4) for d in ('left','right','up','down')}|{'4_tap'}
            if not isinstance(data,dict) or set(data)-allowed:raise ValueError('Invalid gesture mapping')
            bindings={key:valid_action(action) for key,action in data.items()}
            if any(action=='native' and not key.endswith(('left','right')) for key,action in bindings.items()):raise ValueError('Native gesture must be horizontal')
            self.bindings=bindings
        elif k=='G':self.mask=int(value)&31
        elif k=='T':
            self.gestures.inertia_until=0;self.worker.submit(self.mouse.text,value)
        elif k=='K':
            self.gestures.inertia_until=0;self.worker.submit(self.mouse.special,value)
        elif k=='P':
            v=tuple(map(int,value.split(',')))
            if len(v)!=9:raise ValueError('Invalid pen frame')
            state=v[5:];motion=state==self.pen_state;self.pen_state=state
            self.enqueue('pen',v,motion)
        elif k in ('A','B'):
            v=list(map(int,value.split(',')));action,index,count=v[:3]
            if not 0<=count<=10 or len(v)!=3+count*3:raise ValueError('Invalid touchscreen frame')
            points={v[i]:(v[i+1],v[i+2]) for i in range(3,len(v),3)}
            self.enqueue('monitor_touch' if k=='B' else 'screen_touch',(action,index,points),action==2)
        elif k=='R':self.enqueue('reset',None)
    def reset(self):
        self.gestures.update(3,0,{})
        if self.native:self.native.update(3,0,{})
        if self.pen:self.pen.reset()
        if self.touchscreen:self.touchscreen.reset()
        self.touch_active=False
        self.mon_points={};self.mon_origin={};self.mon_max=0;self.mon_drag=False;self.mon_tap_points=None;self.mon_tap_deadline=0
        self.target=None;self.current={};self.multi=None;self.blocked=False;self.pen_active=False
    def monitor_hold(self,now):
        if self.mon_tap_points is not None and now>=self.mon_tap_deadline:
            if self.touchscreen:self.touchscreen.update(1,0,self.mon_tap_points)
            self.mon_tap_points=None;self.touch_active=False
        if self.mon_max==1 and self.mon_points and not self.mon_drag and now-self.mon_start>.15:
            if self.pen:self.pen.reset()
            if self.touchscreen:self.touchscreen.update(0,0,self.mon_origin)
            self.mon_drag=True;self.touch_active=True
    def monitor_update(self,a,index,points):
        now=time.monotonic()
        if a==0:
            self.reset();self.mon_start=now;self.mon_origin=points.copy();self.mon_points=points.copy()
        self.mon_max=max(self.mon_max,len(points))
        if a==3:self.reset();return
        if self.mon_max>=3:
            if self.mon_drag and self.touchscreen:self.touchscreen.reset();self.mon_drag=False
            if self.pen:self.pen.reset()
            self.multi_update(a,index,points)
        elif self.mon_max==2:
            if self.mon_drag and self.touchscreen:self.touchscreen.reset();self.mon_drag=False
            if self.pen:self.pen.reset()
            scaled={pid:(x/6,y/6) for pid,(x,y) in points.items()}
            if len(points)==2 and self.gestures.max_fingers<2:
                self.gestures.update(3,0,{})
                first={next(iter(scaled)):next(iter(scaled.values()))};self.gestures.update(0,0,first);self.gestures.update(5,1,scaled)
            elif a==2 and len(points)==2:self.gestures.update(2,index,scaled)
            elif a in (1,6):self.gestures.update(a,index,scaled)
        else:
            if not points:return
            x,y=next(iter(points.values()))
            ox,oy=next(iter(self.mon_origin.values()),(x,y))
            if a==2 and not self.mon_drag and max(abs(x-ox),abs(y-oy))>110:
                if self.pen:self.pen.reset()
                if self.touchscreen:self.touchscreen.update(0,0,self.mon_origin)
                self.mon_drag=True;self.touch_active=True
            if self.mon_drag:
                if self.touchscreen:self.touchscreen.update(a,index,points)
            elif a==1:
                if self.touchscreen:
                    self.touchscreen.update(0,0,points);self.mon_tap_points=points.copy();self.mon_tap_deadline=now+.012;self.touch_active=True
                if self.pen:self.pen.reset()
            elif self.pen:self.pen.update((int(x),int(y),0,0,0,1,0,0,0))
        self.mon_points=points.copy()
        if a==6 and index<len(self.mon_points):self.mon_points.pop(list(self.mon_points)[index])
        if a in (1,3):
            self.mon_points={};self.mon_max=0;self.mon_drag=False;self.touch_active=self.mon_tap_points is not None
    def binding(self,key,default):return getattr(self,'bindings',{}).get(key,default)
    def configured_action(self,name):
        def perform():
            try:
                from automation import perform
                perform(name)
            except Exception as error:print('Gesture action failed:',error,flush=True)
        self.worker.submit(perform)
    def action(self,name):
        def perform():
            if name=='ESC':self.mouse.special('ESC')
            elif name=='PLAY':self.mouse.shortcut((164,))
            elif name=='FULLSCREEN':self.mouse.shortcut((125,87))
            elif name=='NEXT':
                if self.native:subprocess.run(['hyprctl','dispatch','hl.dsp.window.cycle_next()'],capture_output=True,timeout=2)
                else:self.mouse.shortcut((56,15))
            elif name=='DESKTOP':
                if self.native:
                    active=json.loads(subprocess.check_output(['hyprctl','-j','activeworkspace'],timeout=2))
                    if active['name']=='tablet-desktop':dest=self.desktop or '1'
                    else:self.desktop=active['name'];dest='name:tablet-desktop'
                    subprocess.run(['hyprctl','dispatch','hl.dsp.focus({ workspace = '+json.dumps(dest)+' })'],capture_output=True,timeout=2)
                else:self.mouse.shortcut((125,32))
        self.worker.submit(perform)
    def multi_update(self,a,index,points):
        now=time.monotonic()
        if a==0:
            if self.native:self.native.update(3,0,{})
            self.multi=None;self.blocked=False
        if len(points)>=3 and not self.blocked:
            self.gestures.update(3,0,{})
            self.mouse.button(0,False);self.blocked=True
        if self.blocked:
            if len(points)>=3:
                center=(sum(p[0] for p in points.values())/len(points),sum(p[1] for p in points.values())/len(points))
                if self.multi is None or (len(points)>self.multi['n'] and not self.multi['axis']):
                    self.multi={'n':len(points),'origin':center,'last':center,'points':points.copy(),'time':now,'axis':None,'native':False,'done':False}
                m=self.multi
                if m and not m['done'] and m['n'] in (3,4):
                    m['last']=center;dx=center[0]-m['origin'][0];dy=center[1]-m['origin'][1]
                    if m['axis'] is None and max(abs(dx),abs(dy))>300 and now-m['time']>(.010 if self.low_latency else .045):
                        m['axis']='x' if abs(dx)>abs(dy)*1.25 else ('y' if abs(dy)>abs(dx)*1.25 else None)
                    if m['axis']=='x' and self.binding(str(m['n'])+('_left' if dx<0 else '_right'),'native')=='native' and self.native and len(points)==m['n']:
                        if not m['native']:
                            self.native.update(5,0,m['points']);m['native']=True
                        self.native.update(2,0,points)
                    if a in (1,6):
                        if m['native'] and self.native:self.native.update(1,0,points)
                        if m['axis']=='x':
                            command=self.binding(str(m['n'])+('_left' if dx<0 else '_right'),'native')
                            if command=='native' and not self.native:self.mouse.swipe(m['n'],dx,dy)
                            elif command not in ('native','off') and abs(dx)>1000:self.configured_action(command)
                        m['done']=True
                        if m['axis']=='y' and abs(dy)>1000:
                            option=(0 if dy<0 else 1) if m['n']==3 else (2 if dy<0 else 3)
                            key=str(m['n'])+('_up' if dy<0 else '_down')
                            command=self.binding(key,None)
                            if command is not None:self.configured_action(command)
                            elif self.mask&(1<<option):self.action(('FULLSCREEN','ESC','NEXT','DESKTOP')[option])
                        elif m['n']==4 and not m['axis'] and now-m['time']<.35 and max(abs(dx),abs(dy))<180:
                            command=self.binding('4_tap',None)
                            if command is not None:self.configured_action(command)
                            elif self.mask&16:self.action('PLAY')
            if a in (1,3):
                if self.native:self.native.update(3,0,{})
                self.multi=None;self.blocked=False;self.gestures.update(3,0,{})
            return
        self.gestures.update(a,index,points)
    def flush(self):
        if self.target is not None:
            self.current=self.target.copy();self.multi_update(2,0,self.current);self.target=None
    def run(self):
        next_tick=time.monotonic()
        while self.running:
            with self.condition:
                if not self.queue:self.condition.wait(max(0,next_tick-time.monotonic()))
                events=list(self.queue);self.queue.clear()
            for kind,value,motion in events:
                self.last_seen=time.monotonic()
                if kind=='reset':self.reset()
                elif kind=='monitor_touch':self.monitor_update(*value)
                elif kind=='screen_touch':
                    if self.touchscreen:self.touchscreen.update(*value)
                    self.touch_active=value[0] not in (1,3)
                elif kind=='pen':
                    self.flush()
                    if self.pen:self.pen.update(value);self.pen_active=bool(value[5])
                else:
                    a,i,points=value
                    if a==2:
                        if self.low_latency:
                            self.current=points.copy();self.target=None;self.multi_update(2,0,points);self.frames+=1
                        else:
                            if self.current.keys()!=points.keys():self.current=points.copy()
                            self.target=points.copy()
                    else:
                        self.flush();self.multi_update(a,i,points)
                        self.current=points.copy() if a not in (1,3) else {};self.target=None
            now=time.monotonic()
            if now>=next_tick:
                self.monitor_hold(now)
                self.gestures.tick(now)
                if self.target:
                    self.current={pid:(self.current.get(pid,p)[0]+(p[0]-self.current.get(pid,p)[0])*.65,self.current.get(pid,p)[1]+(p[1]-self.current.get(pid,p)[1])*.65) for pid,p in self.target.items()}
                    self.multi_update(2,0,self.current);self.frames+=1
                    if all(abs(self.target[i][0]-p[0])<.08 and abs(self.target[i][1]-p[1])<.08 for i,p in self.current.items()):self.target=None
                if now-self.last_seen>2 and (self.current or self.multi or self.pen_active or self.touch_active or self.mon_points):self.reset()
                next_tick=now+1/120
    def close(self):
        self.running=False
        with self.condition:self.condition.notify()
        self.thread.join(1);self.reset();self.worker.shutdown(wait=False)
