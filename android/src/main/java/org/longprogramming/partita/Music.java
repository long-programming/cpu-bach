package org.longprogramming.partita;

import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.os.BatteryManager;
import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.*;
import org.json.*;

/** Files are private to this installation. One atomic write per completed score. */
final class Music {
    static final int TARGET = 2 * 3600_000;
    static final int LIMIT = 240;
    static volatile Runnable progress;
    static synchronized PyObject bridge(Context c) {
        if (!Python.isStarted()) Python.start(new AndroidPlatform(c.getApplicationContext()));
        return Python.getInstance().getModule("bridge");
    }
    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("player", Context.MODE_PRIVATE);
    }
    static boolean charging(Context c) {
        // isCharging() alone can lag when the cable is removed.
        Intent b=c.registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
        if (b==null || b.getIntExtra(BatteryManager.EXTRA_PLUGGED,0)==0) return false;
        int status=b.getIntExtra(BatteryManager.EXTRA_STATUS,0);
        return status==BatteryManager.BATTERY_STATUS_CHARGING || status==BatteryManager.BATTERY_STATUS_FULL;
    }
    static File root(Context c) { return c.getNoBackupFilesDir(); }
    static File disc(Context c) { return new File(root(c), "music.dat"); }
    static boolean nativeComposer(Context c) {
        return new File(c.getApplicationInfo().nativeLibraryDir, "libclassic.so").isFile();
    }
    static boolean classicAvailable(Context c) {
        return nativeComposer(c) || disc(c).length() > 1088;
    }
    static JSONObject render(Context c, Selection s, AtomicBoolean stop) throws Exception {
        String lib = c.getApplicationInfo().nativeLibraryDir
                + (nativeComposer(c) ? "/libclassic.so" : "/libpartita.so");
        String text = bridge(c).callAttr("render", root(c).getPath(), lib,
                s.array().toString(), stop).toString();
        return new JSONObject(text);
    }
    static File file(Context c, String key) {
        return new File(root(c), key+".gz");
    }
    static void write(Context c, String key, JSONObject score) throws IOException {
        File tmp = File.createTempFile("writing", ".tmp", root(c));
        try {
            try (OutputStream out = new GZIPOutputStream(new FileOutputStream(tmp))) {
                out.write(score.toString().getBytes(StandardCharsets.UTF_8));
            }
            Files.move(tmp.toPath(), file(c,key).toPath(), StandardCopyOption.ATOMIC_MOVE);
        } finally {
            tmp.delete();
        }
    }
    static JSONObject read(Context c, String key) throws Exception {
        try (InputStream in = new GZIPInputStream(new FileInputStream(file(c,key)));
             ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
            byte[] buf = new byte[8192];
            int len;
            while ((len = in.read(buf)) != -1) bytes.write(buf,0,len);
            return new JSONObject(bytes.toString("UTF-8"));
        }
    }
    // A single active profile. Played files remain in the ring until replaced
    // on charge. The cursor can cycle through them indefinitely on battery.
    static synchronized void reset(Context c) {
        File[] entries = root(c).listFiles((dir,name) -> name.startsWith("queue-"));
        if (entries != null) for (File f : entries) f.delete();
        prefs(c).edit().remove("queue").remove("profile").remove("cursor").apply();
    }
    static JSONArray queue(Context c) {
        try { return new JSONArray(prefs(c).getString("queue","[]")); }
        catch (JSONException e) { return new JSONArray(); }
    }
    static int duration(JSONArray a) {
        int ms=0;
        for (int i=0;i<a.length();i++) ms+=Math.abs(a.optInt(i));
        return ms;
    }
    // Negative durations mark played entries. Keep them usable offline until
    // the charging job replaces each with a fresh piece.
    static int nextSlot(JSONArray a) {
        for (int i=0;i<a.length();i++) if (a.optInt(i)<0) return i;
        return a.length();
    }
    static synchronized boolean full(Context c) {
        JSONArray a = queue(c);
        return nextSlot(a)==a.length() && (a.length()>=LIMIT || duration(a)>=TARGET);
    }
    static synchronized boolean add(Context c, Selection s, JSONObject score, AtomicBoolean stop)
            throws Exception {
        SharedPreferences p = prefs(c);
        if (stop.get() || !charging(c) || !p.getBoolean("saver",false)
                || !s.profile().equals(p.getString("profile","")) || full(c)) return false;
        JSONArray a = queue(c);
        int slot = nextSlot(a);
        write(c,"queue-"+slot,score);
        a.put(slot,score.getInt("ms"));
        p.edit().putString("queue",a.toString()).apply();
        return true;
    }
    static synchronized JSONObject cachedNext(Context c, Selection s) throws Exception {
        SharedPreferences p = prefs(c);
        JSONArray a = queue(c);
        if (a.length()==0 || !s.profile().equals(p.getString("profile",""))) return null;
        int i = p.getInt("cursor",0) % a.length();
        JSONObject result = read(c,"queue-"+i);
        a.put(i,-Math.abs(a.getInt(i)));
        p.edit().putInt("cursor",i+1).putString("queue",a.toString()).apply();
        return result;
    }
}
