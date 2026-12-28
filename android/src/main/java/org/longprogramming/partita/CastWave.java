package org.longprogramming.partita;

import java.io.*;

/** Serve the same rendered stereo performance the phone is playing. */
final class CastWave {
    private final File file;
    final int size;

    CastWave(File file) throws IOException {
        this.file=file;
        long bytes=file.length();
        if (bytes<=44 || bytes>Integer.MAX_VALUE) throw new IOException("Invalid WAV size");
        size=(int)bytes;
    }

    void write(OutputStream out,int from,int to) throws IOException {
        try (RandomAccessFile input=new RandomAccessFile(file,"r")) {
            input.seek(from);
            byte[] buffer=new byte[32768];
            while (from<to) {
                int count=Math.min(buffer.length,to-from);
                input.readFully(buffer,0,count);
                out.write(buffer,0,count);
                from+=count;
            }
        }
    }
}
