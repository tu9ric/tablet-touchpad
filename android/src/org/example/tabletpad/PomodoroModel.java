package org.example.tabletpad;

import java.text.SimpleDateFormat;
import java.util.*;

/** Deterministic timer state machine. Completion is idempotent and never invents missed cycles. */
public final class PomodoroModel {
    public static final int WORK=0, SHORT_BREAK=1, LONG_BREAK=2;
    public int workMinutes=25,shortMinutes=5,longMinutes=15,rounds=4,goal=4;
    public boolean autoBreak,autoWork,sound=true,vibrate=true,running;
    public String task="",boot="";
    public int phase=WORK,cycle;
    public long remaining=25*60000L,total=25*60000L,endWall,endElapsed,generation;
    public final TreeMap<String,Day> history=new TreeMap<>();
    public static final class Day {public int sessions;public long millis;}
    public static final class Completion {public final int phase;public final long at;Completion(int phase,long at){this.phase=phase;this.at=at;}}
    public void normalize(){workMinutes=bound(workMinutes,1,180);shortMinutes=bound(shortMinutes,1,60);longMinutes=bound(longMinutes,1,120);rounds=bound(rounds,2,12);goal=bound(goal,1,24);phase=bound(phase,0,2);cycle=bound(cycle,0,rounds);total=Math.max(1000,Math.min(6*3600000L,total));remaining=Math.max(0,Math.min(total,remaining));if(task==null)task="";if(task.length()>100)task=task.substring(0,100);}
    private static int bound(int n,int min,int max){return Math.max(min,Math.min(max,n));}
    public long duration(int stage){return (stage==WORK?workMinutes:stage==SHORT_BREAK?shortMinutes:longMinutes)*60000L;}
    public long left(long wall,long elapsed,String bootId){if(!running)return remaining;return Math.max(0,bootId.equals(boot)&&endElapsed>0?endElapsed-elapsed:endWall-wall);}
    public void start(long wall,long elapsed,String bootId){if(running)return;if(remaining<=0){remaining=duration(phase);total=remaining;}running=true;endWall=wall+remaining;endElapsed=elapsed+remaining;boot=bootId;generation++;}
    public void pause(long wall,long elapsed,String bootId){if(!running)return;remaining=left(wall,elapsed,bootId);running=false;endWall=endElapsed=0;generation++;}
    public void reset(){running=false;remaining=total=duration(phase);endWall=endElapsed=0;generation++;}
    public void select(int stage){int previous=phase;phase=bound(stage,0,2);if(previous==LONG_BREAK&&phase==WORK)cycle=0;reset();}
    public void extend(long wall,long elapsed,String bootId){long before=left(wall,elapsed,bootId),extra=Math.min(5*60000L,6*3600000L-total);total+=extra;remaining=before+extra;if(running){endWall=wall+remaining;endElapsed=elapsed+remaining;boot=bootId;}generation++;}
    public Completion advance(long wall,long elapsed,String bootId){if(!running||left(wall,elapsed,bootId)>0)return null;int finished=phase;long completedAt=bootId.equals(boot)&&endElapsed>0?wall-Math.max(0,elapsed-endElapsed):endWall>0?Math.min(wall,endWall):wall;if(finished==WORK){Day day=history.get(dayKey(completedAt));if(day==null){day=new Day();history.put(dayKey(completedAt),day);}day.sessions++;day.millis+=total;cycle++;while(history.size()>30)history.pollFirstEntry();}next(finished==WORK&&cycle>=rounds);boolean auto=phase==WORK?autoWork:autoBreak;if(auto)start(wall,elapsed,bootId);return new Completion(finished,completedAt);}
    private void next(boolean longRest){int previous=phase;if(previous==WORK)phase=longRest?LONG_BREAK:SHORT_BREAK;else {phase=WORK;if(previous==LONG_BREAK)cycle=0;}reset();}
    public void skip(){next(false);}
    public Day today(long wall){Day day=history.get(dayKey(wall));return day==null?new Day():day;}
    public static String dayKey(long wall){return new SimpleDateFormat("yyyy-MM-dd",Locale.ROOT).format(new Date(wall));}
    public String phaseName(){return phase==WORK?"Работа":phase==SHORT_BREAK?"Короткий перерыв":"Длинный перерыв";}
}
