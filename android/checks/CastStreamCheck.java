package org.longprogramming.partita;

import java.io.*;
import java.net.*;
import java.util.Arrays;
import javax.sound.sampled.*;

/** Host-only transport checks. No Play services or receiver needed. */
public final class CastStreamCheck {
    private static byte[] request(String url,String method,String range,int status) throws IOException {
        HttpURLConnection c=(HttpURLConnection)new URL(url).openConnection(Proxy.NO_PROXY);
        c.setRequestMethod(method);
        c.setConnectTimeout(2000);
        c.setReadTimeout(3000);
        if (range!=null) c.setRequestProperty("Range",range);
        try {
            if (c.getResponseCode()!=status) throw new AssertionError(c.getResponseCode());
            if (status>=400) return null;
            try (InputStream in=c.getInputStream()) { return in.readAllBytes(); }
        } finally { c.disconnect(); }
    }
    public static void main(String[] args) throws Exception {
        File file=File.createTempFile("audio", ".wav");
        file.deleteOnExit();
        byte[] fixture=new byte[176400];
        new java.util.Random(42).nextBytes(fixture);
        AudioFormat format=new AudioFormat(44100,16,2,true,false);
        try (AudioInputStream input=new AudioInputStream(new ByteArrayInputStream(fixture),format,44100)) {
            AudioSystem.write(input,AudioFileFormat.Type.WAVE,file);
        }
        String url;
        CastWave wave=new CastWave(file);
        try (CastStream stream=new CastStream(InetAddress.getByName("127.0.0.1"),wave)) {
            url=stream.url;
            byte[] data=request(url,"GET",null,200);
            if (data.length!=wave.size || data.length!=176444) throw new AssertionError("Wrong length");
            try (AudioInputStream pcm=AudioSystem.getAudioInputStream(new ByteArrayInputStream(data))) {
                if (pcm.getFrameLength()!=44100 || pcm.getFormat().getSampleSizeInBits()!=16)
                    throw new AssertionError("WAV header");
                if (!Arrays.equals(pcm.readAllBytes(),fixture)) throw new AssertionError("Changed samples");
            }
            if (request(url,"HEAD",null,200).length!=0) throw new AssertionError("HEAD body");
            request(url,"OPTIONS",null,204);
            request(url+"x","GET",null,404);
            request(url,"POST",null,405);
            request(url,"GET","bytes=999999-",416);
            request(url,"GET","bytes=90-1",416);
            if (!Arrays.equals(request(url,"GET","bytes=-301",206),Arrays.copyOfRange(data,data.length-301,data.length)))
                throw new AssertionError("Suffix");
            for (int pos:new int[]{0,5,43,44,167,32113,82140}) {
                int end=Math.min(data.length,pos+19173);
                byte[] section=request(url,"GET","bytes="+pos+"-"+(end-1),206);
                if (!Arrays.equals(section,Arrays.copyOfRange(data,pos,end))) throw new AssertionError("Seek "+pos);
            }
        }
        try { request(url,"GET",null,200); throw new AssertionError("Still serving"); }
        catch (ConnectException expected) {}
        System.out.println("Cast WAV, HTTP controls, seek, invalid requests and shutdown passed");
    }
}
