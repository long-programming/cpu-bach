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
    int performedBpm, preparedBpm;
    private File followingWave;
    File currentWave() { return new File(getCacheDir(),"concert.wav"); }
    boolean randomStart;
    private static boolean sessionOpen;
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
        randomStart=!sessionOpen && !prefs.getBoolean("resumeOnLaunch",false);
        sessionOpen=true;
        if (randomStart) {
            choice=choice.next(choice.form);
            choice.index=0;
            choice.previous=-1;
        }
        load(choice,false,false,!randomStart);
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
    RemoteOutput remote;
    void connect(RemoteOutput output) {
        if (remote!=null || busy || player==null || worker.isShutdown()) { output.close(); return; }
        if (playing) pause();
        error=null;
        remote=output;
        play();
    }
    void disconnect(String reason) {
        if (remote==null) return;
        int at=position();
        if (playing) pause();
        RemoteOutput old=remote;
        remote=null;
        old.close();
        error=reason;
        if (!busy && player!=null) seek(at);
        state();
    }
    void remoteEnded() {
        if (remote==null || busy) return;
        if (prefs.getBoolean("continuous",false)) next(true);
        else { pause(); seek(0); }
    }
    int position() {
        if (busy || player==null) return 0;
        int at=remote==null?-1:remote.position();
        return at>=0?at:Math.max(0,player.getCurrentPosition());
    }
    int length() {
        if (busy || player==null) return 0;
        return player.getDuration();
    }
    void seek(int ms) {
        if (busy || player==null) return;
        int at=Math.max(0,Math.min(ms,length()));
        if (remote!=null) { remote.seek(at); savePosition(); state(); }
        else player.seekTo(at);
    }
    private AtomicBoolean preload = new AtomicBoolean();
    private MediaPlayer following;
    private JSONObject nextScore;
    private byte[] nextMidi;
    private boolean fromQueue;
    private int resumeAt;
    private double resumeFraction=-1;
    private long sleepAt;
    private final Runnable sleep = () -> {
        sleepAt=0;
        pause();
    };
    private final Runnable checkpoint = new Runnable() {
        @Override public void run() {
            if (playing) {
                savePosition();
                main.postDelayed(this,2500);
            }
        }
    };

    void sleepAfter(long delayMs) {
        main.removeCallbacks(sleep);
        sleepAt=delayMs==0 ? 0 : SystemClock.elapsedRealtime()+delayMs;
        if (delayMs!=0) main.postDelayed(sleep,delayMs);
        changed();
    }
    int sleepMinutes() {
        return (int)Math.max(0,(sleepAt-SystemClock.elapsedRealtime()+59999)/60000);
    }
    void savePosition() {
        if (player!=null && !busy && score!=null && resumeAt==0) {
            int at=Math.min(position(),length());
            SharedPreferences.Editor save=prefs.edit().putInt("position",at);
            JSONArray h=Music.history(this);
            if (h.length()>0 && choice.array().toString().equals(h.optJSONObject(0).optString("request")))
                save.putInt("lastHeard",at).putString("resumeKey",h.optJSONObject(0).optString("key"));
            save.apply();
        }
    }
    void soundChanged() {
        if (busy || score==null) return;
        double fraction=length()>0 ? (double)position()/length() : 0;
        boolean wasPlaying=playing;
        savePosition();
        if (remote!=null) disconnect(null);
        load(choice,wasPlaying,false,true);
        resumeFraction=fraction;
    }
    void replay(String key) {
        if (!busy) load(choice,playing,false,false,key);
    }
    private void started() {
        main.removeCallbacks(checkpoint);
        main.postDelayed(checkpoint,2500);
        JSONObject heard=score;
        String name=choice.mode==1 && Music.nativeComposer(this) ? "C.P.U. Bach · Classic"
                : catalog.optJSONArray("modes").optString(choice.mode);
        worker.execute(() -> {
            try { Music.remember(this,heard,name); }
            catch (Exception e) { Log.w("Partita","History unavailable",e); }
        });
        planNext();
    }
    private void discardNext() {
        preload.set(true);
        if (following!=null) {
            if (player!=null) {
                try { player.setNextMediaPlayer(null); } catch (RuntimeException ignored) {}
            }
            following.release();
            following=null;
        }
        if (followingWave!=null) { followingWave.delete(); followingWave=null; }
        nextScore=null;
        nextMidi=null;
    }
    void planNext() {
        discardNext();
        if (remote!=null || !playing || busy || !prefs.getBoolean("continuous",false)) return;
        AtomicBoolean cancel=preload=new AtomicBoolean();
        Selection base=new Selection(choice.array());
        JSONObject current=score;
        boolean saver=prefs.getBoolean("saver",false);
        worker.execute(() -> {
            try {
                if (cancel.get()) return;
                JSONObject cached=saver ? Music.cachedNext(this,base,false) : null;
                JSONObject next=cached;
                if (next==null) {
                    next=saver && !Music.charging(this) ? current :
                        Music.render(this,base.next(current.getInt("form")),cancel);
                }
                if (cancel.get()) return;
                byte[] bytes=Base64.decode(next.getString("midi"),Base64.DEFAULT);
                // Keep the WAV for a possible handoff to a Cast receiver.
                File tmp=File.createTempFile("following-", ".wav",getCacheDir());
                int bpm;
                try { bpm=Music.perform(this,next,tmp,"PLAY",Music.sound(this),cancel); }
                catch (Exception failure) { tmp.delete(); throw failure; }
                JSONObject prepared=next;
                main.post(() -> {
                    try {
                        if (cancel.get()) return;
                        MediaPlayer mp=following=new MediaPlayer();
                        mp.setAudioAttributes(attrs);
                        mp.setWakeMode(this,PowerManager.PARTIAL_WAKE_LOCK);
                        mp.setDataSource(tmp.getPath());
                        followingWave=tmp;
                        mp.setOnErrorListener((bad,a,b) -> {
                            if (bad==following) discardNext();
                            return true;
                        });
                        mp.setOnPreparedListener(ready -> {
                            if (cancel.get() || ready!=following) return;
                            preparedBpm=bpm;
                            nextScore=prepared;
                            nextMidi=bytes;
                            fromQueue=cached!=null;
                            // Some device MIDI backends only support an explicit handoff.
                            try { player.setNextMediaPlayer(ready); }
                            catch (RuntimeException unsupported) {
                                Log.i("Partita","Using prepared-player handoff");
                            }
                        });
                        mp.prepareAsync();
                    } catch (Exception error) {
                        discardNext();
                        Log.w("Partita","Could not prepare next score",error);
                    } finally { if (tmp!=followingWave) tmp.delete(); }
                });
            } catch (Exception error) {
                if (!cancel.get()) Log.w("Partita","Could not preload",error);
            }
        });
    }
    private void metadata() {
        session.setMetadata(new MediaMetadata.Builder()
                .putString(MediaMetadata.METADATA_KEY_TITLE,score.optString("title"))
                .putString(MediaMetadata.METADATA_KEY_ARTIST,"Partita   ·   Seed "+choice.seed)
                .putLong(MediaMetadata.METADATA_KEY_DURATION,player.getDuration()).build());
    }
    private void monitor(MediaPlayer mp) {
        mp.setOnSeekCompleteListener(p -> { if (p==player) { resumeAt=0; savePosition(); state(); } });
        mp.setOnCompletionListener(done -> {
            if (done!=player) return;
            playing=false;
            if (!prefs.getBoolean("continuous",false)) { seek(0); pause(); return; }
            if (nextScore==null) { next(true); return; }
            MediaPlayer ready=following;
            try {
                if (!ready.isPlaying()) ready.start();
            } catch (RuntimeException unavailable) {
                discardNext();
                next(true);
                return;
            }
            if (!followingWave.renameTo(currentWave())) {
                discardNext();
                next(true);
                return;
            }
            followingWave=null;
            player=ready;
            following=null;
            done.release();
            if (fromQueue) Music.advanceQueue(this,choice);
            performedBpm=preparedBpm;
            score=nextScore;
            midi=nextMidi;
            nextScore=null;
            nextMidi=null;
            choice=new Selection(score.optJSONArray("request"));
            prefs.edit().putString("choice",choice.array().toString()).putInt("position",0).apply();
            JSONObject now=score;
            worker.execute(() -> {
                try { Music.write(this,"current",now); }
                catch (IOException e) { Log.w("Partita","Score cache unavailable",e); }
            });
            playing=true;
            player.setOnErrorListener((bad,a,b) -> {
                if (bad==player) failed(new IOException(a+"/"+b),"Unable to play audio.");
                return true;
            });
            monitor(player);
            metadata();
            state();
            FillJob.schedule(this,choice);
            started();
        });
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
            if (remote!=null) {
                remote.play(score,position()>=length()?0:position());
            } else {
                if (audio.requestAudioFocus(focus)!=AudioManager.AUDIOFOCUS_REQUEST_GRANTED) {
                    pause(); return;
                }
                if (position()>=length()) player.seekTo(0);
                player.start();
            }
            playing=true;
            session.setActive(true);
            started();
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
        if (playing) {
            if (remote!=null) remote.pause();
            else player.pause();
            savePosition();
        }
        main.removeCallbacks(checkpoint);
        discardNext();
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
    @Override public void onTaskRemoved(Intent task) {
        quit();
        super.onTaskRemoved(task);
    }
    void quit() {
        sessionOpen=false;
        token.set(true);
        main.removeCallbacks(sleep);
        finishPlayback();
        FillJob.cancel(this);
    }
    private void finishPlayback() {
        if (remote!=null) disconnect(error);
        pause();
        main.removeCallbacks(retire);
        session.setActive(false);
        getSystemService(NotificationManager.class).cancel(1);
        stopSelf();
    }
    void next(boolean playAfter) { load(choice,playAfter,true,false); }
    void select(Selection selection) { load(selection,playing,false,false); }

    private void load(Selection input, boolean playAfter, boolean advance, boolean restore) {
        load(input,playAfter,advance,restore,null);
    }
    private void load(Selection input, boolean playAfter, boolean advance, boolean restore, String historyKey) {
        if (importing || (busy && advance)) return;
        resumeFraction=-1;
        resumeAt=restore ? prefs.getInt("position",0) : 0;
        if (historyKey!=null && historyKey.equals(prefs.getString("resumeKey","")))
            resumeAt=prefs.getInt("lastHeard",0);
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
                        new JSONObject(Music.bridge(this).callAttr("catalogue",Music.root(this).getPath()).toString()) : catalog;
                JSONObject result=historyKey==null ? null : Music.read(this,historyKey);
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
                    result=Music.cachedNext(this,request,true);
                    if (result==null && !Music.charging(this) && old!=null) result=old;
                }
                if (result==null) {
                    Selection s=advance ? request.next(previous) : request;
                    result=Music.render(this,s,stop);
                }
                if (stop.get()) return;
                byte[] bytes=Base64.decode(result.getString("midi"),Base64.DEFAULT);
                File track=currentWave();
                File tmp=new File(getCacheDir(),"rendering.wav");
                int bpm;
                try {
                    bpm=Music.perform(this,result,tmp,"PLAY",Music.sound(this),stop);
                    if (stop.get()) return;
                    java.nio.file.Files.move(tmp.toPath(),track.toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE);
                    Music.write(this,"current",result);
                } finally { tmp.delete(); }
                JSONObject ready=result;
                main.post(() -> {
                    if (stop.get()) return;
                    catalog=menu;
                    performedBpm=bpm;
                    score=ready;
                    midi=bytes;
                    choice=new Selection(ready.optJSONArray("request"));
                    SharedPreferences.Editor edit=prefs.edit().putString("choice",choice.array().toString()).putInt("position",resumeAt);
                    if (Music.classicAvailable(this)) edit.putBoolean("classicDefaultApplied",true);
                    edit.apply();
                    FillJob.schedule(this,choice);
                    prepare(track);
                });
            } catch (Exception e) {
                if (!stop.get()) main.post(() -> {
                    if (!stop.get()) failed(e,"Could not render this piece. Check sound settings or try another seed.");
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
                failed(new IOException(what+"/"+extra),"This device could not play the audio file.");
                return true;
            });
            player.setOnPreparedListener(mp -> {
                busy=false;
                metadata();
                if (resumeFraction>=0) {
                    resumeAt=(int)Math.round(resumeFraction*mp.getDuration());
                    resumeFraction=-1;
                }
                if (resumeAt>0 && resumeAt<mp.getDuration()) mp.seekTo(resumeAt);
                else resumeAt=0;
                boolean start=autoplay;
                autoplay=false;
                if (start) play();
                else state();
                if (transition.isHeld()) transition.release();
            });
            monitor(player);
            player.prepareAsync();
        } catch (Exception e) { failed(e,"Unable to open the generated audio."); }
    }
    private void releasePlayer() {
        if (remote!=null) remote.unload();
        main.removeCallbacks(checkpoint);
        discardNext();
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
            prepare(new File(getCacheDir(),"concert.wav"));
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
                    catalog=null; // Discover the new bank on the next worker load.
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
        savePosition();
        if (remote!=null) { remote.close(); remote=null; }
        main.removeCallbacks(sleep);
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
