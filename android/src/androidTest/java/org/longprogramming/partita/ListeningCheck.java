package org.longprogramming.partita;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.os.Bundle;
import android.os.IBinder;
import android.os.SystemClock;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** Smoke test against the installed debug player with the real service and MIDI backend. */
public final class ListeningCheck extends Instrumentation {
    private ConcertService player;

    /** Checks the transport switch without requiring a physical Cast device. */
    private static final class TestOutput implements RemoteOutput {
        boolean closed,running;
        int at=-1;
        public String name() { return "Test output"; }
        public void play(org.json.JSONObject score,int start) { running=true; at=start; }
        public void pause() { running=false; }
        public void seek(int ms) { at=ms; }
        public int position() { return at; }
        public void unload() { running=false; at=-1; }
        public void close() { unload(); closed=true; }
    }
    private final CountDownLatch connected=new CountDownLatch(1);
    private final ServiceConnection link=new ServiceConnection() {
        public void onServiceConnected(ComponentName name,IBinder binder) {
            player=((ConcertService.Link)binder).get();
            connected.countDown();
        }
        public void onServiceDisconnected(ComponentName name) {}
    };
    private boolean systems, movie;
    private void checkMovie(Context ctx) throws Exception {
        Selection choice=new Selection();
        choice.mode=7;
        choice.seed=51949;
        AtomicBoolean cancel=new AtomicBoolean();
        String score=Music.render(ctx,choice,cancel).toString();
        java.io.File out=java.io.File.createTempFile("video-", ".mp4",ctx.getCacheDir());
        android.media.MediaExtractor media=new android.media.MediaExtractor();
        try {
            MovieExport.write(ctx,score,out,"{}",cancel,value -> {});
            media.setDataSource(out.getPath());
            boolean audio=false, video=false;
            for (int i=0;i<media.getTrackCount();i++) {
                android.media.MediaFormat format=media.getTrackFormat(i);
                if (Math.abs(format.getLong("durationUs")-86333333L)>100000L)
                    throw new Exception("Wrong track duration: "+format);
                String mime=format.getString("mime");
                audio|="audio/mp4a-latm".equals(mime) && format.getInteger("channel-count")==2;
                video|="video/avc".equals(mime) && format.getInteger("width")==1080
                        && format.getInteger("height")==1080;
            }
            if (!video || !audio) throw new Exception("Missing AVC or stereo AAC");
        } finally {
            media.release();
            out.delete();
        }
    }
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        movie = args != null && "true".equals(args.getString("movie"));
        systems = args != null && "true".equals(args.getString("systems"));
        start();
    }
    @Override public void onStart() {
        Context ctx=getTargetContext();
        Bundle result=new Bundle();
        boolean bound=false;
        Activity activity=null;
        int status=Activity.RESULT_CANCELED;
        try {
            if (!ctx.getPackageName().endsWith(".debug")) throw new Exception("Use the debug build");
            if (movie) {
                checkMovie(ctx);
                result.putString("result","MP4 passed");
                status=Activity.RESULT_OK;
                return;
            }
            if (systems) {
                result.putString("result", SystemCheck.capture(ctx));
                status=Activity.RESULT_OK;
                return;
            }
            activity=startActivitySync(new Intent(ctx,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            bound=ctx.bindService(new Intent(ctx,ConcertService.class),link,Context.BIND_AUTO_CREATE);
            if (!bound || !connected.await(10,TimeUnit.SECONDS)) throw new Exception("Service did not bind");
            AtomicBoolean ready=new AtomicBoolean();
            for (int i=0;i<300 && !ready.get();i++) {
                SystemClock.sleep(100);
                runOnMainSync(() -> ready.set(!player.busy && player.length()>0));
            }
            if (!ready.get()) throw new Exception("No playable track");
            AtomicBoolean playing=new AtomicBoolean();
            runOnMainSync(() -> {
                player.play();
                playing.set(player.playing);
                player.sleepAfter(900);
            });
            if (!playing.get()) throw new Exception("Could not start playback");
            SystemClock.sleep(1500);
            runOnMainSync(() -> playing.set(player.playing || player.sleepMinutes()!=0));
            if (playing.get()) throw new Exception("Timer did not pause playback");
            if (Music.history(ctx).length()==0) throw new Exception("No history snapshot");
            if (player.choice.mode!=1 && Music.nativeComposer(ctx)) throw new Exception("Classic default missing");
            for (String kind:new String[]{"WAV","FLAC","MP3"}) {
                java.io.File file=java.io.File.createTempFile("export", ".tmp",ctx.getCacheDir());
                try {
                    Music.perform(ctx,player.score,file,kind,"{\"room\":3,\"tuning\":1,\"speed\":90}",new AtomicBoolean());
                    try (java.io.DataInputStream in=new java.io.DataInputStream(new java.io.FileInputStream(file))) {
                        int magic=in.readInt();
                        if (file.length()<4096 || (kind.equals("MP3") ? magic>>>21!=2047 :
                                magic!=(kind.equals("WAV")?0x52494646:0x664c6143)))
                            throw new Exception("Invalid "+kind+" output");
                    }
                } finally { file.delete(); }
            }
            android.widget.ImageButton cast=activity.findViewById(R.id.cast_output);
            if (cast==null || !cast.isShown() || cast.isSelected()) throw new Exception("Missing Cast button");
            TestOutput output=new TestOutput();
            runOnMainSync(() -> {
                player.connect(output);
                player.seek(2000);
                playing.set(player.playing && output.running && output.at==2000
                        && cast.isSelected() && cast.getContentDescription().toString().contains(output.name()));
                player.pause();
            });
            if (!playing.get() || output.running) throw new Exception("Remote playback/seek/pause failed");
            runOnMainSync(cast::performClick);
            if (cast.isSelected() || !output.closed || player.remote!=null) throw new Exception("Cast button disconnect failed");
            TestOutput again=new TestOutput();
            runOnMainSync(() -> {
                player.connect(again);
                player.play();
                playing.set(again.running);
                player.quit();
            });
            if (!playing.get() || !again.closed || again.running) throw new Exception("Remote quit failed");
            result.putString("result","PASS: WAV/FLAC/MP3 exports, playback, timed pause, history, simulated remote controls and quit");
            status=Activity.RESULT_OK;
        } catch (Exception e) {
            result.putString("result","FAIL: "+e);
        } finally {
            if (bound) ctx.unbindService(link);
            if (activity!=null) runOnMainSync(activity::finish);
            finish(status,result);
        }
    }
}
