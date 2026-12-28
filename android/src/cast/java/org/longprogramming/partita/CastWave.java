package org.longprogramming.partita;

import java.io.*;
import java.nio.*;
import java.util.Arrays;

/**
 * Random-access 16-bit mono WAV for receivers without MIDI synthesis.
 * Each request renders bounded blocks directly from score time. A seek
 * therefore needs neither a full PCM allocation nor a temporary file.
 */
final class CastWave {
    private static final int RATE=44100, BLOCK=8192, TABLE=4096;
    private static final float[] SIN=new float[TABLE];
    static {
        for (int i=0;i<TABLE;i++) SIN[i]=(float)Math.sin(2*Math.PI*i/TABLE);
    }
    private final byte[] header;
    private final Tone[] notes;
    final int size;

    private static final class Tone {
        final int start,end,step,attack,decay;
        final float second,third;
        Tone(int[] note,double scale,int inst) {
            start=(int)Math.round(note[0]*scale);
            end=start+Math.max(1,(int)Math.round(note[1]*scale));
            double hz=440*Math.pow(2,(note[2]-69)/12.0);
            step=(int)Math.round(hz*4294967296.0/RATE);
            attack=inst<=3?100:800;
            decay=inst==0?RATE:inst==1?RATE/3:0;
            second=hz*2>=RATE/2?0:switch(inst) {
                case 1,3,4,7,11 -> .48f;
                case 5,6,9 -> .09f;
                default -> .25f;
            };
            third=hz*3>=RATE/2?0:switch(inst) {
                case 1,3,7,8,11 -> .29f;
                case 2,4,9 -> .19f;
                default -> .05f;
            };
        }
        void mix(int frame,int count,float[] buffer) {
            int a=Math.max(frame,start),b=Math.min(frame+count,end+1200);
            int phase=(a-start)*step;
            for (int i=a;i<b;i++,phase+=step) {
                float gain=Math.min(1f,(i-start)/(float)attack)*Math.min(1f,(end+1200-i)/1200f);
                if (decay!=0) gain*=decay/(float)(decay+i-start);
                buffer[i-frame]+=gain*(SIN[phase>>>20]+second*SIN[(2*phase)>>>20]+third*SIN[(3*phase)>>>20]);
            }
        }
    }

    CastWave(int[][] data,int ticks,int ms,int instrument) {
        if (ms<=0 || ms>7200000 || ticks<=0) throw new IllegalArgumentException("Invalid duration");
        int frames=(int)(ms*(long)RATE/1000);
        notes=new Tone[data.length];
        for (int i=0;i<data.length;i++) notes[i]=new Tone(data[i],frames/(double)ticks,instrument);
        size=44+frames*2;
        header=ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN)
            .putInt(0x46464952).putInt(size-8).putInt(0x45564157).putInt(0x20746d66)
            .putInt(16).putShort((short)1).putShort((short)1).putInt(RATE).putInt(2*RATE)
            .putShort((short)2).putShort((short)16).putInt(0x61746164).putInt(size-44).array();
    }

    void write(OutputStream out,int offset,int until) throws IOException {
        if (offset<44) {
            out.write(header,offset,Math.min(until,44)-offset);
            offset=44;
        }
        float[] mix=new float[BLOCK];
        byte[] bytes=new byte[2*BLOCK];
        while (offset<until) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedIOException();
            int frame=(offset-44)/2, skip=offset&1;
            int n=Math.min(BLOCK,(until-offset+skip+1)/2);
            Arrays.fill(mix,0);
            for (Tone t:notes) {
                if (t.start<frame+n && t.end+1200>frame) t.mix(frame,n,mix);
            }
            for (int i=0;i<n;i++) {
                int v=(int)(mix[i]*6500/(1+.12f*Math.abs(mix[i])));
                v=Math.max(-32768,Math.min(32767,v));
                bytes[2*i]=(byte)v;
                bytes[2*i+1]=(byte)(v>>8);
            }
            int length=Math.min(until-offset,2*n-skip);
            out.write(bytes,skip,length);
            offset+=length;
        }
    }
}
