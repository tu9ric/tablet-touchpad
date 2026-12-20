package org.example.tabletpad;
import java.util.List;
/** Stable page moves retain identities and the selected page. */
public final class PageOrder {
 public static <T> boolean move(List<T> pages,int from,int to){if(from<0||to<0||from>=pages.size()||to>=pages.size()||from==to)return false;T page=pages.remove(from);pages.add(to,page);return true;}
}
