package org.longprogramming.partita;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

/** A single, temporary, read-only audio resource scoped to the chosen receiver. */
final class CastStream implements Closeable {
    private final InetAddress peer;
    private final ServerSocket server;
    private final Set<Socket> open=ConcurrentHashMap.newKeySet();
    private final ExecutorService pool=Executors.newFixedThreadPool(3);
    private final String path="/"+UUID.randomUUID()+".wav";
    private final CastWave wave;
    final String url;

    CastStream(InetAddress receiver,CastWave audio) throws IOException {
        peer=receiver;
        wave=audio;
        InetAddress local;
        try (DatagramSocket probe=new DatagramSocket()) {
            probe.connect(receiver,8009);
            local=probe.getLocalAddress();
        }
        server=new ServerSocket(0,4,local);
        String host=local.getHostAddress();
        if (host.contains(":")) host="["+host+"]";
        url="http://"+host+":"+server.getLocalPort()+path;
        pool.execute(this::accept);
    }

    private void accept() {
        try {
            while (!server.isClosed()) {
                Socket socket=server.accept();
                open.add(socket);
                if (open.size()>2 || !peer.equals(socket.getInetAddress()) || server.isClosed()) {
                    open.remove(socket);
                    socket.close();
                    continue;
                }
                pool.execute(() -> {
                    try (Socket s=socket) {
                        s.setSoTimeout(5000);
                        serve(s.getInputStream(),s.getOutputStream());
                    } catch (IOException ignored) { /* A seek closes the old request. */ }
                    finally { open.remove(socket); }
                });
            }
        } catch (IOException | RejectedExecutionException end) { close(); }
    }
    private static void send(OutputStream out,String header) throws IOException {
        out.write(("HTTP/1.1 "+header+"\r\nConnection: close\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
    }
    private void serve(InputStream raw,OutputStream out) throws IOException {
        BufferedInputStream in=new BufferedInputStream(raw);
        StringBuilder request=new StringBuilder();
        while (request.length()<16384) {
            int c=in.read();
            if (c==-1) return;
            request.append((char)c);
            int n=request.length();
            if (c=='\n' && n>=4 && request.substring(n-4).equals("\r\n\r\n")) break;
        }
        String[] lines=request.toString().split("\r\n");
        String[] start=lines[0].split(" ");
        if (request.length()>=16384 || start.length!=3 || !start[1].equals(path)) {
            send(out,"404 Not Found"); return;
        }
        String cors="Access-Control-Allow-Origin: *\r\nAccess-Control-Allow-Headers: Range, Content-Type\r\n"
            +"Access-Control-Allow-Methods: GET, HEAD, OPTIONS\r\nAccess-Control-Expose-Headers: Content-Range, Accept-Ranges\r\n";
        if ("OPTIONS".equals(start[0])) { send(out,"204 No Content\r\n"+cors+"Content-Length: 0"); return; }
        if (!"HEAD".equals(start[0]) && !"GET".equals(start[0])) { send(out,"405 Method Not Allowed"); return; }
        int from=0,to=wave.size;
        String status="200 OK\r\n";
        for (String line:lines) {
            if (!line.regionMatches(true,0,"Range:",0,6)) continue;
            try {
                String bytes=line.substring(6).trim();
                if (!bytes.matches("bytes=[0-9]*-[0-9]*")) throw new NumberFormatException();
                String[] pair=bytes.substring(6).split("-",-1);
                if (pair[0].isEmpty()) from=Math.max(0,to-Integer.parseInt(pair[1]));
                else {
                    from=Integer.parseInt(pair[0]);
                    if (!pair[1].isEmpty()) to=Math.min(to-1,Integer.parseInt(pair[1]))+1;
                }
                if (from>=to) throw new NumberFormatException();
            } catch (NumberFormatException invalid) {
                send(out,"416 Range Not Satisfiable\r\nContent-Range: bytes */"+wave.size); return;
            }
            status="206 Partial Content\r\nContent-Range: bytes "+from+"-"+(to-1)+"/"+wave.size+"\r\n";
            break;
        }
        send(out,status+cors+"Content-Type: audio/wav\r\nCache-Control: no-store\r\nAccept-Ranges: bytes\r\nContent-Length: "+(to-from));
        if ("GET".equals(start[0])) wave.write(out,from,to);
    }
    @Override public void close() {
        try { server.close(); } catch (IOException ignored) {}
        for (Socket s:open) try { s.close(); } catch (IOException ignored) {}
        pool.shutdownNow();
    }
}
