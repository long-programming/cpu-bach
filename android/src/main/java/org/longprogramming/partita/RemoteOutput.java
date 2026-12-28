package org.longprogramming.partita;

import org.json.JSONObject;

/** Playback destination. The service keeps ownership of the queue and history. */
interface RemoteOutput {
    String name();
    int position();
    void play(JSONObject score,int start);
    void pause();
    void seek(int ms);
    void unload();
    void close();
}
