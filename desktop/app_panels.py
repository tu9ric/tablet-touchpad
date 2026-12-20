"""Per-panel pinned/hidden desktop entries, shared by USB and Bluetooth."""
from pathlib import Path
import fcntl,json,os,re
from app_usage import ranking
FILE=Path.home()/'.config/tablet-touchpad/app-panels.json'
def panel_id(value):
 value=str(value or 'default')
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',value):raise ValueError('Некорректная панель приложений')
 return value

def load():
 try:return json.loads(FILE.read_text())
 except (OSError,ValueError):return {}

def selected(apps,ident):
 config=load().get(panel_id(ident),{});by_id={a.get_id():a for a in apps};pinned=[i for i in config.get('pinned',[]) if i in by_id];hidden=set(config.get('hidden',[]));frequent,basis=ranking(apps);ids=pinned+[a.get_id() for a in frequent if a.get_id() not in pinned and a.get_id() not in hidden]
 return ids,pinned,hidden,basis,by_id

def catalog(apps,ident,query='',offset=0,limit=12):
 ids,pinned,hidden,basis,by_id=selected(apps,ident);found=[i for i in ids if str(query).casefold() in by_id[i].get_display_name().casefold()];offset=max(0,int(offset));limit=max(1,min(12,int(limit)))
 return {'apps':[{'id':i,'name':by_id[i].get_display_name(),'pinned':i in pinned} for i in found[offset:offset+limit]],'more':len(found)>offset+limit,'offset':offset,'basis':basis,'total':len(found)}

def state(apps,ident):
 ids,pinned,hidden,basis,by_id=selected(apps,ident)
 return {'panel':panel_id(ident),'apps':[{'id':i,'name':by_id[i].get_display_name(),'pinned':i in pinned} for i in ids],'hidden':[{'id':i,'name':by_id[i].get_display_name()} for i in hidden if i in by_id]}

def command(apps,q):
 ident=panel_id(q.get('panel'));action=q.get('action','state');valid={a.get_id() for a in apps};target=str(q.get('app',''))
 if action=='state':return state(apps,ident)
 if action not in ('pin','unpin','hide','restore','move','reset_hidden'):raise ValueError('Неизвестное изменение панели')
 if action!='reset_hidden' and target not in valid:raise ValueError('Это приложение больше не установлено')
 FILE.parent.mkdir(parents=True,exist_ok=True)
 with FILE.with_suffix('.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX);all_panels=load();config=all_panels.setdefault(ident,{'pinned':[],'hidden':[]});pinned=config.setdefault('pinned',[]);hidden=config.setdefault('hidden',[])
  if action in ('pin','restore'):
   if target not in pinned:
    if len(pinned)>=40:raise ValueError('На панели уже закреплено 40 приложений')
    pinned.append(target)
   if target in hidden:hidden.remove(target)
  elif action=='unpin':
   if target in pinned:pinned.remove(target)
  elif action=='hide':
   if target in pinned:pinned.remove(target)
   if target not in hidden:hidden.append(target)
  elif action=='move':
   if target not in pinned:raise ValueError('Сначала закрепите приложение')
   old=pinned.index(target);item=pinned.pop(old);pinned.insert(max(0,min(len(pinned),old+int(q.get('direction',0)))),item)
  elif action=='reset_hidden':hidden.clear()
  temporary=FILE.with_suffix('.tmp');temporary.write_text(json.dumps(all_panels));os.replace(temporary,FILE)
 return state(apps,ident)
