package org.example.tabletpad;

import android.app.*;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.*;
import android.view.*;
import android.widget.*;
import android.text.TextUtils;
import java.util.*;

/** A bounded, bottom-aligned menu with persistent navigation and reachable actions. */
public final class MenuSheet extends Dialog {
    static boolean inspecting;static MenuSheet latest;
    private final Activity activity;
    private final Typeface font;
    private final LinearLayout root, navigation, body, footer;
    private final View navigationHost;
    private final ScrollView scroll;
    private final TextView heading, description;
    private final Button primary, close;
    private final ArrayList<Button> tabs = new ArrayList<>();
    private final ArrayList<Runnable> sections = new ArrayList<>();
    private String title;
    public MenuSheet(Activity activity, Typeface font, String title, String hint) {
        super(activity);this.activity=activity;this.font=font;this.title=title;
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        root=new LinearLayout(activity);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(18),dp(14),dp(18),dp(12));root.setBackground(background(AppTheme.color(0xff251f17)));
        heading=text(title,22,AppTheme.color(0xffede0d4));heading.setSingleLine(true);heading.setEllipsize(TextUtils.TruncateAt.END);root.addView(heading,new LinearLayout.LayoutParams(-1,dp(34)));
        description=text(hint,12,AppTheme.color(0xffb9aa9b));description.setMaxLines(2);root.addView(description,new LinearLayout.LayoutParams(-1,dp(38)));
        LinearLayout middle=new LinearLayout(activity);boolean wide=activity.getResources().getDisplayMetrics().widthPixels/activity.getResources().getDisplayMetrics().density>=680;middle.setOrientation(wide?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        navigation=new LinearLayout(activity);navigation.setOrientation(wide?LinearLayout.VERTICAL:LinearLayout.HORIZONTAL);navigation.setVisibility(View.GONE);
        if(wide){ScrollView navScroll=new ScrollView(activity);navScroll.setVerticalScrollBarEnabled(false);navScroll.addView(navigation);navigationHost=navScroll;middle.addView(navScroll,new LinearLayout.LayoutParams(dp(190),-1));}else{HorizontalScrollView navScroll=new HorizontalScrollView(activity);navScroll.setHorizontalScrollBarEnabled(false);navScroll.addView(navigation);navigationHost=navScroll;middle.addView(navScroll,new LinearLayout.LayoutParams(-1,dp(68)));}navigationHost.setVisibility(View.GONE);
        scroll=new ScrollView(activity);scroll.setFillViewport(false);body=new LinearLayout(activity);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(dp(wide?12:0),dp(4),0,dp(8));scroll.addView(body);
        middle.addView(scroll,wide?new LinearLayout.LayoutParams(0,-1,1):new LinearLayout.LayoutParams(-1,0,1));root.addView(middle,new LinearLayout.LayoutParams(-1,0,1));
        footer=new LinearLayout(activity);footer.setGravity(Gravity.RIGHT|Gravity.BOTTOM);primary=button("");primary.setVisibility(View.GONE);LinearLayout.LayoutParams actionLayout=new LinearLayout.LayoutParams(0,dp(60),1);actionLayout.setMargins(dp(4),dp(8),dp(4),0);footer.addView(primary,actionLayout);
        close=button("Закрыть");LinearLayout.LayoutParams closeLayout=new LinearLayout.LayoutParams(dp(170),dp(60));closeLayout.setMargins(dp(6),dp(8),0,0);footer.addView(close,closeLayout);close.setOnClickListener(v->dismiss());root.addView(footer,new LinearLayout.LayoutParams(-1,dp(72)));setContentView(root);setCanceledOnTouchOutside(false);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
    }
    private int dp(float v){return Math.round(v*activity.getResources().getDisplayMetrics().density);}
    private GradientDrawable background(int color){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(18));return d;}
    public TextView text(String value,int size,int color){TextView t=new TextView(activity);t.setText(value);t.setTextSize(size);t.setTextColor(color);t.setTypeface(font);return t;}
    public Button button(String value){Button b=new Button(activity);b.setText(value);b.setAllCaps(false);b.setTextSize(15);b.setTypeface(font);b.setTextColor(AppTheme.color(0xfff6bc70));b.setMinHeight(dp(56));b.setMinimumHeight(dp(56));b.setMinWidth(0);b.setMinimumWidth(0);b.setMaxLines(2);b.setEllipsize(TextUtils.TruncateAt.END);b.setPadding(dp(12),dp(4),dp(12),dp(4));b.setBackground(new RippleDrawable(ColorStateList.valueOf(AppTheme.color(0x44f6bc70)),background(AppTheme.color(0xff302921)),null));return b;}
    public LinearLayout body(){return body;}
    public void clear(){body.removeAllViews();scroll.scrollTo(0,0);setPrimary(null,null);}
    public void section(String name,Runnable build){navigation.setVisibility(View.VISIBLE);navigationHost.setVisibility(View.VISIBLE);Button tab=button(name);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(66));if(navigation.getOrientation()==LinearLayout.HORIZONTAL)lp=new LinearLayout.LayoutParams(dp(165),dp(60));lp.setMargins(0,dp(3),dp(8),dp(3));navigation.addView(tab,lp);int index=tabs.size();tabs.add(tab);sections.add(build);if(navigation.getOrientation()==LinearLayout.VERTICAL){float density=activity.getResources().getDisplayMetrics().density;int available=Math.min(610,Math.round(activity.getResources().getDisplayMetrics().heightPixels/density)-32)-174;int height=Math.max(48,Math.min(66,available/tabs.size()-6));for(Button item:tabs){LinearLayout.LayoutParams row=(LinearLayout.LayoutParams)item.getLayoutParams();row.height=dp(height);if(tabs.size()>8)row.setMargins(0,0,dp(8),0);item.setLayoutParams(row);item.setMinHeight(dp(48));item.setMinimumHeight(dp(48));}}tab.setOnClickListener(v->select(index));}
    public void select(int index){if(index<0||index>=tabs.size())return;clear();for(int i=0;i<tabs.size();i++){boolean selected=i==index;tabs.get(i).setTextColor(selected?AppTheme.color(0xff130d07):AppTheme.color(0xfff6bc70));tabs.get(i).setBackground(new RippleDrawable(ColorStateList.valueOf(AppTheme.color(0x44f6bc70)),background(selected?AppTheme.color(0xfff6bc70):AppTheme.color(0xff302921)),null));tabs.get(i).setSelected(selected);}heading.setText(title+" / "+tabs.get(index).getText());sections.get(index).run();}
    public void note(String value){TextView t=text(value,13,AppTheme.color(0xffb9aa9b));t.setPadding(dp(4),dp(8),dp(4),dp(12));body.addView(t,new LinearLayout.LayoutParams(-1,-2));}
    public View action(String name,String hint,Runnable run){LinearLayout card=new LinearLayout(activity);card.setOrientation(LinearLayout.VERTICAL);card.setPadding(dp(16),dp(12),dp(16),dp(12));card.setMinimumHeight(dp(86));card.setBackground(new RippleDrawable(ColorStateList.valueOf(AppTheme.color(0x44f6bc70)),background(AppTheme.color(0xff302921)),null));TextView label=text(name,17,AppTheme.color(0xfff6bc70));card.addView(label);if(hint!=null&&!hint.isEmpty()){TextView detail=text(hint,12,AppTheme.color(0xffb9aa9b));detail.setPadding(0,dp(6),0,0);card.addView(detail);}LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.setMargins(0,dp(4),0,dp(5));body.addView(card,lp);card.setContentDescription(name+". "+hint);card.setFocusable(true);card.setOnClickListener(v->run.run());return card;}
    public void setPrimary(String label,Runnable run){if(label==null){primary.setVisibility(View.GONE);return;}primary.setVisibility(View.VISIBLE);primary.setText(label);primary.setTextColor(AppTheme.color(0xff130d07));primary.setBackground(new RippleDrawable(ColorStateList.valueOf(AppTheme.color(0x44000000)),background(AppTheme.color(0xfff6bc70)),null));primary.setOnClickListener(v->run.run());}
    public void closeAction(String label,Runnable run){setOnCancelListener(d->{if(run!=null)run.run();});close.setText(label);close.setOnClickListener(v->{dismiss();if(run!=null)run.run();});}
    @Override public void show(){latest=this;if(inspecting)return;super.show();Window window=getWindow();window.setBackgroundDrawableResource(android.R.color.transparent);window.setGravity(Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);int width=activity.getResources().getDisplayMetrics().widthPixels,height=activity.getResources().getDisplayMetrics().heightPixels;window.setLayout(Math.min(width-dp(24),dp(1040)),Math.min(height-dp(32),dp(610)));window.setDimAmount(.6f);}
    void renderCheck(String prefix)throws java.io.IOException{java.io.File directory=new java.io.File(activity.getExternalFilesDir(null),"menu-checks");directory.mkdirs();StringBuilder report=new StringBuilder();int count=Math.max(1,tabs.size());for(int i=0;i<count;i++){if(!tabs.isEmpty())select(i);int width=Math.min(activity.getResources().getDisplayMetrics().widthPixels-dp(24),dp(1040)),height=Math.min(activity.getResources().getDisplayMetrics().heightPixels-dp(32),dp(610));root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));root.layout(0,0,width,height);String errors=check(root,prefix+"/"+i);report.append(prefix).append('/').append(i).append(errors.isEmpty()?" OK\n":" FAIL\n"+errors);Bitmap bitmap=Bitmap.createBitmap(Math.round(width*.65f),Math.round(height*.65f),Bitmap.Config.ARGB_8888);Canvas capture=new Canvas(bitmap);capture.scale(.65f,.65f);root.draw(capture);LayoutCheckIO.bitmap(bitmap,new java.io.File(directory,prefix+"-"+i+".png"));}LayoutCheckIO.text(report.toString(),new java.io.File(directory,prefix+".txt"));if(!tabs.isEmpty())select(0);}
    private String check(View view,String path){if(!(view instanceof ViewGroup))return "";ViewGroup group=(ViewGroup)view;String result="";for(int i=0;i<group.getChildCount();i++){View child=group.getChildAt(i);if(child.getVisibility()==View.GONE)continue;if(!(view instanceof ScrollView)&&!(view instanceof HorizontalScrollView)&&(child.getLeft()<0||child.getTop()<0||child.getRight()>view.getWidth()+1||child.getBottom()>view.getHeight()+1))result+=path+"/"+i+" outside parent\n";if(child instanceof Button&&child.getHeight()<dp(48))result+=path+"/"+i+" touch target below 48dp\n";result+=check(child,path+"/"+i);}return result;}
}
