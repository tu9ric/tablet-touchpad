package org.example.tabletpad;
/** Horizontal paging decision; widgets and edit mode choose whether to enable it. */
public final class SwipePager {
 public static int direction(float dx,float dy,float threshold){if(Math.abs(dx)<=threshold||Math.abs(dx)<=Math.abs(dy)*1.25f)return 0;return dx<0?1:-1;}
}
