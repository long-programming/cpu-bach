package org.longprogramming.partita;

import android.content.Context;
import android.media.*;
import android.os.SystemClock;
import android.view.Surface;
import com.chaquo.python.PyObject;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.IntConsumer;
import static android.media.MediaCodec.*;

/** Offline AVC/AAC encoder. Never uses wall time as a presentation timestamp. */
final class MovieExport {
    private static final int RATE=44100, FPS=30;
    private static final long SECOND=1000000L;

    static void write(Context c,String snapshot,File output,String settings,AtomicBoolean cancel,
                      IntConsumer progress) throws Exception {
        File wav=File.createTempFile("movie-", ".wav",c.getCacheDir());
        try {
            int bpm=Music.perform(c,new org.json.JSONObject(snapshot),wav,"WAV",settings,cancel);
            PyObject module=com.chaquo.python.Python.getInstance().getModule("partita.video");
            module.callAttr("phone_level",wav.getPath(),cancel);
            try (PyObject movie=module.callAttr("phone",snapshot,bpm,settings);
                 RandomAccessFile pcm=new RandomAccessFile(wav,"r")) {
                // Python wave.writeframesraw always emits a canonical stereo PCM header.
                pcm.seek(44);
                int frames=movie.get("frames").toInt();
                MediaFormat avc=MediaFormat.createVideoFormat("video/avc",MovieCanvas.SIZE,MovieCanvas.SIZE);
                avc.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
                avc.setInteger(MediaFormat.KEY_BIT_RATE,5000000);
                avc.setInteger(MediaFormat.KEY_FRAME_RATE,FPS);
                avc.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL,2);
                MediaFormat aac=MediaFormat.createAudioFormat("audio/mp4a-latm",RATE,2);
                aac.setInteger(MediaFormat.KEY_AAC_PROFILE,MediaCodecInfo.CodecProfileLevel.AACObjectLC);
                aac.setInteger(MediaFormat.KEY_BIT_RATE,192000);
                MediaMuxer mux=new MediaMuxer(output.getPath(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
                try (Track video=new Track(avc); Track audio=new Track(aac);
                     MovieCanvas canvas=new MovieCanvas()) {
                    Surface surface=video.codec.createInputSurface();
                    try {
                        video.codec.start();
                        audio.codec.start();
                        canvas.open(surface);
                        encode(movie,frames,pcm,video,audio,canvas,mux,cancel,progress);
                        mux.stop();
                    } finally { surface.release(); }
                } finally { mux.release(); }
            }
        } finally { wav.delete(); }
    }

    private static final class Track implements AutoCloseable {
        final MediaCodec codec;
        final BufferInfo info=new BufferInfo();
        int track=-1;
        boolean done,ended;

        Track(MediaFormat format) throws IOException {
            codec=MediaCodec.createEncoderByType(format.getString(MediaFormat.KEY_MIME));
            try { codec.configure(format,null,null,CONFIGURE_FLAG_ENCODE); }
            catch (RuntimeException e) { codec.release(); throw e; }
        }

        boolean drain(MediaMuxer mux,boolean started) {
            if (done || (!started && track>=0)) return false;
            int id=codec.dequeueOutputBuffer(info,1000);
            if (id==INFO_OUTPUT_FORMAT_CHANGED) {
                track=mux.addTrack(codec.getOutputFormat());
                return true;
            }
            if (id<0) return false;
            try {
                if (info.size>0 && info.presentationTimeUs>=0 && (info.flags & BUFFER_FLAG_CODEC_CONFIG)==0) {
                    mux.writeSampleData(track,codec.getOutputBuffer(id),info);
                }
                done=(info.flags & BUFFER_FLAG_END_OF_STREAM)!=0;
            } finally { codec.releaseOutputBuffer(id,false); }
            return true;
        }

        @Override public void close() { codec.release(); }
    }

    private static void encode(PyObject movie,int frames,RandomAccessFile pcm,Track video,Track audio,
                               MovieCanvas canvas,MediaMuxer mux,AtomicBoolean cancel,
                               IntConsumer progress) throws Exception {
        int f=0;
        long samples=0, last=SystemClock.elapsedRealtime();
        boolean started=false;
        byte[] bytes=new byte[4096];
        while (!video.done || !audio.done) {
            if (cancel.get()) throw new InterruptedIOException();
            boolean changed=video.drain(mux,started);
            changed|=audio.drain(mux,started);
            if (!started && video.track>=0 && audio.track>=0) {
                mux.start();
                started=true;
            }
            // Hold each encoder after format negotiation until both tracks are registered.
            if (!audio.ended && (started || audio.track<0) &&
                    (!started || video.ended || samples*FPS <= (long)f*RATE)) {
                int id=audio.codec.dequeueInputBuffer(1000);
                if (id>=0) {
                    ByteBuffer input=audio.codec.getInputBuffer(id);
                    input.clear();
                    int count=(int)Math.min(pcm.length()-pcm.getFilePointer(),
                            Math.min(bytes.length,input.remaining()/4*4));
                    pcm.readFully(bytes,0,count);
                    input.put(bytes,0,count);
                    audio.ended=count==0;
                    audio.codec.queueInputBuffer(id,0,count,samples*SECOND/RATE,
                            audio.ended?BUFFER_FLAG_END_OF_STREAM:0);
                    samples+=count/4;
                    changed=true;
                }
            }
            if (!video.ended && (started || video.track<0) &&
                    (!started || audio.ended || samples*FPS >= (long)f*RATE)) {
                if (f==frames) {
                    video.codec.signalEndOfInputStream();
                    video.ended=true;
                } else {
                    try (PyObject commands=movie.callAttr("commands",f)) {
                        canvas.render(commands.toString(),f*1000000000L/FPS);
                    }
                    if (f%15==0) progress.accept(f*100/frames);
                    f++;
                }
                changed=true;
            }
            if (changed) last=SystemClock.elapsedRealtime();
            else if (SystemClock.elapsedRealtime()-last>30000)
                throw new IOException("Media encoder stalled");
        }
    }
}
