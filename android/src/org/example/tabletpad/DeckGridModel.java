package org.example.tabletpad;
import java.util.*;
/** Deterministic cell placement, independent of Android views. */
public final class DeckGridModel {
 public static final class Cell {
  public int x,y,w,h;
  public Cell(int x,int y,int w,int h){this.x=x;this.y=y;this.w=w;this.h=h;}
  public Cell copy(){return new Cell(x,y,w,h);}
 }
 public static boolean overlaps(Cell a,Cell b){return a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;}
 public static boolean free(Cell cell,List<Cell> placed,int columns){
  if(cell.x<0||cell.y<0||cell.x+cell.w>columns||cell.w<1||cell.h<1)return false;
  for(Cell other:placed)if(other!=null&&overlaps(cell,other))return false;
  return true;
 }
 public static Cell fit(Cell wanted,List<Cell> occupied,int columns){
  Cell c=wanted.copy();c.w=Math.max(1,Math.min(columns,c.w));c.h=Math.max(1,Math.min(3,c.h));c.x=Math.max(0,Math.min(columns-c.w,c.x));c.y=Math.max(0,Math.min(100,c.y));
  if(free(c,occupied,columns))return c;
  int rows=c.y+4;for(Cell old:occupied)if(old!=null)rows=Math.max(rows,old.y+old.h+3);
  Cell best=null;int distance=Integer.MAX_VALUE;
  for(int y=0;y<=rows;y++)for(int x=0;x<=columns-c.w;x++){
   Cell candidate=new Cell(x,y,c.w,c.h);int d=Math.abs(y-c.y)*columns+Math.abs(x-c.x);
   if(d<distance&&free(candidate,occupied,columns)){best=candidate;distance=d;}
  }
  return best==null?new Cell(0,rows+1,c.w,c.h):best;
 }
 public static ArrayList<Cell> arrange(List<Cell> requested,int columns,int pinned){
  ArrayList<Cell> result=new ArrayList<>(Collections.nCopies(requested.size(),(Cell)null));
  if(pinned>=0&&pinned<requested.size())result.set(pinned,fit(requested.get(pinned),new ArrayList<Cell>(),columns));
  for(int i=0;i<requested.size();i++)if(i!=pinned)result.set(i,fit(requested.get(i),result,columns));
  return result;
 }
 public static ArrayList<Cell> bounded(List<Cell> requested,int columns,int rows,int pinned){
  ArrayList<Cell> result=new ArrayList<>(Collections.nCopies(requested.size(),(Cell)null));
  ArrayList<Integer> order=new ArrayList<>();if(pinned>=0)order.add(pinned);for(int i=0;i<requested.size();i++)if(i!=pinned)order.add(i);
  for(int index:order){Cell c=requested.get(index).copy();c.w=Math.max(1,Math.min(columns,c.w));c.h=Math.max(1,Math.min(rows,c.h));c.x=Math.max(0,Math.min(columns-c.w,c.x));c.y=Math.max(0,Math.min(rows-c.h,c.y));Cell best=null;int distance=Integer.MAX_VALUE;
   for(int y=0;y<=rows-c.h;y++)for(int x=0;x<=columns-c.w;x++){Cell next=new Cell(x,y,c.w,c.h);int d=Math.abs(y-c.y)*columns+Math.abs(x-c.x);if(d<distance&&free(next,result,columns)){best=next;distance=d;}}
   result.set(index,best);
  }return result;
 }

}
