package org.longprogramming.partita;

import android.app.job.*;
import android.content.*;
import android.os.*;
import android.util.Log;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.*;

/** Android may defer work. Recheck power between pieces and cancel mid-search. */
public final class FillJob extends JobService {
    private static final int ID = 42;
    private AtomicBoolean active;
    private final Handler main = new Handler(Looper.getMainLooper());
    static void cancel(Context c) {
        c.getSystemService(JobScheduler.class).cancel(ID);
    }
    static void schedule(Context c, Selection s) {
        SharedPreferences p = Music.prefs(c);
        JobScheduler jobs = c.getSystemService(JobScheduler.class);
        if (!p.getBoolean("saver",false)) {
            jobs.cancel(ID);
            return;
        }
        if (!s.profile().equals(p.getString("profile",""))) {
            jobs.cancel(ID);
            Music.reset(c);
            p.edit().putString("profile",s.profile()).putString("base",s.array().toString())
                    .remove("issue").apply();
        }
        if (Music.full(c) || jobs.getPendingJob(ID)!=null) return;
        jobs.schedule(new JobInfo.Builder(ID,new ComponentName(c,FillJob.class))
                .setRequiresCharging(true).setRequiresStorageNotLow(true).setPersisted(true).build());
    }

    // With no playback the bound service may already have been released
    // before the task is swiped. Also check here when Android starts a job.
    private boolean removed() {
        return getSystemService(android.app.ActivityManager.class).getAppTasks().isEmpty();
    }
    @Override public boolean onStartJob(JobParameters params) {
        final AtomicBoolean stop = new AtomicBoolean();
        active = stop;
        SharedPreferences prefs = Music.prefs(this);
        if (!prefs.getBoolean("saver",false) || removed()) return false;
        final String base = prefs.getString("base","[]");
        new Thread(() -> {
            android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
            boolean retry = false;
            try {
                Selection s = new Selection(new JSONArray(base));
                int form = s.form;
                while (!stop.get() && !Music.full(this) && !removed()) {
                    if (!Music.charging(this)) { retry = true; break; }
                    s = s.next(form);
                    JSONObject score = Music.render(this,s,stop);
                    if (removed()) break;
                    if (!Music.add(this,s,score,stop)) { retry = true; break; }
                    form = score.getInt("form");
                    prefs.edit().remove("issue").apply();
                    update();
                }
            } catch (Exception e) {
                if (!stop.get()) {
                    Log.e("Partita","Could not fill queue",e);
                    prefs.edit().putString("issue","Queue paused. Tap to retry.").apply();
                    update();
                }
            }
            final boolean again = retry;
            main.post(() -> {
                if (active==stop) {
                    active = null;
                    jobFinished(params,again);
                }
            });
        },"Partita charging queue").start();
        return true;
    }
    private void update() {
        Runnable r = Music.progress;
        if (r!=null) main.post(r);
    }
    @Override public boolean onStopJob(JobParameters p) {
        if (active!=null) active.set(true);
        active = null;
        return true;
    }
}
