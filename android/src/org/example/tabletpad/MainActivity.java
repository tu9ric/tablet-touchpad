package org.example.tabletpad;
import android.app.*;
import android.content.*;
import android.content.res.Configuration;
import android.graphics.*;
import android.os.Bundle;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import android.text.*;
import android.bluetooth.*;
import java.net.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

public class MainActivity extends Activity {
    private DeckView deck;
    private Button deckButton,deckPageMarker;
    private boolean deckMode;
    private Typeface appFont;
    private EditText host,port,key,btAddress,typing;
    private TextView status,modeHelp,footer,titleName,performance;
    private SharedPreferences preferences;
    private boolean drawingMode;
    private boolean rejectPalm=true,pressureEnabled=true,showInk=true;
    private float displayAspect=16f/9;
    private Button modeButton,screenButton,miniMode,modePicker,deckTools;
    private LinearLayout mainBar,rootLayout,screenControls;
    private View fullscreenButton;
    private boolean monitorFullscreen;
    private TextureView videoView;
    private FrameLayout stage;
    private ScreenPlayer screenPlayer;
    private boolean screenRequested,screenInputEnabled=true,screenFingerMode=false;
    private String screenMode="mirror";
    private long videoFrames,videoStarted;
    private int screenEpoch;
    private final android.os.Handler ui=new android.os.Handler(android.os.Looper.getMainLooper());
    private String pendingMotion;
    private boolean frameScheduled;
    private final ArrayDeque<Frame> outbound=new ArrayDeque<>();
    private boolean drainScheduled;
    private volatile int connectionEpoch;
    private long rtt=-1;
    private final ArrayDeque<Long> rttSamples=new ArrayDeque<>();
    private String lastPenState="";
    private static class Frame {String body;boolean motion;Frame(String b,boolean m){body=b;motion=m;}}
    private Dialog settings;
    private LinearLayout keyboard;
    private Pad pad;
    private int selectedMode;private volatile int activeMode=2;private volatile long lastPong;private ConnectionSupervisor supervisor;private AutomationHub automation;
    private final ExecutorService sender=Executors.newSingleThreadExecutor();
    private Socket network;
    private BluetoothSocket bluetooth;
    private BleTransport ble;
    private String bluetoothTransport="RFCOMM";
    private OutputStream output;
    private volatile boolean connected;
    private long sequence=System.currentTimeMillis();
    private String secret;
    private String previousText="";
    private boolean suppressTyping;
    private final int background=AppTheme.parseColor("#130d07"), panel=AppTheme.parseColor("#251f17"), accent=AppTheme.parseColor("#f6bc70"), muted=AppTheme.parseColor("#b9aa9b");
    private int dp(float v) { return Math.round(v*getResources().getDisplayMetrics().density); }
    private android.graphics.drawable.GradientDrawable surface(int color,int radius) {
        android.graphics.drawable.GradientDrawable d=new android.graphics.drawable.GradientDrawable(); d.setColor(color);d.setCornerRadius(dp(radius));return d;
    }
    private TextView label(String t,int size,int color) { TextView v=new TextView(this);v.setText(t);v.setTextSize(size);v.setTextColor(color);v.setTypeface(appFont);return v; }
    private LinearLayout.LayoutParams spaced(int w,int h) { LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(w,h);l.setMargins(0,0,0,dp(14));return l; }
    private Button button(String text) { Button b=new Button(this);b.setText(text);b.setAllCaps(false);b.setTextColor(accent);b.setTextSize(14);b.setTypeface(appFont);b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setPadding(dp(8),0,dp(8),0);b.setMaxLines(1);b.setEllipsize(android.text.TextUtils.TruncateAt.END);b.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(AppTheme.argb(65,246,188,112)),surface(AppTheme.rgb(48,41,33),16),null));return b; }
    private EditText field(String hint,String value) {
        EditText e=new EditText(this);e.setSingleLine(true);e.setText(value);e.setHint(hint);e.setTypeface(appFont);e.setTextColor(AppTheme.parseColor("#ede0d4"));e.setHintTextColor(muted);e.setTextSize(15);e.setPadding(dp(14),0,dp(12),0);e.setBackground(surface(background,12));return e;
    }
    @Override public void onCreate(Bundle state) {
        AppTheme.applyFramework(this);
        super.onCreate(state);
        try{appFont=Typeface.createFromAsset(getAssets(),"JetBrainsMono.ttf");}catch(Exception e){appFont=Typeface.MONOSPACE;}
        SharedPreferences p=getSharedPreferences("connection",MODE_PRIVATE);preferences=p;
        boolean explicitConnection=getIntent().hasExtra("mode");
        drawingMode=p.getBoolean("drawing",false);rejectPalm=p.getBoolean("rejectPalm",true);pressureEnabled=p.getBoolean("pressure",true);showInk=p.getBoolean("ink",true);screenInputEnabled=p.getBoolean("screenInput",true);screenFingerMode=p.getBoolean("screenFingers",false);
        SharedPreferences.Editor edit=p.edit();
        if(getIntent().hasExtra("pair_code")) edit.putString("key",getIntent().getStringExtra("pair_code"));
        if(getIntent().hasExtra("mode")) edit.putInt("mode",getIntent().getIntExtra("mode",2));
        if(getIntent().hasExtra("bt_address")) edit.putString("bt",getIntent().getStringExtra("bt_address"));
        if(getIntent().hasExtra("host")) edit.putString("host",getIntent().getStringExtra("host"));
        edit.apply();
        for(String extra:new String[]{"pair_code","mode","bt_address","host"}) getIntent().removeExtra(extra);
        selectedMode=p.getInt("mode",2);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        applyFullscreen();
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        getWindow().setStatusBarColor(background);getWindow().setNavigationBarColor(background);
        LinearLayout root=new LinearLayout(this);rootLayout=root;root.setOrientation(1);root.setPadding(dp(6),dp(3),dp(6),dp(3));root.setBackgroundColor(background);
        LinearLayout bar=new LinearLayout(this);mainBar=bar;bar.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout title=new LinearLayout(this);title.setOrientation(1);
        TextView name=label(drawingMode?"Графический планшет":"Тачпад",16,AppTheme.parseColor("#ede0d4"));titleName=name;name.setTypeface(appFont,Typeface.BOLD);name.setSingleLine(true);name.setEllipsize(android.text.TextUtils.TruncateAt.END);title.addView(name);
        status=label("Не подключено",12,muted);status.setMaxLines(2);title.addView(status);
        bar.addView(title,new LinearLayout.LayoutParams(0,dp(52),1));
        modeButton=button(drawingMode?"Тачпад":"Перо");modeButton.setTextSize(13);modeButton.setContentDescription("Режим пера");
        LinearLayout.LayoutParams modeLayout=new LinearLayout.LayoutParams(dp(78),dp(48));modeLayout.setMargins(0,0,dp(8),0);
        modeButton.setOnClickListener(v -> toggleInputMode());
        screenButton=button("Экран");screenButton.setTextSize(13);screenButton.setContentDescription("Экран по USB");
        LinearLayout.LayoutParams screenLayout=new LinearLayout.LayoutParams(dp(76),dp(48));screenLayout.setMargins(0,0,dp(8),0);
        screenButton.setOnClickListener(v->{if(screenRequested)stopScreen(false);else showScreenChoices();});
        deckButton=button("Deck");deckButton.setTextSize(13);LinearLayout.LayoutParams deckLayout=new LinearLayout.LayoutParams(dp(70),dp(48));deckLayout.setMargins(0,0,dp(8),0);modePicker=button("Режим ⌄");LinearLayout.LayoutParams pickerLayout=new LinearLayout.LayoutParams(dp(118),dp(48));pickerLayout.setMargins(0,0,dp(8),0);bar.addView(modePicker,pickerLayout);modePicker.setContentDescription("Выбрать режим приложения");modePicker.setOnClickListener(v->showModePicker());deckButton.setOnClickListener(v->{if(deckMode){setDeckMode(false);setDrawingMode(false);}else setDeckMode(true);});
        deckPageMarker=button("●");deckPageMarker.setTextSize(12);deckPageMarker.setVisibility(View.GONE);LinearLayout.LayoutParams markerLayout=new LinearLayout.LayoutParams(dp(64),dp(48));markerLayout.setMargins(0,0,dp(6),0);bar.addView(deckPageMarker,markerLayout);deckPageMarker.setOnClickListener(v->deck.showPages());deckPageMarker.setOnLongClickListener(v->{deck.openPageManager();return true;});
        deckTools=button("Править");deckTools.setVisibility(View.GONE);LinearLayout.LayoutParams deckToolsLayout=new LinearLayout.LayoutParams(dp(104),dp(48));deckToolsLayout.setMargins(0,0,dp(8),0);bar.addView(deckTools,deckToolsLayout);deckTools.setOnClickListener(v->{if(deck.isEditing())deck.panelMenu();else openSettings(5);});
        Button kb=button("Клавиатура");kb.setContentDescription("Клавиатура");bar.addView(kb,new LinearLayout.LayoutParams(dp(112),dp(48)));
        Button gear=button("Настройки");gear.setContentDescription("Настройки");LinearLayout.LayoutParams gearLayout=new LinearLayout.LayoutParams(dp(104),dp(48));gearLayout.setMargins(dp(8),0,0,0);bar.addView(gear,gearLayout);
        // One navigation bar at the top; task controls remain inside the working area.
        stage=new FrameLayout(this);videoView=new TextureView(this);videoView.setVisibility(View.GONE);stage.addView(videoView,new FrameLayout.LayoutParams(-1,-1));
        pad=new Pad(this);stage.addView(pad,new FrameLayout.LayoutParams(-1,-1));
        screenControls=new LinearLayout(this);screenControls.setGravity(Gravity.CENTER_VERTICAL);screenControls.setVisibility(View.GONE);
        miniMode=button(screenFingerMode?"Пальцы":"Перо");miniMode.setTextSize(13);miniMode.setVisibility(View.GONE);LinearLayout.LayoutParams miniLayout=new LinearLayout.LayoutParams(dp(140),dp(48));miniLayout.setMargins(0,0,dp(6),0);screenControls.addView(miniMode,miniLayout);miniMode.setOnClickListener(v->toggleInputMode());
        fullscreenButton=new ExpandButton(this);fullscreenButton.setContentDescription("Полноэкранный режим");screenControls.addView(fullscreenButton,new LinearLayout.LayoutParams(dp(44),dp(44)));fullscreenButton.setOnClickListener(v->setMonitorFullscreen(!monitorFullscreen));
        FrameLayout.LayoutParams toolsLayout=new FrameLayout.LayoutParams(-2,-2,Gravity.BOTTOM|Gravity.RIGHT);toolsLayout.setMargins(dp(8),dp(8),dp(8),dp(8));stage.addView(screenControls,toolsLayout);
        deck=new DeckView(this,q->{if(!connected)return false;sendCommand("J",android.util.Base64.encodeToString(q.toString().getBytes(StandardCharsets.UTF_8),android.util.Base64.NO_WRAP));return true;});deck.setPageListener((marker,description)->{deckPageMarker.setText(marker);deckPageMarker.setContentDescription("Страницы: "+description);if(deckMode){titleName.setText(deck.pageTitle());deckTools.setText(deck.isEditing()?"Готово":"Править");deckTools.setTextColor(deck.isEditing()?background:accent);deckTools.setBackground(surface(deck.isEditing()?accent:AppTheme.rgb(48,41,33),16));}});deck.setVisibility(View.GONE);stage.addView(deck,new FrameLayout.LayoutParams(-1,-1));
        root.addView(bar,new LinearLayout.LayoutParams(-1,dp(60)));root.addView(stage,new LinearLayout.LayoutParams(-1,0,1));
        videoView.setSurfaceTextureListener(new TextureView.SurfaceTextureListener(){
            public void onSurfaceTextureAvailable(android.graphics.SurfaceTexture texture,int width,int height){updateVideoTransform();if(screenRequested)launchScreenPlayer();}
            public void onSurfaceTextureSizeChanged(android.graphics.SurfaceTexture texture,int width,int height){updateVideoTransform();}
            public boolean onSurfaceTextureDestroyed(android.graphics.SurfaceTexture texture){if(screenPlayer!=null){screenPlayer.close();screenPlayer=null;}return true;}
            public void onSurfaceTextureUpdated(android.graphics.SurfaceTexture texture){}
        });
        stage.addOnLayoutChangeListener((v,l,t,r,b,ol,ot,orr,ob)->updateVideoTransform());
        TextView hint=label(drawingMode?"Перо · нажим и наклон":"2 пальца · прокрутка     3 / 4 · рабочие столы",11,muted);footer=hint;hint.setVisibility(View.GONE);hint.setGravity(Gravity.CENTER);hint.setPadding(0,dp(8),0,dp(4));root.addView(hint);
        keyboard=new LinearLayout(this);keyboard.setOrientation(1);keyboard.setVisibility(View.GONE);
        typing=field("Печатайте здесь — текст появится на компьютере","");
        typing.setSingleLine(false);typing.setMaxLines(2);typing.setMinHeight(dp(48));
        typing.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        typing.setImeOptions(android.view.inputmethod.EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        keyboard.addView(typing,new LinearLayout.LayoutParams(-1,dp(56)));
        LinearLayout keys=new LinearLayout(this);
        for(String spec:new String[]{"Tab:TAB","←:LEFT","→:RIGHT","⌫:BACKSPACE","Enter:ENTER"}) {
            String[] pair=spec.split(":");Button b=button(pair[0]);
            LinearLayout.LayoutParams l=new LinearLayout.LayoutParams(0,dp(42),1);l.setMargins(dp(3),dp(5),dp(3),0);keys.addView(b,l);
            b.setOnClickListener(v -> { sendCommand("K",pair[1]);resetTyping(); });
        }
        keyboard.addView(keys);root.addView(keyboard);setContentView(root);
        typing.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
            public void onTextChanged(CharSequence s,int start,int before,int count) {}
            public void afterTextChanged(Editable e) {
                if(suppressTyping) return;
                String next=e.toString();int prefix=0;
                while(prefix<previousText.length() && prefix<next.length() && previousText.charAt(prefix)==next.charAt(prefix)) prefix++;
                if(prefix>0 && prefix<previousText.length() && Character.isLowSurrogate(previousText.charAt(prefix))) prefix--;
                int erase=previousText.codePointCount(prefix,previousText.length());
                for(int i=0;i<erase;i++) sendCommand("K","BACKSPACE");
                sendText(next.substring(prefix));previousText=next;typing.setSelection(e.length());
            }
        });
        kb.setOnClickListener(v -> {
            boolean show=keyboard.getVisibility()!=View.VISIBLE;keyboard.setVisibility(show?View.VISIBLE:View.GONE);
            InputMethodManager imm=(InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);
            if(show) {resetTyping();typing.requestFocus();imm.showSoftInput(typing,InputMethodManager.SHOW_IMPLICIT);}
            else {imm.hideSoftInputFromWindow(typing.getWindowToken(),0);pad.requestFocus();}
        });
        automation=new AutomationHub(this,appFont,q->{if(!connected)return false;sendCommand("R","0");sendCommand("J",android.util.Base64.encodeToString(q.toString().getBytes(StandardCharsets.UTF_8),android.util.Base64.NO_WRAP));return true;},()->syncGestureBindings(),callback->deck.pickAutomationApp(callback));automation.attachToolbar(stage);
        supervisor=new ConnectionSupervisor(this,new ConnectionSupervisor.Listener(){public void ready(ConnectionSupervisor.Link link){resetConnectionState();android.util.Log.i("TabletPadConnection","READY "+link.label);output=link.out;secret=link.key;activeMode=link.mode;bluetoothTransport=link.label;lastPong=android.os.SystemClock.elapsedRealtime();connected=true;final int epoch=connectionEpoch;Thread replies=new Thread(()->readReplies(link.reader,epoch),"touchpad-replies");replies.setDaemon(true);replies.start();sendCommand("R","0");sendCommand("O",preferences.getBoolean("inverse",false)?"1":"0");sendCommand("G",String.valueOf(gestureMask()));sendCommand("L",preferences.getBoolean("smooth",false)?"0":"1");syncGestureBindings();ui.post(()->{if(epoch==connectionEpoch)status.setText("● "+link.label+" · подключено");});}public void waiting(String message){ui.post(()->{if(!connected)status.setText(message+" · USB-C в приоритете");});}public void lost(){android.util.Log.i("TabletPadConnection","LOST");resetConnectionState();ui.post(()->{if(!connected)status.setText("Восстановление связи · USB-C в приоритете");});}});
        makeSettings(p);gear.setOnClickListener(v -> {
            flushMotion();sendCommand("R","0");
            settings.show();
        });
        if(state!=null && state.getBoolean("keyboardOpen",false)) {
            keyboard.setVisibility(View.VISIBLE);suppressTyping=true;
            typing.setText(state.getString("typedText",""));previousText=typing.getText().toString();suppressTyping=false;
            typing.requestFocus();typing.post(() -> ((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(typing,InputMethodManager.SHOW_IMPLICIT));
        }
        ui.postDelayed(new Runnable(){public void run(){if(connected){if(android.os.SystemClock.elapsedRealtime()-lastPong>8500){if(supervisor!=null)supervisor.dropOutput(output);}else sendCommand("Q",String.valueOf(android.os.SystemClock.elapsedRealtime()));}ui.postDelayed(this,1000);}},1000);
        if(state!=null && !explicitConnection && state.getBoolean("screenActive",false)){startScreen(state.getString("screenMode","mirror"));setMonitorFullscreen(state.getBoolean("monitorFullscreen",false));}
        else if(!p.getString("key","").isEmpty()) connect();
        if((state!=null&&state.getBoolean("deckMode",false))||(state==null&&p.getBoolean("deckMode",false)))setDeckMode(true);
        routeDeckIntent(getIntent());updateModeLabel();
        if(getIntent().getBooleanExtra("appearance_return",false)){getIntent().removeExtra("appearance_return");ui.post(()->openSettings(4));}
    }
    private void routeDeckIntent(Intent intent){if(intent==null)return;String action=intent.getAction();if("org.example.tabletpad.OPEN_GESTURES".equals(action)){intent.setAction(Intent.ACTION_MAIN);automation.gestures();return;}if("org.example.tabletpad.OPEN_MACROS".equals(action)){intent.setAction(Intent.ACTION_MAIN);automation.macrosMenu();return;}if("org.example.tabletpad.OPEN_DRAWING_TOOLS".equals(action)){intent.setAction(Intent.ACTION_MAIN);automation.drawing();return;}if("org.example.tabletpad.CHECK_AUTOMATION".equals(action)){intent.setAction(Intent.ACTION_MAIN);try{automation.checkMenus();}catch(Exception e){android.util.Log.e("TabletPadLayoutCheck","Automation menus",e);}return;}if("org.example.tabletpad.OPEN_THEMES".equals(action)){intent.setAction(Intent.ACTION_MAIN);openSettings(4);return;}if("org.example.tabletpad.CHECK_THEMES".equals(action)){intent.setAction(Intent.ACTION_MAIN);ThemeDeviceCheck.run(this,appFont);return;}if("org.example.tabletpad.CHECK_POMODORO".equals(action)){intent.setAction(Intent.ACTION_MAIN);PomodoroDeviceCheck.run(this);return;}if("org.example.tabletpad.OPEN_POMODORO".equals(action)){intent.setAction(Intent.ACTION_MAIN);setDeckMode(true);deck.openPomodoro(intent.getStringExtra("pomodoro"));return;}if("org.example.tabletpad.CHECK_APP_EDITOR".equals(action)){intent.setAction(Intent.ACTION_MAIN);deck.checkAppEditor();return;}if("org.example.tabletpad.OPEN_APPS".equals(action)){intent.setAction(Intent.ACTION_MAIN);setDeckMode(true);deck.openApplicationCatalogue();return;}if("org.example.tabletpad.CHECK_MENUS".equals(action)){intent.setAction(Intent.ACTION_MAIN);ui.postDelayed(()->{MenuSheet.inspecting=true;try{settings.show();((MenuSheet)settings).renderCheck("settings");showModePicker();MenuSheet.latest.renderCheck("modes");deck.checkMenus();deck.checkScenarioLayouts();}catch(Exception e){android.util.Log.e("TabletPadLayoutCheck","Menu render failed",e);}finally{MenuSheet.inspecting=false;}},250);return;}if("org.example.tabletpad.OPEN_SETTINGS".equals(action)){intent.setAction(Intent.ACTION_MAIN);settings.show();return;}if("org.example.tabletpad.OPEN_MODES".equals(action)){intent.setAction(Intent.ACTION_MAIN);showModePicker();return;}if("org.example.tabletpad.OPEN_WIDGETS".equals(action)){intent.setAction(Intent.ACTION_MAIN);setDeckMode(true);deck.openWidgets();return;}if("org.example.tabletpad.CHECK_LAYOUTS".equals(action)){intent.setAction(Intent.ACTION_MAIN);ui.postDelayed(()->deck.checkLayouts(),300);return;}if("org.example.tabletpad.OPEN_TEMPLATES".equals(action)||"org.example.tabletpad.OPEN_PAGES".equals(action)||"org.example.tabletpad.OPEN_MEDIA".equals(action)||"org.example.tabletpad.PREVIEW_WIDGET".equals(action)){intent.setAction(Intent.ACTION_MAIN);ui.postDelayed(()->{setDeckMode(true);if(action.endsWith("OPEN_TEMPLATES"))deck.openTemplates();else if(action.endsWith("OPEN_PAGES"))deck.openPageManager();else if(action.endsWith("PREVIEW_WIDGET"))deck.previewWidget(intent.getStringExtra("widget"),intent.getIntExtra("size",2));else deck.openMediaPage();},150);}}
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);routeDeckIntent(intent);}
    private void applyFullscreen(){getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY|View.SYSTEM_UI_FLAG_FULLSCREEN|View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_STABLE|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN|View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);}
    @Override public void onWindowFocusChanged(boolean focused){super.onWindowFocusChanged(focused);if(focused)applyFullscreen();}
    private void resetTyping() {suppressTyping=true;typing.setText("");previousText="";suppressTyping=false;}
    private interface ToggleListener {void changed(boolean enabled);}
    private void toggle(LinearLayout parent,String name,String description,boolean checked,ToggleListener listener) {
        LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);row.setPadding(0,dp(8),0,dp(8));
        LinearLayout words=new LinearLayout(this);words.setOrientation(1);
        words.addView(label(name,15,AppTheme.parseColor("#ede0d4")));TextView detail=label(description,12,muted);detail.setPadding(0,dp(4),dp(12),0);words.addView(detail);
        row.addView(words,new LinearLayout.LayoutParams(0,-2,1));
        Switch control=new Switch(this);control.setChecked(checked);control.setThumbTintList(android.content.res.ColorStateList.valueOf(accent));
        row.addView(control,new LinearLayout.LayoutParams(dp(52),dp(48)));parent.addView(row,spaced(-1,-2));
        control.setOnCheckedChangeListener((v,on)->listener.changed(on));row.setOnClickListener(v->control.setChecked(!control.isChecked()));
    }
    private int gestureMask() {int mask=0;for(int i=0;i<5;i++)if(preferences.getBoolean("gesture"+i,true))mask|=1<<i;return mask;}
    private void setDrawingMode(boolean on) {
        flushMotion();sendCommand("R","0");lastPenState="";drawingMode=on;preferences.edit().putBoolean("drawing",on).apply();
        titleName.setText(screenRequested?"Монитор":(on?"Графический планшет":"Тачпад"));modeButton.setText(on?"Тачпад":"Перо");
        footer.setText(on?"Перо · нажим и наклон":"2 пальца · прокрутка     3 / 4 · рабочие столы");pad.clearInk();pad.invalidate();updateModeLabel();
    }
    private RadioGroup connectionTransport;private TextView connectionError;
    private void makeSettings(SharedPreferences p) {
        MenuSheet sheet=new MenuSheet(this,appFont,"Настройки","Каждый раздел управляет только своими параметрами. Настройки ввода применяются сразу.");settings=sheet;
        LinearLayout[] pages=new LinearLayout[5];for(int i=1;i<5;i++){pages[i]=new LinearLayout(this);pages[i].setOrientation(LinearLayout.VERTICAL);}
        LinearLayout content=pages[1];content.addView(label("USB-C всегда имеет приоритет. Выбранный беспроводной способ используется, когда кабель недоступен. Переключение — после проверки кода сопряжения.",13,muted),spaced(-1,-2));
        RadioGroup modes=new RadioGroup(this);connectionTransport=modes;modes.setOrientation(RadioGroup.HORIZONTAL);for(int i=0;i<3;i++){RadioButton choice=new RadioButton(this);choice.setId(700+i);choice.setText(new String[]{"Wi-Fi","Bluetooth","USB-C"}[i]);choice.setTextColor(accent);choice.setTextSize(15);choice.setButtonTintList(android.content.res.ColorStateList.valueOf(accent));modes.addView(choice,new RadioGroup.LayoutParams(0,dp(64),1));}content.addView(modes,spaced(-1,dp(64)));
        modeHelp=label("",13,muted);content.addView(modeHelp,spaced(-1,-2));
        TextView hostCaption=label("IP-адрес ноутбука",13,muted),portCaption=label("Порт сервера",13,muted),btCaption=label("Адрес Bluetooth",13,muted);host=field("Например: 192.168.1.10",p.getString("host",""));port=field("47322",p.getString("port","47322"));port.setInputType(2);content.addView(hostCaption);content.addView(host,spaced(-1,dp(56)));content.addView(portCaption);content.addView(port,spaced(-1,dp(56)));
        btAddress=field("Выберите ноутбук кнопкой ниже",p.getString("bt",""));content.addView(btCaption);content.addView(btAddress,spaced(-1,dp(56)));
        Button paired=button("Выбрать сопряжённый ноутбук");content.addView(paired,spaced(-1,dp(48)));
        paired.setOnClickListener(v->{
            BluetoothAdapter adapter=BluetoothAdapter.getDefaultAdapter();
            if(adapter==null||!adapter.isEnabled()){startActivity(new Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS));return;}
            ArrayList<BluetoothDevice> devices=new ArrayList<>(adapter.getBondedDevices());String[] names=new String[devices.size()];for(int i=0;i<names.length;i++)names[i]=devices.get(i).getName()+" · "+devices.get(i).getAddress();
            if(names.length==0){startActivity(new Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS));return;}
            MenuSheet devicesMenu=new MenuSheet(this,appFont,"Bluetooth-устройства","Выберите ноутбук из сопряжённых устройств.");for(int i=0;i<devices.size();i++){final BluetoothDevice device=devices.get(i);devicesMenu.action(String.valueOf(device.getName()),device.getAddress(),()->{btAddress.setText(device.getAddress());devicesMenu.dismiss();});}devicesMenu.setPrimary("Сопрячь новое устройство",()->{devicesMenu.dismiss();startActivity(new Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS));});devicesMenu.show();
        });
        content.addView(label("Код сопряжения",13,muted));key=field("Код сопряжения с ноутбука",p.getString("key",""));key.setTransformationMethod(android.text.method.PasswordTransformationMethod.getInstance());content.addView(key,spaced(-1,dp(56)));connectionError=label("",13,AppTheme.rgb(255,172,140));connectionError.setVisibility(View.GONE);content.addView(connectionError,spaced(-1,-2));
        performance=label("Задержка: ожидаем соединение",12,muted);content.addView(performance,spaced(-1,-2));
        modes.check(700+selectedMode);modes.setOnCheckedChangeListener((group,id)->{if(id<700||id>702)return;int n=id-700;hostCaption.setVisibility(n==0?View.VISIBLE:View.GONE);portCaption.setVisibility(n==0?View.VISIBLE:View.GONE);btCaption.setVisibility(n==1?View.VISIBLE:View.GONE);host.setVisibility(n==0?View.VISIBLE:View.GONE);port.setVisibility(n==0?View.VISIBLE:View.GONE);btAddress.setVisibility(n==1?View.VISIBLE:View.GONE);paired.setVisibility(n==1?View.VISIBLE:View.GONE);modeHelp.setText(new String[]{"Введите адрес ноутбука. Планшет и ноутбук должны быть в одной сети.","Выберите сопряжённый ноутбук. Интернет и Bluetooth-модем не требуются.","Подключите кабель, включите отладку по USB и разрешите этот ноутбук на планшете."}[n]);});
        modes.clearCheck();modes.check(700+selectedMode);
        LinearLayout gestures=pages[2];
        toggle(gestures,"Инверсия прокрутки","Меняет направление движения двумя пальцами",p.getBoolean("inverse",false),on->{p.edit().putBoolean("inverse",on).apply();sendCommand("O",on?"1":"0");});
        toggle(gestures,"Плавное движение курсора","Добавляет сглаживание. Выключите для минимальной задержки, особенно по Bluetooth.",p.getBoolean("smooth",false),on->{p.edit().putBoolean("smooth",on).apply();sendCommand("L",on?"0":"1");});
        Button editGestures=button("Настроить свайпы и касания");gestures.addView(editGestures,spaced(-1,dp(64)));editGestures.setOnClickListener(v->{settings.dismiss();automation.gestures();});
        gestures.addView(label("9 переназначаемых жестов, готовые наборы и свои сочетания клавиш. Работают на тачпаде и в режиме пальцев поверх монитора.",13,muted),spaced(-1,-2));
        LinearLayout graphics=pages[3];
        Button drawingTools=button("Панель рисования и профили");graphics.addView(drawingTools,spaced(-1,dp(64)));drawingTools.setOnClickListener(v->{settings.dismiss();automation.drawing();});
        graphics.addView(label("Абсолютное положение пера, нажим, наклон и наведение. Откройте программу для рисования на компьютере; рабочая область ниже соответствует экрану ноутбука.",13,muted),spaced(-1,-2));
        toggle(graphics,"Игнорировать пальцы","Защита от случайных касаний ладонью",rejectPalm,on->{rejectPalm=on;p.edit().putBoolean("rejectPalm",on).apply();});
        toggle(graphics,"Чувствительность к нажиму","Если выключено — постоянный нажим",pressureEnabled,on->{pressureEnabled=on;p.edit().putBoolean("pressure",on).apply();});
        toggle(graphics,"Показывать след пера","Предпросмотр штриха на планшете",showInk,on->{showInk=on;p.edit().putBoolean("ink",on).apply();pad.invalidate();});
        Button clear=button("Очистить след на планшете");graphics.addView(clear,spaced(-1,dp(48)));clear.setOnClickListener(v->pad.clearInk());
        graphics.addView(label("Активный стилус передаёт нажим и наклон, если они поддерживаются устройством. По умолчанию рисование пальцем выключено.",12,muted),spaced(-1,-2));
        LinearLayout screen=pages[4];
        screen.addView(label("Картинка с компьютера и ввод пера передаются по USB. Для трансляции нужны подключённый кабель и разрешённая отладка по USB.",13,muted),spaced(-1,-2));
        toggle(screen,"Ввод поверх изображения","Выключите для использования только как монитора",screenInputEnabled,on->{screenInputEnabled=on;p.edit().putBoolean("screenInput",on).apply();sendCommand("R","0");if(screenRequested){modeButton.setText(screenFingerMode?"Пальцы":"Перо");pad.clearInk();}});
        screen.addView(label("Повтор экрана удобен для рисования стилусом. Второй монитор расширяет рабочий стол: окна можно перемещать на него в Linux. При отключении трансляции виртуальный монитор удаляется, окна возвращаются на основной экран.",13,muted),spaced(-1,-2));

        String[] sections={"Подключение","Тачпад и жесты","Стилус","Ввод на мониторе"};
        for(int i=0;i<4;i++){final int section=i+1;sheet.section(sections[i],()->{ViewGroup parent=(ViewGroup)pages[section].getParent();if(parent!=null)parent.removeView(pages[section]);sheet.body().addView(pages[section],new LinearLayout.LayoutParams(-1,-2));if(section==1){sheet.note("Параметры подключения используются после нажатия «Подключить». Остальные разделы не меняют соединение.");sheet.setPrimary("Подключить",()->{int mode=connectionTransport.getCheckedRadioButtonId()-700;String error="";if(key.getText().toString().trim().isEmpty())error="Введите код сопряжения с ноутбука";else if(mode==0&&host.getText().toString().trim().isEmpty())error="Введите IP-адрес ноутбука";else if(mode==1&&!BluetoothAdapter.checkBluetoothAddress(btAddress.getText().toString().trim()))error="Выберите Bluetooth-ноутбук";else if(mode==0)try{int value=Integer.parseInt(port.getText().toString());if(value<1||value>65535)error="Порт должен быть от 1 до 65535";}catch(Exception e){error="Введите числовой порт";}if(!error.isEmpty()){connectionError.setVisibility(View.VISIBLE);connectionError.setText(error);return;}connectionError.setVisibility(View.GONE);selectedMode=mode;connect();sheet.dismiss();});}});}
        sheet.section("Оформление",()->AppTheme.paletteMenu(this,appFont,sheet,()->{sheet.dismiss();getIntent().putExtra("appearance_return",true);recreate();}));
        sheet.section("Страницы и виджеты",()->deck.settingsContent(sheet,"pages"));
        sheet.section("Приложения",()->deck.settingsContent(sheet,"apps"));
        sheet.section("Таймеры",()->deck.settingsContent(sheet,"timers"));
        sheet.section("Макросы",()->automation.macroSettings(sheet));
        sheet.setOnDismissListener(d->{SharedPreferences saved=getSharedPreferences("connection",MODE_PRIVATE);host.setText(saved.getString("host",""));port.setText(saved.getString("port","47322"));btAddress.setText(saved.getString("bt",""));key.setText(saved.getString("key",""));connectionTransport.check(700+selectedMode);connectionError.setVisibility(View.GONE);});sheet.select(0);
    }
    public void showDeckForEditing(){setDeckMode(true);}
    public void openSettings(int section){flushMotion();sendCommand("R","0");((MenuSheet)settings).select(section);settings.show();}
    private void setDeckMode(boolean on){
        if(on&&screenRequested)stopScreen(false);
        flushMotion();sendCommand("R","0");deckMode=on;deckTools.setVisibility(on?View.VISIBLE:View.GONE);deckPageMarker.setVisibility(on?View.VISIBLE:View.GONE);preferences.edit().putBoolean("deckMode",on).apply();deck.setVisibility(on?View.VISIBLE:View.GONE);deck.setActive(on);pad.setVisibility(on?View.GONE:View.VISIBLE);
        modeButton.setText(on?"Перо":(drawingMode?"Тачпад":"Перо"));deckButton.setText(on?"Тачпад":"Deck");titleName.setText(on?deck.pageTitle():(drawingMode?"Графический планшет":"Тачпад"));updateModeLabel();
    }
    private void toggleInputMode(){
        if(deckMode){setDeckMode(false);setDrawingMode(true);return;}
        if(screenRequested){screenFingerMode=!screenFingerMode;screenInputEnabled=true;preferences.edit().putBoolean("screenFingers",screenFingerMode).putBoolean("screenInput",true).apply();sendCommand("R","0");modeButton.setText(screenFingerMode?"Пальцы":"Перо");miniMode.setText(screenFingerMode?"Ввод: тачпад":"Ввод: перо");pad.clearInk();updateModeLabel();}
        else setDrawingMode(!drawingMode);
    }
    private void setMonitorFullscreen(boolean expanded){
        monitorFullscreen=expanded&&screenRequested;
        if(mainBar!=null)mainBar.setVisibility(monitorFullscreen?View.GONE:View.VISIBLE);
        if(rootLayout!=null)rootLayout.setPadding(dp(monitorFullscreen?0:6),dp(monitorFullscreen?0:3),dp(monitorFullscreen?0:6),dp(monitorFullscreen?0:3));
        if(miniMode!=null)miniMode.setVisibility(screenRequested?View.VISIBLE:View.GONE);
        if(fullscreenButton!=null){fullscreenButton.setContentDescription(monitorFullscreen?"Выйти из полноэкранного режима":"Полноэкранный режим");fullscreenButton.invalidate();}
        applyFullscreen();updateVideoTransform();
    }
    private void updateModeLabel(){if(automation!=null)automation.showToolbar(drawingMode&&!deckMode&&(!screenRequested||!screenFingerMode));if(modePicker!=null)modePicker.setText("Режим ⌄");if(screenRequested&&miniMode!=null){miniMode.setVisibility(View.VISIBLE);miniMode.setText(screenFingerMode?"Ввод: тачпад":"Ввод: перо");miniMode.setContentDescription(screenFingerMode?"Сейчас ввод пальцами и жестами. Переключить на перо":"Сейчас ввод стилусом. Переключить на тачпад");}}
    private void chooseMode(int mode){if(mode==2){showScreenChoices();return;}if(screenRequested)stopScreen(false);if(mode==3)setDeckMode(true);else{if(deckMode)setDeckMode(false);setDrawingMode(mode==1);}updateModeLabel();}
    private void showModePicker(){MenuSheet menu=new MenuSheet(this,appFont,"Режим работы","Выберите, как использовать планшет. Подключение настраивается отдельно.");String[] names={"Тачпад","Графический планшет","Монитор по USB","Панель виджетов"},details={"Курсор, прокрутка и жесты пальцами","Рисование стилусом с нажимом и наклоном","Повтор экрана или расширение рабочего стола","Страницы с музыкой, приложениями и инструментами"};int current=screenRequested?2:deckMode?3:drawingMode?1:0;for(int i=0;i<4;i++){final int mode=i;menu.action((i==current?"● ":"")+names[i],details[i],()->{menu.dismiss();chooseMode(mode);});}menu.show();}
    private void showScreenChoices(){MenuSheet menu=new MenuSheet(this,appFont,"Монитор по USB","Эти действия запускают или останавливают трансляцию. Параметры пера и пальцев находятся в настройках.");menu.action("Повторить экран ноутбука","Показывать на планшете тот же экран. Подходит для рисования поверх изображения.",()->{menu.dismiss();startScreen("mirror");});menu.action("Добавить второй монитор","Расширить рабочий стол. На планшет можно переместить отдельные окна.",()->{menu.dismiss();startScreen("extend");});if(screenRequested)menu.action("Остановить трансляцию","Вернуться к управлению без изображения с ноутбука.",()->{menu.dismiss();stopScreen(false);});menu.closeAction("К режимам",this::showModePicker);menu.show();}
    private void updateVideoTransform(){
        if(videoView==null||pad==null||videoView.getWidth()<1||videoView.getHeight()<1)return;
        RectF area=pad.artboard();Matrix matrix=new Matrix();matrix.setScale(area.width()/videoView.getWidth(),area.height()/videoView.getHeight());matrix.postTranslate(area.left,area.top);videoView.setTransform(matrix);
    }
    private void startScreen(String mode){
        String code=key.getText().toString().trim();if(code.isEmpty()){status.setText("Укажите код ноутбука в настройках");return;}
        if(deckMode)setDeckMode(false);
        stopScreen(true);screenMode=mode;screenRequested=true;selectedMode=2;setDrawingMode(true);connect();
        screenControls.setVisibility(View.VISIBLE);miniMode.setText(screenFingerMode?"Пальцы":"Перо");
        screenButton.setText("Стоп");modeButton.setText(screenFingerMode?"Пальцы":"Перо");titleName.setText("Монитор");footer.setText("Подключение изображения по USB…");
        pad.setBackgroundColor(Color.TRANSPARENT);videoView.setVisibility(View.VISIBLE);pad.clearInk();updateVideoTransform();
        if(videoView.isAvailable())ui.postDelayed(()->{if(screenRequested)launchScreenPlayer();},120);updateModeLabel();
    }
    private void launchScreenPlayer(){
        if(!screenRequested||screenPlayer!=null||!videoView.isAvailable())return;
        final int epoch=++screenEpoch;videoFrames=0;videoStarted=0;
        screenPlayer=new ScreenPlayer(new Surface(videoView.getSurfaceTexture()),key.getText().toString().trim(),screenMode,new ScreenPlayer.Listener(){
            public void ready(int width,int height){ui.post(()->{if(epoch!=screenEpoch)return;displayAspect=(float)width/height;updateVideoTransform();pad.invalidate();});}
            public void rendered(long frames){ui.post(()->{if(epoch!=screenEpoch)return;videoFrames=frames;if(videoStarted==0)videoStarted=android.os.SystemClock.elapsedRealtime();long elapsed=Math.max(1,android.os.SystemClock.elapsedRealtime()-videoStarted);long fps=frames<=1?0:(frames-1)*1000/elapsed;footer.setText("USB · "+(screenMode.equals("extend")?"второй монитор":"повтор экрана")+" · 1920 × 1080"+(fps>0?" · "+fps+" кадр/с":""));});}
            public void failed(String reason){ui.post(()->{if(epoch!=screenEpoch)return;stopScreen(false);status.setText("Экран USB: "+reason);});}
        });
    }
    private void stopScreen(boolean keepRequested){
        screenEpoch++;if(screenPlayer!=null){screenPlayer.close();screenPlayer=null;}
        if(!keepRequested)screenRequested=false;
        setMonitorFullscreen(false);if(screenControls!=null)screenControls.setVisibility(View.GONE);
        if(videoView!=null&&!keepRequested)videoView.setVisibility(View.GONE);
        if(pad!=null){pad.setBackground(surface(panel,26));pad.invalidate();}
        if(screenButton!=null)screenButton.setText("Экран");
        if(modeButton!=null)modeButton.setText(drawingMode?"Тачпад":"Перо");
        if(titleName!=null)titleName.setText(drawingMode?"Графический планшет":"Тачпад");
        if(footer!=null)footer.setText(drawingMode?"Перо · нажим и наклон":"2 пальца · прокрутка     3 / 4 · рабочие столы");
        flushMotion();sendCommand("R","0");updateModeLabel();
    }
    private void resetConnectionState(){connected=false;connectionEpoch++;synchronized(outbound){outbound.clear();drainScheduled=false;}lastPenState="";}
    private void closeTransport(){if(supervisor!=null)supervisor.drop();resetConnectionState();}
    String automationAppName(){return deck.automationAppName;}
    AutomationHub automationHub(){return automation;}
    android.graphics.drawable.Drawable automationSurface(){return surface(panel,16);}
    private void syncGestureBindings(){if(automation!=null)sendCommand("V",android.util.Base64.encodeToString(automation.gestureBindings().toString().getBytes(StandardCharsets.UTF_8),android.util.Base64.NO_WRAP));}
    private void connect(){
        String h=host.getText().toString().trim(),k=key.getText().toString().trim(),bt=btAddress.getText().toString().trim();int pt=47322;
        try{pt=Integer.parseInt(port.getText().toString().trim());if(pt<1||pt>65535)throw new Exception();}catch(Exception e){status.setText("Проверьте порт в настройках");return;}
        if(k.isEmpty()){status.setText("Введите код сопряжения");return;}
        SharedPreferences.Editor edit=preferences.edit().putString("host",h).putString("port",String.valueOf(pt)).putString("key",k).putString("bt",bt).putInt("mode",selectedMode);
        if(selectedMode!=2)edit.putInt("wirelessMode",selectedMode);edit.apply();int wireless=preferences.getInt("wirelessMode",BluetoothAdapter.checkBluetoothAddress(bt)?1:2);
        if(wireless==1&&!BluetoothAdapter.checkBluetoothAddress(bt)||wireless==0&&h.isEmpty())wireless=2;
        status.setText("Проверка USB-C · приоритетное подключение");supervisor.configure(new ConnectionSupervisor.Config(h,k,bt,pt,wireless));if(connected)status.setText("● "+bluetoothTransport+" · подключено");
    }
    private void readReplies(BufferedReader reader,int epoch) {
        try {String line;while((line=reader.readLine())!=null && epoch==connectionEpoch){
            String[] parts=line.split("\\|");
            if(parts.length==2 && parts[0].equals("PONG")) {
                lastPong=android.os.SystemClock.elapsedRealtime();long delay=lastPong-Long.parseLong(parts[1]);rtt=delay;android.util.Log.d("TabletPad","RTT "+delay+" ms "+bluetoothTransport);
                synchronized(rttSamples){rttSamples.add(delay);while(rttSamples.size()>60)rttSamples.removeFirst();}
                ui.post(()->{if(performance!=null)performance.setText("Задержка туда-обратно: "+delay+" мс · "+bluetoothTransport);});
            } else if(parts.length==2 && parts[0].equals("DECK")) {
                org.json.JSONObject response=new org.json.JSONObject(new String(android.util.Base64.decode(parts[1],0),StandardCharsets.UTF_8));
                ui.post(()->{if(automation!=null)automation.receive(response);if(deck!=null)deck.receive(response);});
            } else if(parts.length==3 && parts[0].equals("DISPLAY")) {
                float aspect=Float.parseFloat(parts[1])/Float.parseFloat(parts[2]);
                if(aspect>.2f && aspect<8)ui.post(()->{if(!screenRequested){displayAspect=aspect;pad.invalidate();}});
            }
        }}catch(Exception ignored){}
        if(supervisor!=null)supervisor.dropReader(reader);
    }
    private void sendPayload(String body) {enqueuePayload(body,false);}
    private void enqueuePayload(String body,boolean motion) {
        if(!connected)return;
        synchronized(outbound){
            if(motion && !outbound.isEmpty() && outbound.peekLast().motion)outbound.removeLast();
            outbound.add(new Frame(body,motion));
            if(drainScheduled)return;drainScheduled=true;
        }
        final int epoch=connectionEpoch;final OutputStream stream=output;final String token=secret;
        sender.execute(()->{
            try {
                while(connected&&epoch==connectionEpoch){
                    StringBuilder batch=new StringBuilder();
                    synchronized(outbound){
                        for(int i=0;i<8 && !outbound.isEmpty();i++){Frame f=outbound.removeFirst();batch.append(token).append('|').append(++sequence).append('|').append(f.body).append('\n');}
                        if(batch.length()==0){drainScheduled=false;return;}
                    }
                    stream.write(batch.toString().getBytes(StandardCharsets.US_ASCII));stream.flush();
                }
            }catch(Exception e){if(supervisor!=null)supervisor.dropOutput(stream);}
            synchronized(outbound){drainScheduled=false;}
        });
    }
    private void frameMotion(String body) {
        // Send immediately; the writer replaces queued stale motion frames.
        enqueuePayload(body,true);
    }
    private void flushMotion(){if(pendingMotion!=null){String latest=pendingMotion;pendingMotion=null;enqueuePayload(latest,true);}}
    private void sendCommand(String type,String value) {sendPayload(type+"|"+value);}
    private void sendText(String text) {
        for(int start=0;start<text.length();) {
            int end=Math.min(start+80,text.length());if(end<text.length() && Character.isHighSurrogate(text.charAt(end-1)))end--;
            sendCommand("T",android.util.Base64.encodeToString(text.substring(start,end).getBytes(StandardCharsets.UTF_8),android.util.Base64.NO_WRAP));start=end;
        }
    }
    private void send(MotionEvent event) {
        int action=event.getActionMasked();if(action!=0&&action!=1&&action!=2&&action!=3&&action!=5&&action!=6)return;
        StringBuilder b=new StringBuilder();b.append(action).append('|').append(event.getActionIndex()).append('|').append(event.getPointerCount());
        boolean multi=event.getPointerCount()>=3;
        for(int i=0;i<event.getPointerCount();i++)b.append('|').append(event.getPointerId(i)).append(',').append(Math.round(event.getX(i)*(multi?12000f/pad.getWidth():1))).append(',').append(Math.round(event.getY(i)*(multi?7500f/pad.getHeight():1)));
        if(action==2)frameMotion(b.toString());else{flushMotion();sendPayload(b.toString());}
    }
    @Override protected void onSaveInstanceState(Bundle b) {
        b.putBoolean("deckMode",deckMode);
        b.putBoolean("monitorFullscreen",monitorFullscreen);b.putBoolean("screenActive",screenRequested);b.putString("screenMode",screenMode);
        b.putBoolean("keyboardOpen",keyboard.getVisibility()==View.VISIBLE);b.putString("typedText",typing.getText().toString());super.onSaveInstanceState(b);
    }
    @Override protected void onResume(){super.onResume();if(deck!=null&&deckMode)deck.setActive(true);}
    @Override protected void onPause() {if(deck!=null)deck.setActive(false);flushMotion();if(connected)sendCommand("R","0");super.onPause();}
    @Override protected void onStop(){super.onStop();if(!isChangingConfigurations()&&screenRequested)stopScreen(false);}
    @Override protected void onDestroy() {stopScreen(false);ui.removeCallbacksAndMessages(null);if(supervisor!=null)supervisor.close();closeTransport();if(automation!=null)automation.close();sender.shutdownNow();if(settings!=null)settings.dismiss();if(deck!=null)deck.close();super.onDestroy();}
    private class ExpandButton extends View {
        final Paint p=new Paint(3);
        ExpandButton(Context c){super(c);setClickable(true);setBackground(surface(AppTheme.argb(220,37,31,23),12));}
        protected void onDraw(Canvas c){
            float cx=getWidth()/2f,cy=getHeight()/2f;p.setColor(accent);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(1.7f));p.setStrokeCap(Paint.Cap.ROUND);
            for(int sx:new int[]{-1,1})for(int sy:new int[]{-1,1}){
                float r=dp(monitorFullscreen?4:10),length=dp(6),x=cx+sx*r,y=cy+sy*r,dir=monitorFullscreen?1:-1;
                c.drawLine(x,y,x+sx*length*dir,y,p);c.drawLine(x,y,x,y+sy*length*dir,p);
            }
        }
    }
    private class IconButton extends View {
        private Paint p=new Paint(3);private boolean gear;
        IconButton(Context c,boolean g){super(c);gear=g;setBackground(surface(panel,14));setClickable(true);}
        protected void onDraw(Canvas c) {
            float cx=getWidth()/2f,cy=getHeight()/2f;
p.setColor(accent);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(1.7f));
            if(gear) {c.drawCircle(cx,cy,dp(8),p);c.drawCircle(cx,cy,dp(3),p);for(int a=0;a<8;a++){double t=a*Math.PI/4;c.drawLine(cx+(float)Math.cos(t)*dp(8),cy+(float)Math.sin(t)*dp(8),cx+(float)Math.cos(t)*dp(12),cy+(float)Math.sin(t)*dp(12),p);}}
            else {c.drawRoundRect(cx-dp(14),cy-dp(10),cx+dp(14),cy+dp(10),dp(3),dp(3),p);p.setStyle(Paint.Style.FILL);for(int x=-8;x<=8;x+=8)for(int y=-4;y<=2;y+=6)c.drawCircle(cx+dp(x),cy+dp(y),dp(1),p);c.drawRect(cx-dp(6),cy+dp(5),cx+dp(6),cy+dp(6),p);}
        }
    }
    private class Pad extends View {
        private final Paint paint = new Paint(3);
        private float[] touches = new float[0];
        private final ArrayDeque<float[]> ink=new ArrayDeque<>();
        private float lastX=-1,lastY=-1,penX=-1,penY=-1,penPressure=0;
        void clearInk(){ink.clear();lastX=-1;lastY=-1;penX=-1;penY=-1;invalidate();}
        RectF artboard(){
            float w=getWidth()-dp(screenRequested?0:8),h=getHeight()-dp(screenRequested?0:8);if(w<1||h<1)return new RectF(0,0,1,1);
            if(w/h>displayAspect)w=h*displayAspect;else h=w/displayAspect;
            return new RectF((getWidth()-w)/2,(getHeight()-h)/2,(getWidth()+w)/2,(getHeight()+h)/2);
        }
        private boolean fingerGesture;
        private boolean fingerEvent(MotionEvent event){
            if(event.getToolType(0)!=MotionEvent.TOOL_TYPE_FINGER)return true;
            int action=event.getActionMasked();RectF board=artboard();
            if(action==MotionEvent.ACTION_DOWN)fingerGesture=board.contains(event.getX(),event.getY());
            if(!fingerGesture)return true;
            StringBuilder b=new StringBuilder("B|");b.append(action).append(',').append(event.getActionIndex()).append(',').append(event.getPointerCount());
            for(int i=0;i<event.getPointerCount();i++){float nx=Math.max(0,Math.min(1,(event.getX(i)-board.left)/board.width())),ny=Math.max(0,Math.min(1,(event.getY(i)-board.top)/board.height()));b.append(',').append(event.getPointerId(i)).append(',').append(Math.round(nx*12000)).append(',').append(Math.round(ny*7500));}
            if(action==MotionEvent.ACTION_MOVE)frameMotion(b.toString());else{flushMotion();sendPayload(b.toString());}
            if(action==MotionEvent.ACTION_UP||action==MotionEvent.ACTION_CANCEL)fingerGesture=false;
            return true;
        }
        private boolean penEvent(MotionEvent event){
            int index=-1;
            for(int i=0;i<event.getPointerCount();i++){int tool=event.getToolType(i);if(tool==MotionEvent.TOOL_TYPE_STYLUS||tool==MotionEvent.TOOL_TYPE_ERASER){index=i;break;}}
            if(index<0){if(rejectPalm)return true;index=0;}
            int action=event.getActionMasked();boolean proximity=action!=MotionEvent.ACTION_HOVER_EXIT && action!=MotionEvent.ACTION_CANCEL;
            boolean down=action==MotionEvent.ACTION_DOWN||action==MotionEvent.ACTION_MOVE||action==MotionEvent.ACTION_POINTER_DOWN;
            RectF board=artboard();float x=event.getX(index),y=event.getY(index);
            if(!board.contains(x,y))down=false;
            float nx=Math.max(0,Math.min(1,(x-board.left)/board.width())),ny=Math.max(0,Math.min(1,(y-board.top)/board.height()));
            float pressure=down?(pressureEnabled?Math.max(.001f,Math.min(1,event.getPressure(index))):1):0;
            float tilt=event.getAxisValue(MotionEvent.AXIS_TILT,index),orientation=event.getOrientation(index);
            int tx=Math.round((float)(Math.sin(orientation)*tilt*180/Math.PI)),ty=Math.round((float)(-Math.cos(orientation)*tilt*180/Math.PI));
            int eraser=event.getToolType(index)==MotionEvent.TOOL_TYPE_ERASER?1:0;
            String state=(proximity?1:0)+","+(down?1:0)+","+event.getButtonState()+","+eraser;
            String body="P|"+Math.round(nx*12000)+","+Math.round(ny*7500)+","+Math.round(pressure*4095)+","+tx+","+ty+","+state;
            boolean motion=(action==MotionEvent.ACTION_MOVE||action==MotionEvent.ACTION_HOVER_MOVE)&&state.equals(lastPenState);
            if(motion)frameMotion(body);else{flushMotion();sendPayload(body);}lastPenState=state;
            penX=proximity?nx:-1;penY=proximity?ny:-1;penPressure=pressure;
            if(down){
                if(lastX>=0){ink.add(new float[]{lastX,lastY,nx,ny,pressure});while(ink.size()>1600)ink.removeFirst();}
                lastX=nx;lastY=ny;
            }else{lastX=-1;lastY=-1;}
            if(!screenRequested)footer.setText(down?"Перо · нажим "+Math.round(pressure*100)+"%":"Перо · наведите стилус на рабочую область");invalidate();return true;
        }
        @Override public boolean onHoverEvent(MotionEvent event){return screenRequested&&(!screenInputEnabled||screenFingerMode)?true:(drawingMode?penEvent(event):super.onHoverEvent(event));}
        Pad(Context context) {
            super(context); setBackground(surface(panel,26));
            setClipToOutline(true);
        }
        @Override public boolean onTouchEvent(MotionEvent event) {
            if(screenRequested&&!screenInputEnabled)return true;
            if(screenRequested&&screenFingerMode)return fingerEvent(event);
            if(drawingMode)return penEvent(event);
            send(event);
            int action=event.getActionMasked();
            if(action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_CANCEL) touches=new float[0];
            else {
                touches=new float[event.getPointerCount()*2];
                for(int i=0;i<event.getPointerCount();i++) { touches[i*2]=event.getX(i); touches[i*2+1]=event.getY(i); }
            }
            invalidate(); return true;
        }
        private void centered(Canvas c,String text,float y,int size,int color) {
            paint.setTextSize(dp(size)); paint.setColor(color); paint.setTypeface(appFont);
            c.drawText(text,(getWidth()-paint.measureText(text))/2,y,paint);
        }
        @Override protected void onDraw(Canvas c) {
            super.onDraw(c);
            if(drawingMode){
                RectF board=artboard();paint.setStyle(Paint.Style.FILL);paint.setColor(panel);if(!screenRequested)c.drawRoundRect(board,dp(14),dp(14),paint);
                paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(dp(1));paint.setColor(AppTheme.rgb(79,69,57));c.drawRoundRect(board,dp(14),dp(14),paint);paint.setStyle(Paint.Style.FILL);
                int save=c.save();c.clipRect(board);
                if(!screenRequested&&ink.isEmpty()&&board.height()>dp(90)){centered(c,"Рабочая область пера",board.centerY(),16,muted);centered(c,"Нажим · наклон · защита от ладони",board.centerY()+dp(27),12,muted);}
                if(showInk&&!screenRequested){paint.setStrokeCap(Paint.Cap.ROUND);paint.setColor(accent);for(float[] line:ink){paint.setStrokeWidth(dp(1+line[4]*4));c.drawLine(board.left+line[0]*board.width(),board.top+line[1]*board.height(),board.left+line[2]*board.width(),board.top+line[3]*board.height(),paint);}}
                if(penX>=0){paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(dp(1.5f));paint.setColor(accent);c.drawCircle(board.left+penX*board.width(),board.top+penY*board.height(),dp(5+penPressure*8),paint);paint.setStyle(Paint.Style.FILL);}
                c.restoreToCount(save);return;
            }
            paint.setColor(AppTheme.rgb(59,52,43));
            for(int x=dp(24);x<getWidth();x+=dp(28)) for(int y=dp(24);y<getHeight();y+=dp(28)) c.drawCircle(x,y,dp(1),paint);
            float cx=getWidth()/2f,cy=getHeight()/2f;
            if(getHeight()<dp(190)) {
                centered(c,"Проводите пальцем",cy+dp(4),13,muted);
                for(int i=0;i<touches.length;i+=2) {
                    paint.setColor(AppTheme.argb(40,246,188,112));c.drawCircle(touches[i],touches[i+1],dp(26),paint);
                    paint.setColor(accent);c.drawCircle(touches[i],touches[i+1],dp(6),paint);
                }
                return;
            }
            paint.setColor(AppTheme.rgb(59,52,43)); c.drawCircle(cx,cy-dp(40),dp(35),paint);
            paint.setColor(accent); paint.setStyle(Paint.Style.STROKE); paint.setStrokeWidth(dp(2));
            c.drawRoundRect(cx-dp(13),cy-dp(59),cx+dp(13),cy-dp(21),dp(9),dp(9),paint);
            c.drawLine(cx,cy-dp(52),cx,cy-dp(42),paint); paint.setStyle(Paint.Style.FILL);
            centered(c,"Пространство для движения",cy+dp(19),18,AppTheme.parseColor("#ede0d4"));
            centered(c,"Коснитесь экрана и начните движение",cy+dp(46),13,muted);
            for(int i=0;i<touches.length;i+=2) {
                paint.setColor(AppTheme.argb(40,246,188,112)); c.drawCircle(touches[i],touches[i+1],dp(30),paint);
                paint.setColor(accent); c.drawCircle(touches[i],touches[i+1],dp(7),paint);
            }
        }
    }
}
