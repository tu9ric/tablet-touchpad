import org.example.tabletpad.SwipePager;
public class SwipePagerCheck {
 public static void main(String[] args){if(SwipePager.direction(-80,10,40)!=1)throw new AssertionError("next");if(SwipePager.direction(80,10,40)!=-1)throw new AssertionError("previous");for(float[] p:new float[][]{{39,0},{-39,0},{20,80},{-20,80},{30,30},{0,0}})if(SwipePager.direction(p[0],p[1],40)!=0)throw new AssertionError("accidental page");System.out.println("Single-finger pager: next, previous, short and vertical motion passed");}
}
