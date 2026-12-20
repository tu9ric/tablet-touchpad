package org.example.tabletpad;
import java.util.*;
/** Scenario layouts. The main task has a broad tile; supporting controls sit beside it. */
public final class PageTemplateLayouts {
 public static final String[] KINDS={"media","btop","workspaces","focus","documents","music_work","calls","drawing","laptop","applications","macros"};
 public static final String[] NAMES={"Медиацентр","Btop · система","Рабочие столы Linux","Фокус и учёба","Текст и документы","Музыка за работой","Звонки и встречи","Рисование","Ноутбук и питание","Приложения","Макросы"};
 public static final String[] DETAILS={"Крупное управление Spotify или видео на всю страницу","CPU, память, процессы, диски и сеть на всю страницу","Реальные превью и переход между существующими столами","Помодоро, заметка, часы и основные сочетания клавиш","Большая заметка, горячие клавиши, калькулятор, окна и часы","Музыка рядом с громкостью и часами","Микрофон, наушники, громкость, заметка и время","Крупные команды отмены, повтора и сохранения рядом с заметкой и окнами","Состояние системы, заряд, яркость, питание и температуры","По умолчанию — частые приложения. Можно закрепить другие и открывать их нажатием","Готовые и собственные последовательности действий"};
 public static final class Slot {public final String type;public final int x,y,w,h;Slot(String type,int x,int y,int w,int h){this.type=type;this.x=x;this.y=y;this.w=w;this.h=h;}}
 public static boolean known(String kind){return Arrays.asList(KINDS).contains(kind);}
 public static List<Slot> layout(String kind,int columns,int rows){
  columns=Math.max(2,columns);rows=Math.max(1,rows);ArrayList<Slot> slots=new ArrayList<>();String[] types;
  if(kind.equals("macros"))types=new String[]{"macros"};
  else if(kind.equals("applications"))types=new String[]{"app_launcher"};
  else if(kind.equals("btop"))types=new String[]{"system_dashboard"};
  else if(kind.equals("workspaces"))types=new String[]{"workspace_preview"};
  else if(kind.equals("media"))types=new String[]{"media"};
  else if(kind.equals("focus"))types=new String[]{"pomodoro","notes","clock","shortcuts"};
  else if(kind.equals("documents"))types=new String[]{"notes","shortcuts","calculator","window_control","clock"};
  else if(kind.equals("music_work"))types=new String[]{"media","volume","clock"};
  else if(kind.equals("calls"))types=new String[]{"microphone","audio_output","volume","notes","clock"};
  else if(kind.equals("drawing"))types=new String[]{"drawing_tools","notes","window_control","brightness"};
  else if(kind.equals("laptop"))types=new String[]{"system","battery","brightness","power_profile","temperatures"};
  else throw new IllegalArgumentException("Unknown template");
  int count=Math.min(types.length,columns*rows);
  if(count==1){slots.add(new Slot(types[0],0,0,columns,rows));return slots;}
  if(columns>=4&&rows>=2){int main=kind.equals("music_work")?Math.max(2,columns*2/3):columns/2;main=Math.min(columns-1,main);slots.add(new Slot(types[0],0,0,main,rows));partition(slots,types,1,count,main,0,columns-main,rows);}
  else if(rows>=3){int main=Math.max(1,rows/2);while(columns*(rows-main)<count-1)main--;slots.add(new Slot(types[0],0,0,columns,main));partition(slots,types,1,count,0,main,columns,rows-main);}
  else partition(slots,types,0,count,0,0,columns,rows);
  return slots;
 }
 private static void partition(List<Slot> slots,String[] types,int from,int end,int x,int y,int width,int height){int count=end-from;if(count==0)return;if(count==1){slots.add(new Slot(types[from],x,y,width,height));return;}
  boolean horizontal=width>1&&(height==1||width*1.6f>=height);int available=horizontal?width:height,other=horizontal?height:width;int first=count/2;int split=Math.max(1,Math.min(available-1,horizontal&&count==2&&types[from].equals("clock")?available/2:Math.round(available*first/(float)count)));while(split*other<first)split++;while((available-split)*other<count-first)split--;if(horizontal){partition(slots,types,from,from+first,x,y,split,height);partition(slots,types,from+first,end,x+split,y,width-split,height);}else{partition(slots,types,from,from+first,x,y,width,split);partition(slots,types,from+first,end,x,y+split,width,height-split);}}
}
