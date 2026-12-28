package org.longprogramming.partita;

import android.os.*;
import android.view.ContextThemeWrapper;
import android.widget.Toast;
import androidx.mediarouter.app.MediaRouteChooserDialog;
import com.google.android.gms.cast.*;
import com.google.android.gms.cast.framework.*;
import com.google.android.gms.cast.framework.media.RemoteMediaClient;
import com.google.android.gms.common.*;
import java.net.InetAddress;
import java.util.concurrent.*;
import org.json.*;

/** Google Cast sender. Discover devices only after the user opens Cast. */
final class Casting extends RemoteMediaClient.Callback implements RemoteOutput, SessionManagerListener<CastSession> {
    static final boolean ENABLED=true;
    private final SessionManager manager;
    private final ConcertService service;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private RemoteMediaClient client;
    private CastStream stream;
    private String name;
    private InetAddress address;
    private int generation,at=-1;
    private boolean ready,closed,requested;
    private final Runnable timeout=() -> fail("Cast did not respond. Check the receiver and Wi-Fi.");

    static void choose(MainActivity screen,ConcertService service) {
        if (GoogleApiAvailability.getInstance().isGooglePlayServicesAvailable(screen)!=ConnectionResult.SUCCESS) {
            Toast.makeText(screen,"Google Play services are needed for Cast. Local playback is available.",Toast.LENGTH_LONG).show();
            return;
        }
        CastContext.getSharedInstance(screen,ForkJoinPool.commonPool())
            .addOnSuccessListener(screen, ctx -> {
                if (screen.isFinishing() || service.remote!=null) return;
                SessionManager manager=ctx.getSessionManager();
                Casting output=new Casting(manager,service);
                CastSession existing=manager.getCurrentCastSession();
                if (existing!=null && existing.isConnected()) {
                    output.onSessionStarted(existing,"");
                    return;
                }
                ContextThemeWrapper theme=new ContextThemeWrapper(screen,androidx.appcompat.R.style.Theme_AppCompat_DayNight);
                MediaRouteChooserDialog chooser=new MediaRouteChooserDialog(theme);
                chooser.setRouteSelector(ctx.getMergedSelector());
                chooser.setOnDismissListener(d -> output.main.postDelayed(() -> {
                    if (!output.requested && output.client==null) output.close();
                },1000));
                chooser.show();
            }).addOnFailureListener(screen,e -> Toast.makeText(screen,"Cast is unavailable.",Toast.LENGTH_LONG).show());
    }
    private Casting(SessionManager manager,ConcertService service) {
        this.manager=manager;
        this.service=service;
        manager.addSessionManagerListener(this,CastSession.class);
    }
    private void fail(String reason) {
        if (closed) return;
        if (service.remote==this) service.disconnect(reason);
        else {
            if (reason!=null) Toast.makeText(service,reason,Toast.LENGTH_LONG).show();
            close();
        }
    }
    @Override public void onSessionStarting(CastSession session) {
        requested=true;
        main.postDelayed(timeout,30000);
    }
    @Override public void onSessionStarted(CastSession session,String id) {
        if (closed || client!=null) return;
        main.removeCallbacks(timeout);
        client=session.getRemoteMediaClient();
        CastDevice device=session.getCastDevice();
        if (device==null || client==null || device.getInetAddress()==null) {
            fail("No local Cast receiver address available."); return;
        }
        address=device.getInetAddress();
        name=device.getFriendlyName();
        client.registerCallback(this);
        service.connect(this);
    }
    @Override public void onSessionStartFailed(CastSession s,int code) { fail("Could not connect to Cast."); }
    @Override public void onSessionEnded(CastSession s,int code) { fail(null); }
    @Override public void onSessionEnding(CastSession s) {}
    @Override public void onSessionResuming(CastSession s,String id) {}
    @Override public void onSessionResumed(CastSession s,boolean suspended) { onSessionStarted(s,""); }
    @Override public void onSessionResumeFailed(CastSession s,int code) { fail("Could not resume Cast."); }
    @Override public void onSessionSuspended(CastSession s,int code) { fail("Cast disconnected."); }

    private boolean idle() { return client.getPlayerState()==MediaStatus.PLAYER_STATE_IDLE; }
    @Override public String name() { return name; }
    @Override public int position() {
        if (ready && client!=null && !idle()) at=(int)Math.max(0,client.getApproximateStreamPosition());
        return at;
    }
    @Override public void play(JSONObject score,int start) {
        if (ready && !idle()) { if (!client.isPlaying()) client.play(); return; }
        unload();
        int ticket=generation;
        at=start;
        main.postDelayed(timeout,30000);
        worker.execute(() -> {
            try {
                JSONArray data=score.getJSONArray("notes");
                int[][] notes=new int[data.length()][3];
                for (int i=0;i<notes.length;i++) {
                    JSONArray note=data.getJSONArray(i);
                    for (int j=0;j<3;j++) notes[i][j]=note.getInt(j);
                }
                CastWave wave=new CastWave(notes,score.getInt("total"),score.getInt("ms"),score.getInt("inst"));
                CastStream source=new CastStream(address,wave);
                main.post(() -> {
                    if (closed || ticket!=generation) { source.close(); return; }
                    stream=source;
                    MediaMetadata metadata=new MediaMetadata(MediaMetadata.MEDIA_TYPE_MUSIC_TRACK);
                    metadata.putString(MediaMetadata.KEY_TITLE,score.optString("title"));
                    metadata.putString(MediaMetadata.KEY_ARTIST,"Partita");
                    MediaInfo media=new MediaInfo.Builder(source.url).setStreamType(MediaInfo.STREAM_TYPE_BUFFERED)
                        .setContentType("audio/wav").setMetadata(metadata).setStreamDuration(score.optInt("ms")).build();
                    MediaLoadRequestData load=new MediaLoadRequestData.Builder().setMediaInfo(media)
                        .setCurrentTime(at).setAutoplay(service.playing).build();
                    client.load(load).setResultCallback(result -> {
                        if (closed || ticket!=generation) return;
                        main.removeCallbacks(timeout);
                        if (!result.getStatus().isSuccess()) { fail("Cast could not load the audio. Check Wi-Fi."); return; }
                        ready=true;
                        if (!service.playing) client.pause();
                    });
                });
            } catch (Exception e) {
                main.post(() -> { if (ticket==generation) fail("Unable to open the Cast stream."); });
            }
        });
    }
    @Override public void pause() {
        if (client!=null && !client.isPaused() && !idle()) client.pause();
    }
    @Override public void seek(int ms) {
        at=ms;
        if (ready && !idle()) client.seek(new MediaSeekOptions.Builder().setPosition(ms).build());
    }
    @Override public void onStatusUpdated() {
        if (!ready || closed || service.remote!=this) return;
        if (idle()) {
            ready=false;
            if (client.getIdleReason()==MediaStatus.IDLE_REASON_FINISHED) service.remoteEnded();
            else fail("Cast playback stopped.");
        } else if (client.isPaused() && service.playing) service.pause();
        else if (client.isPlaying() && !service.playing) service.play();
    }
    @Override public void unload() {
        generation++;
        main.removeCallbacks(timeout);
        ready=false;
        at=-1;
        if (stream!=null) {
            stream.close();
            stream=null;
            if (client!=null && !idle()) client.stop();
        }
    }
    @Override public void close() {
        if (closed) return;
        closed=true;
        manager.removeSessionManagerListener(this,CastSession.class);
        if (client!=null) client.unregisterCallback(this);
        unload();
        worker.shutdownNow();
        if (client!=null && manager.getCurrentCastSession()!=null) manager.endCurrentSession(true);
    }
}
