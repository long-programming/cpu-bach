package org.longprogramming.partita;

import android.app.*;
import android.content.*;
import android.media.*;
import android.media.session.*;
import android.net.Uri;
import android.os.*;
import android.util.Base64;
import android.util.Log;
import java.io.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.*;

public final class ConcertService extends Service {
    final class Link extends Binder { ConcertService get() { return ConcertService.this; } }
    @Override public IBinder onBind(Intent i) { return new Link(); }
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private AtomicBoolean token = new AtomicBoolean();
    private MediaPlayer player;
    private MediaSession session;
    private AudioManager audio;
    private AudioFocusRequest focus;
    private final AudioAttributes attrs = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build();
    private boolean foreground, autoplay, resumeFocus;
    private final Runnable retire = this::finishPlayback;
    private PowerManager.WakeLock transition;
    SharedPreferences prefs;
    Runnable listener;
    Selection choice = new Selection();
    JSONObject catalog, score;
    byte[] midi;
    boolean busy, playing, importing;
    String error;
    private final BroadcastReceiver noisy = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) { pause(); }
    };

    @Override public void onCreate() {
        super.onCreate();
        prefs = Music.prefs(this);
        transition = getSystemService(PowerManager.class).newWakeLock(
                PowerManager.PARTIAL_WAKE_LOCK, "Partita:nextScore");
        transition.setReferenceCounted(false);
        audio = getSystemService(AudioManager.class);
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(attrs)
                .setOnAudioFocusChangeListener(change -> {
                    if (change == AudioManager.AUDIOFOCUS_GAIN && resumeFocus) play();
                    if (change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT && playing) {
                        pause(true);
                    }
                    if (change == AudioManager.AUDIOFOCUS_LOSS) pause();
                }).build();
        getSystemService(NotificationManager.class).createNotificationChannel(
                new NotificationChannel("music","Concert playback",NotificationManager.IMPORTANCE_LOW));
        session = new MediaSession(this,"Partita");
        session.setCallback(new MediaSession.Callback() {
            @Override public void onPlay() { play(); }
            @Override public void onPause() { pause(); }
            @Override public void onStop() { finishPlayback(); }
            @Override public void onSkipToNext() { next(true); }
            @Override public void onSkipToPrevious() { seek(0); }
            @Override public void onSeekTo(long ms) { seek((int)ms); }
        });
        session.setSessionActivity(open());
        IntentFilter f = new IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY);
        if (Build.VERSION.SDK_INT>=33) registerReceiver(noisy,f,RECEIVER_NOT_EXPORTED);
        else registerReceiver(noisy,f);
        String saved = prefs.getString("choice",null);
        if (Music.classicAvailable(this)) {
            // Older releases automatically saved the initial Studio selection.
            // Migrate only that exact default, once. Later choices always win.
            if (!prefs.getBoolean("classicDefaultApplied",false)
                    && choice.array().toString().equals(saved)) saved=null;
            choice.mode=1;
        }
        if (saved!=null) {
            try { choice = new Selection(new JSONArray(saved)); }
            catch (JSONException ignored) {}
        }
        if (choice.mode==1 && !Music.classicAvailable(this)) choice.mode=0;
        load(choice,false,false,true);
    }
    private PendingIntent open() {
        return PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),PendingIntent.FLAG_IMMUTABLE);
    }
    private PendingIntent action(String cmd) {
        return PendingIntent.getService(this,0,new Intent(this,ConcertService.class).setAction(cmd),
                PendingIntent.FLAG_IMMUTABLE);
    }
    @Override public int onStartCommand(Intent intent,int flags,int id) {
        String cmd = intent==null ? null : intent.getAction();
        if ("play".equals(cmd)) play();
        if ("pause".equals(cmd)) pause();
        if ("next".equals(cmd)) next(true);
        if ("stop".equals(cmd)) finishPlayback();
        return START_NOT_STICKY;
    }
    private void state() {
        int mode = busy ? PlaybackState.STATE_BUFFERING :
                playing ? PlaybackState.STATE_PLAYING : PlaybackState.STATE_PAUSED;
        session.setPlaybackState(new PlaybackState.Builder()
                .setActions(PlaybackState.ACTION_PLAY_PAUSE | PlaybackState.ACTION_PLAY |
                        PlaybackState.ACTION_PAUSE | PlaybackState.ACTION_SKIP_TO_NEXT |
                        PlaybackState.ACTION_SKIP_TO_PREVIOUS | PlaybackState.ACTION_SEEK_TO |
                        PlaybackState.ACTION_STOP)
                .setState(mode,position(),playing?1:0).build());
        if (foreground) {
            boolean run = playing || autoplay;
            Notification n = new Notification.Builder(this,"music").setSmallIcon(R.drawable.status)
                    .setContentTitle(busy || score==null?"Composing…":score.optString("title"))
                    .setContentText("Partita   ·   Seed "+choice.seed)
                    .setContentIntent(open()).setOnlyAlertOnce(true).setOngoing(run)
                    .addAction(run?android.R.drawable.ic_media_pause:android.R.drawable.ic_media_play,
                            run?"Pause":"Play",action(run?"pause":"play"))
                    .addAction(android.R.drawable.ic_media_next,"Next",action("next"))
                    .addAction(android.R.drawable.ic_menu_close_clear_cancel,"Stop",action("stop"))
                    .setStyle(new Notification.MediaStyle().setMediaSession(session.getSessionToken())
                            .setShowActionsInCompactView(0,1,2)).build();
            startForeground(1,n);
        }
        changed();
    }
    private void changed() { if (listener!=null) listener.run(); }
    int position() { return busy || player==null ? 0 : Math.max(0,player.getCurrentPosition()); }
    int length() { return busy || player==null ? 0 : player.getDuration(); }
    void seek(int ms) {
        if (busy || player==null) return;
        player.seekTo(Math.max(0,Math.min(ms,length())));
    }
    void play() {
        main.removeCallbacks(retire);
        if (busy) { if (!importing) autoplay=true; return; }
        if (player==null || playing) return;
        resumeFocus=false;
        try {
            if (!foreground) {
                startForegroundService(new Intent(this,ConcertService.class));
                foreground=true;
                state();
            }
            if (audio.requestAudioFocus(focus)!=AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
                pause(); return;
            }
            if (position()>=length()) player.seekTo(0);
            player.start();
            playing=true;
            session.setActive(true);
            state();
        } catch (RuntimeException e) {
            Log.e("Partita","Playback",e);
            error="Open Partita and tap Play to resume.";
            finishPlayback();
        }
    }
    void pause() { pause(false); }
    private void pause(boolean temporary) {
        autoplay=false;
        resumeFocus=temporary;
        if (playing) player.pause();
        playing=false;
        if (!temporary) audio.abandonAudioFocusRequest(focus);
        state();
        if (foreground) {
            stopForeground(STOP_FOREGROUND_DETACH);
            foreground=false;
            // Retain a paused media session briefly so a headset can resume it.
            main.removeCallbacks(retire);
            main.postDelayed(retire, 5 * 60_000L);
        }
    }
    private void finishPlayback() {
        pause();
        main.removeCallbacks(retire);
        session.setActive(false);
        getSystemService(NotificationManager.class).cancel(1);
        stopSelf();
    }
    void next(boolean playAfter) { load(choice,playAfter,true,false); }
    void select(Selection selection) { load(selection,playing,false,false); }

    private void load(Selection input, boolean playAfter, boolean advance, boolean restore) {
        if (importing || (busy && advance)) return;
        token.set(true);
        AtomicBoolean stop = token = new AtomicBoolean();
        JSONObject old = score;
        Selection request = new Selection(input.array());
        int previous = old==null ? request.form : old.optInt("form");
        boolean saver = prefs.getBoolean("saver",false);
        if (!playAfter && foreground) finishPlayback();
        if (playAfter) {
            main.removeCallbacks(retire);
            transition.acquire(165_000);
        } else if (transition.isHeld()) transition.release();
        releasePlayer();
        busy=true;
        autoplay=playAfter;
        error=null;
        choice=request;
        state();
        worker.execute(() -> {
            try {
                JSONObject menu = catalog==null ?
                        new JSONObject(Music.bridge(this).callAttr("catalogue").toString()) : catalog;
                JSONObject result=null;
                if (restore && Music.file(this,"current").exists()) {
                    try {
                        JSONObject cached=Music.read(this,"current");
                        if (cached.getJSONArray("request").toString().equals(request.array().toString()))
                            result=cached;
                    } catch (IOException | JSONException invalid) {
                        Music.file(this,"current").delete();
                    }
                }
                if (advance && saver) {
                    result=Music.cachedNext(this,request);
                    if (result==null && !Music.charging(this) && old!=null) result=old;
                }
                if (result==null) {
                    Selection s=advance ? request.next(previous) : request;
                    result=Music.render(this,s,stop);
                }
                if (stop.get()) return;
                Music.write(this,"current",result);
                byte[] bytes=Base64.decode(result.getString("midi"),Base64.DEFAULT);
                File track=new File(getCacheDir(),"concert.mid");
                try (FileOutputStream stream=new FileOutputStream(track)) { stream.write(bytes); }
                JSONObject ready=result;
                main.post(() -> {
                    if (stop.get()) return;
                    catalog=menu;
                    score=ready;
                    midi=bytes;
                    choice=new Selection(ready.optJSONArray("request"));
                    SharedPreferences.Editor edit=prefs.edit().putString("choice",choice.array().toString());
                    if (Music.classicAvailable(this)) edit.putBoolean("classicDefaultApplied",true);
                    edit.apply();
                    FillJob.schedule(this,choice);
                    prepare(track);
                });
            } catch (Exception e) {
                if (!stop.get()) main.post(() -> {
                    if (!stop.get()) failed(e,"Could not compose this selection. Try another seed.");
                });
            }
        });
    }
    private void prepare(File track) {
        try {
            player = new MediaPlayer();
            player.setAudioAttributes(attrs);
            player.setWakeMode(this, PowerManager.PARTIAL_WAKE_LOCK);
            player.setDataSource(track.getPath());
            player.setOnErrorListener((mp,what,extra) -> {
                failed(new IOException(what+"/"+extra),"This device could not play the MIDI file.");
                return true;
            });
            player.setOnPreparedListener(mp -> {
                busy=false;
                session.setMetadata(new MediaMetadata.Builder()
                    .putString(MediaMetadata.METADATA_KEY_TITLE,score.optString("title"))
                    .putString(MediaMetadata.METADATA_KEY_ARTIST,"Partita   ·   Seed "+choice.seed)
                    .putLong(MediaMetadata.METADATA_KEY_DURATION,mp.getDuration()).build());
                boolean start=autoplay;
                autoplay=false;
                if (start) play();
                else state();
                if (transition.isHeld()) transition.release();
            });
            player.setOnSeekCompleteListener(mp -> state());
            player.setOnCompletionListener(mp -> {
                playing=false;
                if (prefs.getBoolean("continuous",false)) next(true);
                else { seek(0); pause(); }
            });
            player.prepareAsync();
        } catch (Exception e) { failed(e,"Unable to open the generated MIDI file."); }
    }
    private void releasePlayer() {
        if (player!=null) { player.release(); player=null; }
        playing=false;
    }
    private void failed(Exception e,String message) {
        if (transition.isHeld()) transition.release();
        Log.e("Partita",message,e);
        releasePlayer();
        error=message;
        busy=false;
        finishPlayback();
        if (score!=null && !choice.array().toString().equals(score.optJSONArray("request").toString())) {
            busy=true;
            choice=new Selection(score.optJSONArray("request"));
            prepare(new File(getCacheDir(),"concert.mid"));
        }
    }
    void importDisc(Uri uri) {
        if (busy) return;
        finishPlayback();
        importing=busy=true;
        error=null;
        changed();
        AtomicBoolean stop=token;
        worker.execute(() -> {
            File file = new File(getCacheDir(),"import.tmp");
            try {
                try (InputStream in=getContentResolver().openInputStream(uri);
                     FileOutputStream out=new FileOutputStream(file)) {
                    byte[] b=new byte[131072];
                    int n,total=0;
                    while ((n=in.read(b))!=-1) {
                        if (stop.get()) return;
                        if ((total+=n)>320*1024*1024) throw new IOException("File too large");
                        out.write(b,0,n);
                    }
                }
                Music.bridge(this).callAttr("import_disc", Music.root(this).getPath(),file.getPath(),Music.nativeComposer(this));
                main.post(() -> {
                    if (stop.get()) return;
                    importing=busy=false;
                    Selection s=new Selection(choice.array());
                    Music.reset(this);
                    s.mode=1;
                    select(s);
                });
            } catch (Exception e) {
                main.post(() -> {
                    if (stop.get()) return;
                    importing=busy=false;
                    error="Import failed. Choose the US MODE1/2352 BIN or a ZIP containing it.";
                    changed();
                });
            } finally { file.delete(); }
        });
    }
    @Override public void onDestroy() {
        token.set(true);
        main.removeCallbacks(retire);
        if (transition.isHeld()) transition.release();
        worker.shutdownNow();
        releasePlayer();
        unregisterReceiver(noisy);
        session.release();
        audio.abandonAudioFocusRequest(focus);
        getSystemService(NotificationManager.class).cancel(1);
        super.onDestroy();
    }
}
