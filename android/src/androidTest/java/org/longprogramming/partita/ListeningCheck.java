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
    @Override public void onCreate(Bundle args) { super.onCreate(args); start(); }
    @Override public void onStart() {
        Context ctx=getTargetContext();
        Bundle result=new Bundle();
        boolean bound=false;
        Activity activity=null;
        int status=Activity.RESULT_CANCELED;
        try {
            if (!ctx.getPackageName().endsWith(".debug")) throw new Exception("Use the debug build");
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
            TestOutput output=new TestOutput();
            runOnMainSync(() -> {
                player.connect(output);
                player.seek(2000);
                playing.set(player.playing && output.running && output.at==2000);
                player.pause();
            });
            if (!playing.get() || output.running) throw new Exception("Remote playback/seek/pause failed");
            runOnMainSync(() -> {
                player.play();
                playing.set(output.running);
                player.quit();
            });
            if (!playing.get() || !output.closed || output.running) throw new Exception("Remote quit failed");
            result.putString("result","PASS: playback, timed pause, history, simulated remote controls and quit");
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
