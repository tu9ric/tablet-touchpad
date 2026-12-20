import org.example.tabletpad.PomodoroModel;
import java.util.*;
public class PomodoroCheck {
 static int checks;static final long WALL=1797030000000L,ELAPSED=100000;
 static void ok(boolean value,String name){checks++;if(!value)throw new AssertionError(name);}
 static PomodoroModel timer(){return new PomodoroModel();}
 static void finish(PomodoroModel m){m.start(WALL,ELAPSED,"boot");m.advance(WALL+m.total,ELAPSED+m.total,"boot");}
 public static void main(String[] args){TimeZone.setDefault(TimeZone.getTimeZone("UTC"));
  PomodoroModel m=timer();m.start(WALL,ELAPSED,"a");ok(m.running,"start");ok(m.left(WALL+1234,ELAPSED+1234,"a")==1500000-1234,"millisecond remaining");m.pause(WALL+1234,ELAPSED+1234,"a");ok(!m.running&&m.remaining==1498766,"precise pause");m.start(WALL+99999,ELAPSED+99999,"a");ok(m.left(WALL+100000,ELAPSED+100000,"a")==1498765,"resume excludes paused time");
  m=timer();m.start(WALL,ELAPSED,"a");ok(m.left(WALL+3600000,ELAPSED+1000,"a")==1499000,"wall clock forward does not shorten timer");ok(m.left(WALL-3600000,ELAPSED+1000,"a")==1499000,"wall clock back does not extend timer");ok(m.left(WALL+1000,1,"newboot")==1499000,"reboot uses persisted wall deadline");
  m=timer();finish(m);ok(m.phase==PomodoroModel.SHORT_BREAK&&!m.running,"manual next stage default");ok(m.cycle==1&&m.today(WALL).sessions==1,"one completed work session");ok(m.today(WALL).millis==1500000,"completed focus time");ok(m.advance(WALL+99999999,ELAPSED+99999999,"boot")==null&&m.today(WALL).sessions==1,"duplicate completion never counts twice");
  m=timer();for(int i=1;i<=4;i++){finish(m);ok(m.phase==(i==4?PomodoroModel.LONG_BREAK:PomodoroModel.SHORT_BREAK),"correct break after work "+i);if(i<4)finish(m);}ok(m.cycle==4&&m.today(WALL).sessions==4,"full cycle");finish(m);ok(m.phase==PomodoroModel.WORK&&m.cycle==0,"long break resets cycle");ok(m.today(WALL).sessions==4,"breaks not credited as work");
  m=timer();m.skip();ok(m.phase==PomodoroModel.SHORT_BREAK&&m.today(WALL).sessions==0,"skipped work not credited");m.skip();ok(m.phase==PomodoroModel.WORK&&m.cycle==0,"skip short break");m.cycle=3;m.select(PomodoroModel.LONG_BREAK);m.skip();ok(m.cycle==0&&m.phase==0,"skip long break starts a new cycle");
  m=timer();m.autoBreak=true;m.autoWork=true;finish(m);ok(m.running&&m.phase==1,"auto break starts");long due=m.endWall;long dueElapsed=m.endElapsed;m.advance(due,dueElapsed,"boot");ok(m.running&&m.phase==0,"auto work starts");ok(m.today(WALL).sessions==1,"auto break not work credit");
  m=timer();m.autoBreak=true;m.start(WALL,ELAPSED,"boot");m.advance(WALL+86400000,ELAPSED+86400000,"boot");ok(m.history.values().iterator().next().sessions==1,"late alarm counts only one actual stage");ok(m.endWall==WALL+86400000+300000,"late auto starts at delivery, no phantom sessions");
  m=timer();m.extend(WALL,ELAPSED,"x");ok(!m.running&&m.remaining==1800000&&m.total==1800000,"extend paused stage");m.start(WALL,ELAPSED,"x");m.extend(WALL+1000,ELAPSED+1000,"x");ok(m.running&&m.left(WALL+1000,ELAPSED+1000,"x")==2099000,"extend running stage");m.reset();ok(!m.running&&m.remaining==1500000,"reset current duration");
  m=timer();m.total=m.remaining=21600000;m.extend(WALL,ELAPSED,"x");ok(m.total==21600000&&m.remaining==21600000,"extension cap");m.workMinutes=-5;m.shortMinutes=999;m.longMinutes=0;m.goal=999;m.rounds=0;m.normalize();ok(m.workMinutes==1&&m.shortMinutes==60&&m.longMinutes==1&&m.goal==24&&m.rounds==2,"configuration bounds");
  m=timer();long end=new GregorianCalendar(2026,Calendar.DECEMBER,13,0,0,0).getTimeInMillis();m.start(end-m.total,ELAPSED,"boot");m.advance(end+60000,ELAPSED+m.total+60000,"boot");ok(m.today(end).sessions==1&&m.today(end-1).sessions==0,"credit date is completion deadline, not start");
  m=timer();m.start(WALL,ELAPSED,"boot");long gen=m.generation;m.pause(WALL+10,ELAPSED+10,"boot");ok(m.generation>gen,"pause invalidates old alarms");m.reset();ok(m.generation>gen+1,"reset invalidates old alarms");
  m=timer();m.workMinutes=50;m.shortMinutes=10;m.longMinutes=20;m.reset();ok(m.total==3000000,"custom work duration");m.select(1);ok(m.total==600000,"custom short duration");m.select(2);ok(m.total==1200000,"custom long duration");
  System.out.println("Pomodoro state machine: "+checks+" checks passed");
 }
}
