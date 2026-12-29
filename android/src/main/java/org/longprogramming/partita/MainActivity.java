package org.longprogramming.partita;

import android.app.*;
import android.content.*;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.text.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.IntConsumer;
import org.json.*;

public final class MainActivity extends Activity {
    private int INK=0xff163e37, GOLD=0xffffd38d, MUTED=0xff57706a, LIGHT=0xfff9f8ef,
            PAPER=0xfffffef9, GREEN=0xff20634f, accent=0xffe0ece5,theme,appearanceMode;
    private ConcertService service;
    private LinearLayout root, options;
    private TextView engine,title,subtitle,decision,play,elapsed,length,status,form,instrument,
            tempo,seed,preset,star,queue,method;
    private Switch saver,continuous;
    private Roll roll;
    private ImageButton cast;
    private SeekBar slider;
    private boolean dragging, updating;
    private byte[] export;
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final ServiceConnection connection=new ServiceConnection() {
        public void onServiceConnected(ComponentName name,IBinder b) {
            service=((ConcertService.Link)b).get();
            service.listener=MainActivity.this::refresh;
            Music.progress=MainActivity.this::queueInfo;
            refresh();
        }
        public void onServiceDisconnected(ComponentName name) { service=null; }
    };
    @Override protected void onStart() {
        super.onStart();
        IntentFilter power = new IntentFilter(Intent.ACTION_POWER_CONNECTED);
        power.addAction(Intent.ACTION_POWER_DISCONNECTED);
        if (Build.VERSION.SDK_INT>=33) registerReceiver(powerChanged,power,RECEIVER_NOT_EXPORTED);
        else registerReceiver(powerChanged,power);
        bindService(new Intent(this,ConcertService.class),connection,BIND_AUTO_CREATE);
    }
    @Override protected void onStop() {
        if (service!=null) { service.savePosition(); service.listener=null; }
        Music.progress=null;
        service=null;
        handler.removeCallbacks(pulse);
        unregisterReceiver(powerChanged);
        unbindService(connection);
        super.onStop();
    }
    private int dp(float n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    private GradientDrawable box(int color,int radius) {
        GradientDrawable b=new GradientDrawable();
        b.setCornerRadius(dp(radius)); b.setColor(color);
        return b;
    }
    private void add(LinearLayout parent, View v, int height, float weight) {
        boolean row=parent.getOrientation()==LinearLayout.HORIZONTAL;
        parent.addView(v,new LinearLayout.LayoutParams(row?(weight==0?-2:0):-1,height<0?-2:dp(height),weight));
    }
    private LinearLayout group(LinearLayout parent,boolean row,int pad,float weight) {
        LinearLayout l=new LinearLayout(this);
        l.setOrientation(row?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        l.setPadding(dp(pad),dp(pad),dp(pad),dp(pad));
        if (parent!=null) add(parent,l,-1,weight);
        return l;
    }
    private void gap(LinearLayout parent,int size) {
        parent.addView(new Space(this),dp(size),dp(size));
    }
    private TextView text(LinearLayout parent,String label,int size,int color,float w) {
        TextView v=new TextView(this);
        v.setText(label); v.setTextSize(size); v.setTextColor(color);
        v.setGravity(Gravity.CENTER_VERTICAL);
        add(parent,v,-1,w);
        return v;
    }
    private TextView button(LinearLayout p,String label,float w,Runnable action) {
        TextView v=text(p,label,15,GREEN,w);
        v.setGravity(Gravity.CENTER);
        v.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        v.setPadding(dp(8),0,dp(8),0);
        v.setMinHeight(dp(48)); v.setMinWidth(dp(48));
        v.setBackgroundResource(android.R.drawable.list_selector_background);
        v.setOnClickListener(x -> { if (service!=null) action.run(); });
        return v;
    }
    private TextView field(LinearLayout row,String caption,Runnable action) {
        LinearLayout box=group(row,false,12,1);
        box.setBackground(box(PAPER,14));
        text(box,caption,11,MUTED,0).setLetterSpacing(.1f);
        LinearLayout line=group(box,true,0,0);
        TextView value=text(line,"—",16,INK,1);
        value.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        text(line,"⌄",16,MUTED,0);
        box.setOnClickListener(v -> { if (ready()) action.run(); });
        return value;
    }
    private boolean ready() { return service!=null && service.catalog!=null && !service.importing; }
    private Switch toggle(LinearLayout parent,String name,String key) {
        Switch sw=new Switch(this);
        sw.setText(name); sw.setTextColor(INK); sw.setTextSize(16);
        add(parent,sw,48,0);
        sw.setOnCheckedChangeListener((v,on) -> {
            if (updating || service==null) return;
            service.prefs.edit().putBoolean(key,on).apply();
            service.planNext();
            if (key.equals("saver")) {
                FillJob.schedule(this,service.choice);
                queueInfo();
            }
        });
        return sw;
    }

    @Override protected void onCreate(Bundle state) {
        appearanceMode=Music.prefs(this).getInt("theme",-1);
        int night=getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK;
        theme=appearanceMode<0 ? (night==Configuration.UI_MODE_NIGHT_YES?1:0) : appearanceMode;
        if (theme!=0) {
            setTheme(theme==2?R.style.PartitaBlack:R.style.PartitaDark);
            INK=0xffedf8f0;
            MUTED=0xffa0beb5;
            GREEN=0xffa0e6cb;
            PAPER=theme==2?0xff101010:0xff20342f;
            accent=0xff234b41;
        }
        super.onCreate(state);
        ScrollView scroll=new ScrollView(this);
        scroll.setVerticalScrollBarEnabled(false);
        scroll.setOnApplyWindowInsetsListener((v,i) -> {
            v.setPadding(i.getSystemWindowInsetLeft(),i.getSystemWindowInsetTop(),
                    i.getSystemWindowInsetRight(),i.getSystemWindowInsetBottom());
            return i.consumeSystemWindowInsets();
        });
        if (Build.VERSION.SDK_INT>=30) getWindow().setDecorFitsSystemWindows(false);
        root=group(null,false,18,0);
        root.setPadding(dp(18),dp(6),dp(18),dp(24));
        scroll.addView(root);
        setContentView(scroll);
        LinearLayout top=group(root,true,0,0);
        ImageView logo=new ImageView(this);
        logo.setImageResource(R.drawable.partita);
        top.addView(logo,dp(34),dp(34));
        gap(top,10);
        TextView brand=text(top,"Partita",27,INK,1);
        brand.setTypeface(Typeface.SERIF);
        brand.setMaxLines(1);
        brand.setAutoSizeTextTypeUniformWithConfiguration(15,27,1,android.util.TypedValue.COMPLEX_UNIT_SP);
        button(top,"Classics",0,this::classics);
        cast=new ImageButton(this);
        cast.setId(R.id.cast_output);
        cast.setBackgroundResource(android.R.drawable.list_selector_background);
        cast.setScaleType(ImageView.ScaleType.CENTER);
        cast.setColorFilter(GREEN);
        showCast(null);
        cast.setOnClickListener(v -> {
            if (service==null) return;
            if (service.remote!=null) service.disconnect(null);
            else if (service.busy || service.score==null) toast("Wait for the current piece to finish composing.");
            else Casting.choose(this,service);
        });
        top.addView(cast,dp(48),dp(48));
        TextView more=button(top,"⋮",0,this::more);
        more.setTextSize(27);
        more.setContentDescription("More options");
        gap(root,10);
        LinearLayout card=group(root,false,18,0);
        card.setBackground(box(theme==2?Color.BLACK:0xff163e37,23));
        card.setPadding(dp(18),dp(5),dp(18),dp(16));
        LinearLayout line=group(card,true,0,0);
        engine=button(line,"Studio variations   ▾",1,this::engines);
        engine.setTextColor(GOLD); engine.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
        engine.setPadding(0,0,0,0);
        star=button(line,"☆",0,this::save);
        star.setTextSize(28); star.setTextColor(GOLD);
        star.setContentDescription("Save to Classics");
        title=text(card,"Composing…",28,LIGHT,0); title.setTypeface(Typeface.SERIF);
        subtitle=text(card,"",14,0xffc3dcd3,0);
        gap(card,14);
        roll=new Roll(this);
        roll.seek=f -> { if (ready()) service.seek((int)(f*service.length())); };
        add(card,roll,117,0);
        gap(card,12);
        decision=text(card,"",13,0xffc3dcd3,0);
        decision.setSingleLine(); decision.setEllipsize(TextUtils.TruncateAt.END);
        LinearLayout time=group(root,true,0,0);
        elapsed=text(time,"0:00",13,MUTED,0);
        slider=new SeekBar(this);
        slider.setMax(10000); slider.setContentDescription("Playback position");
        add(time,slider,48,1);
        length=text(time,"0:00",13,MUTED,0);
        slider.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar bar) { dragging=true; }
            public void onStopTrackingTouch(SeekBar bar) {
                dragging=false;
                if (ready()) service.seek(Math.round(service.length()*(bar.getProgress()/10000f)));
            }
            public void onProgressChanged(SeekBar b,int n,boolean user) {
                if (user && ready()) {
                    showPosition(n/10000f);
                    if (!dragging) service.seek((int)(service.length()*(n/10000f)));
                }
            }
        });
        LinearLayout transport=group(root,true,0,0);
        button(transport,"Restart",1,() -> service.seek(0));
        play=button(transport,"Play",1.2f,() -> {
            if (service.error!=null && service.length()==0) service.select(service.choice);
            else if (service.playing) service.pause(); else service.play();
        });
        play.setBackground(box(0xff20634f,32)); play.setTextColor(LIGHT); play.setMinHeight(dp(55));
        play.setTextSize(18);
        button(transport,"New piece",1,() -> { if (!service.busy) service.next(service.playing); });
        status=text(root,"",14,theme==0?0xff963e29:0xffffb5a1,0);
        method=text(root,"",14,MUTED,0);
        method.setPadding(dp(10),0,dp(10),dp(5));
        method.setVisibility(View.GONE);
        gap(root,11);
        options=group(root,true,0,0);
        form=field(options,"FORM",() -> choose("forms","Form",service.choice.form,true,
                n -> edit(s -> { s.form=n; s.tempo=0; })));
        gap(options,10);
        preset=field(options,"CONCERT",() -> choose("presets","Concert · weighted choices",
                service.choice.preset,false,n -> edit(s -> { s.preset=n; s.form=-1; s.instrument=-1; s.tempo=0; })));
        LinearLayout pair=group(root,true,0,0);
        pair.setPadding(0,dp(10),0,0);
        instrument=field(pair,"INSTRUMENT",() -> choose("instruments","Instrument",service.choice.instrument,
                true,n -> edit(s -> s.instrument=n)));
        gap(pair,10);
        seed=field(pair,"SEED",() -> number(false));
        LinearLayout footer=group(root,true,0,0);
        footer.setPadding(0,dp(10),0,0);
        tempo=field(footer,"TEMPO",() -> number(true));
        gap(footer,10);
        button(footer,"Sound",1,this::soundMenu).setBackground(box(accent,15));
        gap(footer,6);
        button(footer,"Export",1,this::exportMenu).setBackground(box(accent,15));
        gap(root,5);
        continuous=toggle(root,"Continuous play","continuous");
        saver=toggle(root,"Battery saver","saver");
        queue=text(root,"",14,MUTED,0);
        queue.setOnClickListener(v -> { if (ready()) queueMenu(); });
        queue.setMinHeight(dp(48));
    }
    private String clock(int ms) { return String.format(Locale.ROOT,"%d:%02d",ms/60000,ms/1000%60); }
    private void showPosition(float fraction) {
        JSONObject score=service.score;
        if (score==null) return;
        elapsed.setText(clock((int)(fraction*service.length())));
        JSONArray bars=score.optJSONArray("bars");
        int bar=Math.min(bars.length()-1,(int)(fraction*bars.length()));
        String label="Bar "+(bar+1)+"    /    "+bars.optString(bar);
        if (!label.contentEquals(decision.getText())) decision.setText(label);
        roll.display(score,fraction);
    }
    private final Runnable pulse=new Runnable() {
        @Override public void run() {
            if (service==null || service.busy) return;
            if (!dragging) {
                float f=Math.min(1f,service.position()/(float)Math.max(1,service.length()));
                slider.setProgress((int)(f*10000));
                showPosition(f);
            }
            if (service.playing) handler.postDelayed(this,150);
        }
    };
    private void showCast(RemoteOutput output) {
        boolean connected=output!=null;
        int icon=connected ? R.drawable.cast_connected : R.drawable.cast;
        String label=connected ? getString(R.string.stop_casting,output.name()) : getString(R.string.cast);
        cast.setImageResource(icon);
        cast.setContentDescription(label);
        cast.setTooltipText(label);
        cast.setSelected(connected);
    }
    private void refresh() {
        ConcertService c=service;
        if (c==null) return;
        updating=true;
        saver.setChecked(c.prefs.getBoolean("saver",false));
        continuous.setChecked(c.prefs.getBoolean("continuous",false));
        updating=false;
        showCast(c.remote);
        String notice=c.error;
        if (notice==null && c.remote!=null) notice="Casting to "+c.remote.name();
        status.setText(notice);
        status.setVisibility(notice==null?View.GONE:View.VISIBLE);
        Selection s=c.choice;
        engine.setText(getString(R.string.composer,modeLabel(s.mode)));
        play.setEnabled(!c.busy);
        play.setText(c.busy?"Wait…":c.error!=null && c.length()==0?"Retry":c.playing?"Ⅱ   Pause":"▶   Play");
        slider.setEnabled(!c.busy);
        options.setVisibility(s.mode<2?View.VISIBLE:View.GONE);
        seed.setText(String.valueOf(s.seed));
        if (c.catalog!=null) {
            String description=label("descriptions",s.mode);
            method.setText(description);
            method.setVisibility(description.isEmpty()?View.GONE:View.VISIBLE);
            form.setText(s.form<0?"Weighted":label("forms",s.form));
            instrument.setText(s.instrument<0?(s.mode<2?"Weighted":"Auto"):label("instruments",s.instrument));
            preset.setText(label("presets",s.preset));
        }
        if (c.busy) {
            title.setText(c.importing?"Reading disc…":"Composing…");
            subtitle.setText(c.importing?"Checking the US edition":"Seed "+s.seed);
            roll.setVisibility(View.INVISIBLE);
            decision.setText("");
        } else if (c.score!=null) {
            JSONObject score=c.score;
            title.setText(score.optString("title"));
            int bars=score.optJSONArray("bars").length();
            subtitle.setText(getResources().getQuantityString(R.plurals.info,bars,
                    label("instruments",score.optInt("inst")),bars,c.performedBpm));
            tempo.setText(getString(R.string.tempo,c.performedBpm));
            length.setText(clock(c.length()));
            roll.setVisibility(View.VISIBLE);
            star.setText(findClassic(classicList(),s)>=0?"★":"☆");
        } else title.setText(R.string.unavailable);
        queueInfo();
        handler.removeCallbacks(pulse);
        pulse.run();
        startImport();
    }
    private final BroadcastReceiver powerChanged=new BroadcastReceiver() {
        @Override public void onReceive(Context c,Intent intent) { queueInfo(); }
    };
    private void queueInfo() {
        if (service==null) return;
        if (!saver.isChecked()) {
            queue.setText(R.string.saver_off);
            return;
        }
        JSONArray a=Music.queue(this);
        String detail=Music.full(this)?"Ready":Music.charging(this)?"Charging queue":"Waiting for charge";
        String msg=service.prefs.getString("issue",detail)+" · "+Music.hours(this)+" h";
        queue.setText(getResources().getQuantityString(R.plurals.queue_info,a.length(),msg,a.length(),Music.duration(a)/60000,
                a.length()==0?"On battery this piece will repeat. Tap for details.":
                        "New piece uses saved scores on battery. Tap for details."));
    }
    private void queueMenu() {
        int[] choices={2,4,8,12};
        int current=0;
        for (int i=0;i<choices.length;i++) if (choices[i]==Music.hours(this)) current=i;
        new AlertDialog.Builder(this).setTitle("Music to prepare on charge")
            .setSingleChoiceItems(new String[]{"2 hours","4 hours","8 hours","12 hours"},current,(d,i) -> {
                d.dismiss();
                if (!ready()) return;
                service.prefs.edit().putInt("hours",choices[i]).apply();
                Music.trim(this);
                saver.setChecked(true);
                FillJob.schedule(this,service.choice);
                queueInfo();
                service.planNext();
            }).setNeutralButton("Refresh queue",(d,i) -> {
                if (!ready()) return;
                Music.reset(this);
                saver.setChecked(true);
                FillJob.schedule(this,service.choice);
                service.planNext();
                queueInfo();
            }).setNegativeButton("Cancel",null).show();
    }
    private void history() {
        JSONArray heard=Music.history(this);
        if (heard.length()==0) { toast("Played pieces will appear here."); return; }
        String[] names=new String[heard.length()];
        for (int i=0;i<names.length;i++) {
            JSONObject item=heard.optJSONObject(i);
            names[i]=item.optString("title")+" · #"+item.optInt("seed")+"\n"+item.optString("composer")+" · "+
                android.text.format.DateUtils.formatDateTime(this,item.optLong("time"),
                    android.text.format.DateUtils.FORMAT_SHOW_DATE | android.text.format.DateUtils.FORMAT_SHOW_TIME);
        }
        new AlertDialog.Builder(this).setTitle("Listening history").setItems(names,(d,i) -> {
            if (ready()) service.replay(heard.optJSONObject(i).optString("key"));
        }).setNegativeButton("Close",null).setNeutralButton("Clear…",(dialog,k) ->
            new AlertDialog.Builder(this).setMessage("Clear listening history? Your Classics will stay saved.")
            .setPositiveButton("Clear",(d,i) -> Music.clearHistory(this))
            .setNegativeButton("Cancel",null).show()).show();
    }
    private void sleepMenu() {
        int[] mins={0,15,30,60,90};
        new AlertDialog.Builder(this).setTitle("Sleep timer")
            .setItems(new String[]{"Off","15 minutes","30 minutes","60 minutes","90 minutes"},(d,i) -> {
                if (service==null) return;
                service.sleepAfter(mins[i]*60000L);
                toast(i==0?"Sleep timer off":"Playback will pause in "+mins[i]+" minutes.");
            }).show();
    }
    private void appearance() {
        new AlertDialog.Builder(this).setTitle("Appearance")
            .setSingleChoiceItems(new String[]{"System default","Light","Dark","OLED black"},appearanceMode+1,(d,i) -> {
                d.dismiss();
                Music.prefs(this).edit().putInt("theme",i-1).apply();
                if (appearanceMode!=i-1) recreate();
            }).show();
    }
    private String label(String key,int index) { return service.catalog.optJSONArray(key).optString(index); }
    private interface Edit { void apply(Selection selection); }
    private void edit(Edit edit) {
        if (!ready()) return;
        Selection s=new Selection(service.choice.array());
        s.index=0; s.previous=-1;
        edit.apply(s);
        service.select(s);
    }
    private void choose(String key,String name,int current,boolean auto,IntConsumer select) {
        JSONArray list=service.catalog.optJSONArray(key);
        int offset=auto?1:0;
        String[] items=new String[list.length()+offset];
        if (auto) items[0]=service.choice.mode<2?"Weighted choice":"Harpsichord (auto)";
        for (int i=0;i<list.length();i++) items[i+offset]=list.optString(i);
        new AlertDialog.Builder(this).setTitle(name).setSingleChoiceItems(items,current+offset,
                (d,i) -> { d.dismiss(); select.accept(i-offset); }).show();
    }
    private String modeLabel(int id) {
        if (id==1 && Music.nativeComposer(this)) return "C.P.U. Bach · Classic";
        return service.catalog==null ? "Composer" : label("modes",id);
    }
    private void engines() {
        if (!ready()) return;
        JSONArray groups=service.catalog.optJSONArray("groups");
        ScrollView scroll=new ScrollView(this);
        LinearLayout list=group(null,false,12,0);
        scroll.addView(list);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Composer")
                .setView(scroll).setNegativeButton("Cancel",null).create();
        int selected=service.choice.mode;
        TextView[] headers=new TextView[groups.length()];
        LinearLayout[] rows=new LinearLayout[groups.length()];
        IntConsumer expand=which -> {
            for (int j=0;j<rows.length;j++) {
                boolean open=j==which;
                headers[j].setText(getString(R.string.family,open?"▾":"▸",groups.optJSONArray(j).optString(0)));
                rows[j].setVisibility(open?View.VISIBLE:View.GONE);
            }
        };
        int active=0;
        for (int j=0;j<groups.length();j++) {
            final int groupIndex=j;
            headers[j]=button(list,"",0,() -> expand.accept(groupIndex));
            headers[j].setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
            rows[j]=group(list,false,0,0);
            JSONArray ids=groups.optJSONArray(j).optJSONArray(1);
            for (int k=0;k<ids.length();k++) {
                int id=ids.optInt(k);
                boolean current=id==selected;
                if (current) active=j;
                String name=modeLabel(id);
                if (id==1 && !Music.classicAvailable(this)) name+=" · Import…";
                TextView item=button(rows[j],name+(current?"   ✓":""),0,() -> {
                    dialog.dismiss();
                    if (id==1 && !Music.classicAvailable(this)) importPrompt();
                    else edit(s -> { s.mode=id; s.tempo=0; });
                });
                item.setGravity(Gravity.START|Gravity.CENTER_VERTICAL);
                item.setPadding(dp(26),0,dp(6),0);
                if (current) item.setBackground(box(accent,12));
            }
        }
        expand.accept(active);
        dialog.show();
    }
    private void number(boolean speed) {
        EditText field=new EditText(this);
        field.setInputType(InputType.TYPE_CLASS_NUMBER);
        field.setText(String.valueOf(speed?service.performedBpm:service.choice.seed));
        field.selectAll();
        int lo=speed?36:0, hi=speed?200:65535;
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle(speed?"Tempo in bpm":"Seed").setView(field)
                .setPositiveButton("Apply",null).setNegativeButton("Cancel",null).create();
        dialog.show();
        dialog.getButton(-1).setOnClickListener(v -> {
            try {
                int n=Integer.parseInt(field.getText().toString());
                if (n>=lo && n<=hi) {
                    dialog.dismiss();
                    edit(s -> { if (speed) s.tempo=n; else s.seed=n; });
                    return;
                }
            } catch (NumberFormatException ignored) {}
            field.setError("Enter "+lo+" to "+hi);
        });
    }
    private void more() {
        if (service==null) return;
        int remaining=service.sleepMinutes();
        boolean resume=service.prefs.getBoolean("resumeOnLaunch",false);
        String[] items={"Listening history","Sleep timer · "+(remaining>0?remaining+" min":"Off"),
                "On launch · "+(resume?"Resume":"Random seed"),"Appearance","Battery saver settings",
                Music.disc(this).exists()?"Imported 3DO data…":"Import 3DO disc…",
                "About Partita","Quit Partita"};
        new AlertDialog.Builder(this).setItems(items,(d,i) -> {
            if (service==null) return;
            if (i==7) {
                service.quit();
                finishAndRemoveTask();
                return;
            }
            if (!ready()) return;
            if (i==0) { history(); return; }
            if (i==1) { sleepMenu(); return; }
            if (i==2) {
                service.prefs.edit().putBoolean("resumeOnLaunch",!resume).apply();
                toast(resume?"Choose a random seed on relaunch.":"Resume from the last position on relaunch.");
                return;
            }
            if (i==3) { appearance(); return; }
            if (i==4) { queueMenu(); return; }
            if (i==5 && service.busy) { toast("Wait for the current piece to finish composing."); return; }
            if (i==5 && !Music.disc(this).exists()) importPrompt();
            else if (i==5) new AlertDialog.Builder(this).setTitle("Imported 3DO data")
                .setMessage("Import again to add original instruments from your disc. Removing the import also clears the playback queue. Saved pieces remain in Classics.")
                .setNeutralButton("Import again…",(a,n) -> importPrompt())
                .setNegativeButton("Cancel",null).setPositiveButton("Remove",(a,n) -> {
                    if (service==null || service.busy) return;
                    File instruments=new File(Music.root(this),"instruments/Partita.sf2");
                    if ((instruments.exists() && !instruments.delete()) || !Music.disc(this).delete()) {
                        toast("Could not remove the import.");
                        return;
                    }
                    JSONObject sound=soundValues();
                    if ("bank:3do".equals(sound.optString("font"))) {
                        sound.remove("font");
                        Music.prefs(this).edit().putString("sound",sound.toString()).apply();
                    }
                    Music.reset(this);
                    Music.file(this,"current").delete();
                    edit(s -> { service.catalog=null; if (!Music.nativeComposer(this)) s.mode=0; });
                }).show();
            if (i==6) new AlertDialog.Builder(this).setTitle("Partita")
                .setMessage("An offline algorithmic music player by long-programming.\n\nStudio uses a reconstructed key planner with new arrangements. " + (Music.nativeComposer(this) ? "Classic uses the reconstructed C composer without a disc." : "The 3DO engine runs the original music routines from your import.") + " FluidSynth supplies the instruments.\n\nChoose a concert for weighted forms and instruments. Tap the roll to seek, or the star to save a piece.\n\nHistorical sources and project credits\ngithub.com/long-programming/cpu-bach")
                .setPositiveButton("Done",null).show();
        }).show();
    }
    private void importPrompt() {
        new AlertDialog.Builder(this).setTitle("C.P.U. Bach · 3DO")
            .setMessage("Choose your US disc (MODE1/2352 BIN or ZIP). Partita saves the concert presets and instruments privately on this device. "
                    + (Music.nativeComposer(this) ? "Classic runs without the disc. " : "The verified program is also saved for Classic. ")
                    + "Select C.P.U. Bach · Original in Sound to use the recordings.")
            .setNegativeButton("Cancel",null).setPositiveButton("Choose file",(d,i) ->
                startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*")
                        .addCategory(Intent.CATEGORY_OPENABLE),1)).show();
    }
    private Spinner choices(LinearLayout layout,String title,String[] items,int selected) {
        text(layout,title,13,MUTED,0);
        Spinner s=new Spinner(this);
        ArrayAdapter<String> labels=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,items);
        labels.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        s.setAdapter(labels);
        s.setSelection(selected);
        add(layout,s,48,0);
        return s;
    }
    private SeekBar range(LinearLayout layout,String name,int min,int max,int value,String suffix) {
        TextView caption=text(layout,name+"   ·   "+value+suffix,14,INK,0);
        SeekBar bar=new SeekBar(this);
        bar.setContentDescription(name);
        bar.setMax(max-min);
        bar.setProgress(value-min);
        bar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar s) {}
            public void onStopTrackingTouch(SeekBar s) {}
            public void onProgressChanged(SeekBar s,int v,boolean user) {
                caption.setText(getString(R.string.range_value,name,min+v,suffix));
            }
        });
        add(layout,bar,42,0);
        return bar;
    }
    private JSONObject soundValues() {
        try { return new JSONObject(Music.sound(this)); }
        catch (JSONException e) { return new JSONObject(); }
    }
    private void applySound(JSONObject values) {
        if (service==null || service.busy) { toast("Wait until playback is ready and try again."); return; }
        Music.prefs(this).edit().putString("sound",values.toString()).apply();
        service.soundChanged();
    }
    private void soundMenu() {
        if (!ready() || service.busy) { toast("Wait for the current piece to finish."); return; }
        JSONObject current=soundValues();
        ScrollView scroll=new ScrollView(this);
        LinearLayout page=group(null,false,20,0);
        scroll.addView(page);
        File custom=new File(Music.root(this),"custom.sf2");
        JSONArray banks=service.catalog.optJSONArray("banks");
        int count=banks.length();
        String[] labels=new String[count+(custom.isFile()?1:0)];
        String[] keys=new String[labels.length];
        for (int i=0;i<count;i++) {
            keys[i]=banks.optJSONArray(i).optString(0);
            labels[i]=banks.optJSONArray(i).optString(1);
        }
        if (labels.length>count) {
            keys[count]=custom.getPath();
            labels[count]=Music.prefs(this).getString("bankName","Imported SF2");
        }
        int selected=java.util.Arrays.asList(keys).indexOf(current.optString("font"));
        Spinner font=choices(page,"Instrument bank",labels,Math.max(0,selected));
        Spinner room=choices(page,"Acoustics",new String[]{"Dry","Chamber","Concert hall","Cathedral"},current.optInt("room",1));
        SeekBar wet=range(page,"Reverb",0,100,current.optInt("wet",28),"%");
        Spinner tuning=choices(page,"Temperament",new String[]{"Equal temperament","Werckmeister III","Quarter-comma meantone"},current.optInt("tuning"));
        SeekBar hz=range(page,"Concert A",380,480,current.optInt("hz",440)," Hz");
        Spinner source=choices(page,"C.P.U. Bach tempo",new String[]{"Original opening pulse","Partita form defaults"},
                current.optBoolean("original",true)?0:1);
        SeekBar speed=range(page,"Playback speed",50,125,current.optInt("speed",100),"%");
        text(page,"Voice mixer",18,INK,0);
        int[] stereo={-18,14,-8,10};
        SeekBar[] volume=new SeekBar[4],pan=new SeekBar[4];
        JSONArray levels=current.optJSONArray("levels"),balance=current.optJSONArray("pan");
        for (int i=0;i<4;i++) {
            volume[i]=range(page,"Voice "+(i+1)+" volume",0,100,levels==null?100:levels.optInt(i,100),"%");
            pan[i]=range(page,"Pan · left to right",-100,100,balance==null?stereo[i]:balance.optInt(i), "");
            pan[i].setContentDescription("Voice "+(i+1)+" pan");
        }
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Sound and tempo").setView(scroll)
            .setNegativeButton("Cancel",null).setNeutralButton("Import SF2…",(d,k) ->
                startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),3))
            .setPositiveButton("Apply",(d,k) -> {
                try {
                    JSONArray v=new JSONArray(),p=new JSONArray();
                    for (int i=0;i<4;i++) { v.put(volume[i].getProgress()); p.put(pan[i].getProgress()-100); }
                    applySound(new JSONObject().put("font",keys[font.getSelectedItemPosition()])
                        .put("tuning",tuning.getSelectedItemPosition()).put("room",room.getSelectedItemPosition())
                        .put("hz",hz.getProgress()+380).put("wet",wet.getProgress()).put("levels",v).put("pan",p)
                        .put("original",source.getSelectedItemPosition()==0).put("speed",speed.getProgress()+50));
                } catch (JSONException e) { toast("Invalid sound settings."); }
            }).create();
        button(page,"Restore C.P.U. Bach Classic",0,() -> {
            dialog.dismiss();
            if (!Music.classicAvailable(this)) { importPrompt(); return; }
            edit(s -> {
                Music.prefs(this).edit().remove("sound").apply();
                s.mode=1; s.form=2; s.instrument=1; s.preset=0; s.tempo=0;
            });
        });
        button(page,"Reset to defaults",0,() -> { dialog.dismiss(); applySound(new JSONObject()); });
        dialog.show();
    }
    private void importFont(android.net.Uri uri) {
        toast("Checking SoundFont…");
        new Thread(() -> {
            File dest=new File(Music.root(this),"custom.sf2");
            File tmp=new File(Music.root(this),"importing.sf2");
            try {
                String name="Imported SF2";
                try (android.database.Cursor c=getContentResolver().query(uri,
                        new String[]{android.provider.OpenableColumns.DISPLAY_NAME},null,null,null)) {
                    if (c!=null && c.moveToFirst()) name=c.getString(0);
                }
                try (InputStream in=getContentResolver().openInputStream(uri);
                     OutputStream out=new FileOutputStream(tmp)) {
                    byte[] buf=new byte[65536];
                    int n,total=0;
                    while ((n=in.read(buf))!=-1) {
                        total+=n;
                        if (total>128*1024*1024) throw new IOException("Too large");
                        out.write(buf,0,n);
                    }
                }
                Music.bridge(this).callAttr("validate_font",tmp.getPath());
                java.nio.file.Files.move(tmp.toPath(),dest.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE);
                Music.prefs(this).edit().putString("bankName",name).apply();
                JSONObject values=soundValues().put("font",dest.getPath());
                runOnUiThread(() -> {
                    // Returning from the system picker can recreate the playback
                    // service. Keep the choice until its first render completes.
                    Music.prefs(this).edit().putString("sound",values.toString())
                            .putBoolean("fontPending",true).apply();
                    startImport();
                    toast("SoundFont imported.");
                });
            } catch (Exception e) {
                runOnUiThread(() -> toast("Choose a valid SF2 file up to 128 MiB."));
            } finally { tmp.delete(); }
        },"SoundFont import").start();
    }
    private JSONObject exportScore;
    private String exportKind, exportSound;
    private void exportMenu() {
        if (service.busy || service.midi==null) return;
        String[] kinds={"MIDI","WAV","FLAC","MP3","MP4 video"};
        new AlertDialog.Builder(this).setTitle("Export piece").setItems(kinds,(dialog,i) -> {
            if (!ready() || service.busy) return;
            if (i==0) { exportMidi(); return; }
            exportKind=i==4?"MP4":kinds[i];
            exportScore=service.score;
            exportSound=Music.sound(this);
            String extension=exportKind.toLowerCase(Locale.ROOT);
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .setType(i==4?"video/mp4":i==3?"audio/mpeg":"audio/"+extension).addCategory(Intent.CATEGORY_OPENABLE)
                .putExtra(Intent.EXTRA_TITLE,"Partita-"+service.choice.seed+"."+extension),4);
        }).show();
    }
    private void writeAudio(android.net.Uri target) {
        JSONObject score=exportScore;
        String kind=exportKind,sound=exportSound;
        exportScore=null;
        if (score==null) { toast("Select Export again."); return; }
        if ("MP4".equals(kind)) {
            writeMovie(target,score.toString(),sound);
            return;
        }
        toast("Rendering "+kind+"…");
        new Thread(() -> {
            File tmp=null;
            try {
                tmp=File.createTempFile("export-", ".audio",getCacheDir());
                Music.perform(this,score,tmp,kind,sound,new java.util.concurrent.atomic.AtomicBoolean());
                try (OutputStream out=getContentResolver().openOutputStream(target,"wt")) {
                    java.nio.file.Files.copy(tmp.toPath(),out);
                }
                runOnUiThread(() -> toast(kind+" saved"));
            } catch (Exception e) { runOnUiThread(() -> toast("Could not save "+kind+".")); }
            finally { if (tmp!=null) tmp.delete(); }
        },"Partita export").start();
    }
    private AlertDialog movieDialog;
    private AtomicBoolean movieCancel;

    @Override protected void onDestroy() {
        if (movieDialog!=null) {
            movieCancel.set(true);
            movieDialog.dismiss();
        }
        super.onDestroy();
    }

    private void writeMovie(android.net.Uri target,String snapshot,String sound) {
        AtomicBoolean cancel=new AtomicBoolean();
        movieCancel=cancel;
        ProgressBar progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setPadding(dp(22),dp(12),dp(22),dp(12));
        progress.setIndeterminate(true);
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Rendering MP4 video")
                .setView(progress).setNegativeButton("Cancel",null).create();
        movieDialog=dialog;
        dialog.setCancelable(false);
        dialog.show();
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        Button button=dialog.getButton(AlertDialog.BUTTON_NEGATIVE);
        button.setOnClickListener(v -> {
            button.setEnabled(false);
            cancel.set(true);
            dialog.setTitle("Canceling export…");
        });
        new Thread(() -> {
            File tmp=null;
            String result="MP4 saved";
            try {
                tmp=File.createTempFile("movie-", ".mp4",getCacheDir());
                MovieExport.write(getApplicationContext(),snapshot,tmp,sound,cancel,value ->
                        runOnUiThread(() -> {
                            if (cancel.get()) return;
                            progress.setIndeterminate(false);
                            progress.setProgress(value);
                            dialog.setTitle("Rendering MP4 video · "+value+"%");
                        }));
                if (cancel.get()) throw new InterruptedIOException();
                runOnUiThread(() -> {
                    button.setEnabled(false);
                    dialog.setTitle("Saving video…");
                });
                try (OutputStream out=getContentResolver().openOutputStream(target,"wt")) {
                    java.nio.file.Files.copy(tmp.toPath(),out);
                }
            } catch (Exception e) {
                result=cancel.get()?"Export canceled":"Could not save MP4. Check available storage and AVC/AAC support.";
                if (!cancel.get()) android.util.Log.e("Partita","Video export failed",e);
            } finally {
                if (tmp!=null) tmp.delete();
            }
            String message=result;
            runOnUiThread(() -> {
                movieDialog=null;
                if (!isDestroyed()) {
                    dialog.dismiss();
                    toast(message);
                }
            });
        },"Partita movie").start();
    }
    private void exportMidi() {
        if (service.busy || service.midi==null) return;
        export=service.midi;
        // Some providers append .rtx for audio/midi. Use their .mid mapping.
        String mime=android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension("mid");
        startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .setType(mime==null?"application/octet-stream":mime)
                .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE,
                        "Partita-"+service.choice.seed+".mid"),2);
    }
    @Override protected void onActivityResult(int req,int result,Intent data) {
        super.onActivityResult(req,result,data);
        if (result!=RESULT_OK || data==null || data.getData()==null) return;
        if (req==3) importFont(data.getData());
        if (req==4) writeAudio(data.getData());
        if (req==1) { pending=data.getData(); startImport(); }
        if (req==2) {
            byte[] bytes=export;
            export=null;
            if (bytes==null) { toast("Select Export again."); return; }
            new Thread(() -> {
                try (OutputStream out=getContentResolver().openOutputStream(data.getData())) {
                    out.write(bytes);
                    runOnUiThread(() -> toast("MIDI saved"));
                } catch (Exception e) { runOnUiThread(() -> toast("Could not write this file.")); }
            }).start();
        }
    }
    private android.net.Uri pending;
    private void startImport() {
        if (service==null || service.busy) return;
        if (service.prefs.getBoolean("fontPending",false)) {
            service.prefs.edit().remove("fontPending").apply();
            service.soundChanged();
            return;
        }
        if (pending!=null) {
            android.net.Uri uri=pending;
            pending=null;
            service.importDisc(uri);
        }
    }
    private void toast(String message) { Toast.makeText(this,message,Toast.LENGTH_SHORT).show(); }
    private JSONArray classicList() {
        try { return new JSONArray(service.prefs.getString("classics","[]")); }
        catch (JSONException e) { return new JSONArray(); }
    }
    private int findClassic(JSONArray entries, Selection s) {
        for (int i=0;i<entries.length();i++)
            if (entries.optJSONArray(i).optJSONArray(0).toString().equals(s.array().toString())) return i;
        return -1;
    }
    private void save() {
        if (!ready() || service.busy || service.score==null) return;
        JSONArray entries=classicList();
        Selection s=service.choice;
        int i=findClassic(entries,s);
        if (i>=0) { entries.remove(i); toast("Removed from Classics"); }
        else {
            entries.put(new JSONArray().put(s.array()).put(service.score.optString("title")+" · #"+s.seed+
                    "\n"+modeLabel(s.mode)+" · "+label("instruments",service.score.optInt("inst"))));
            toast("Saved to Classics");
        }
        service.prefs.edit().putString("classics",entries.toString()).apply();
        refresh();
    }
    private void classics() {
        JSONArray entries=classicList();
        if (entries.length()==0) { toast("Tap the star to save your first piece."); return; }
        String[] labels=new String[entries.length()];
        for (int i=0;i<labels.length;i++) labels[i]=entries.optJSONArray(i).optString(1);
        new AlertDialog.Builder(this).setTitle("Classics").setItems(labels,(d,i) -> {
            Selection s=new Selection(entries.optJSONArray(i).optJSONArray(0));
            if (s.mode==1 && !Music.classicAvailable(this)) importPrompt();
            else if (ready()) service.select(s);
        }).show();
    }
}
