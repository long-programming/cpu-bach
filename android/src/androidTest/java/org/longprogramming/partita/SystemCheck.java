package org.longprogramming.partita;

import android.content.Context;
import android.os.SystemClock;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Generate the same requests as tests.systems_parity inside the installed APK. */
final class SystemCheck {
    static String capture(Context ctx) throws Exception {
        File file = new File(ctx.getCacheDir(), "systems.zip");
        AtomicBoolean stop = new AtomicBoolean();
        long[] times = new long[128];
        int count = 0;
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(file))) {
            for (int i = 0; i < 128; i++) {
                int seed = i < 126 ? i : (i == 126 ? 32768 : 65535);
                for (int mode = 6; mode <= 16; mode++) {
                    Selection s = new Selection();
                    s.mode = mode;
                    s.seed = seed;
                    s.instrument = seed % 13 - 1;
                    s.tempo = seed % 2 == 0 ? 36 + seed % 165 : 0;
                    long start = SystemClock.elapsedRealtimeNanos();
                    String score = Music.render(ctx, s, stop).toString();
                    if (mode == 16) times[i] = SystemClock.elapsedRealtimeNanos() - start;
                    zip.putNextEntry(new ZipEntry(mode + "-" + seed + ".json"));
                    zip.write(score.getBytes(StandardCharsets.UTF_8));
                    zip.closeEntry();
                    count++;
                }
            }
        }
        long first = times[0];
        Arrays.sort(times);
        return "Captured " + count + " scores. Invention first / median (ms) "
                + first / 1e6 + " / " + times[64] / 1e6;
    }
}
