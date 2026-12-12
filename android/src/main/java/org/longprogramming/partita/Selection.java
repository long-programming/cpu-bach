package org.longprogramming.partita;

import org.json.JSONArray;
import java.util.concurrent.ThreadLocalRandom;

/** The complete reproducible input, including weighted concert context. */
final class Selection {
    int mode, seed = 42, form = 2, instrument = 1, preset, tempo, index, previous = -1;
    Selection() {}
    Selection(JSONArray a) {
        mode = a.optInt(0);
        seed = a.optInt(1);
        form = a.optInt(2);
        instrument = a.optInt(3);
        preset = a.optInt(4);
        tempo = a.optInt(5);
        index = a.optInt(6);
        previous = a.optInt(7);
    }
    JSONArray array() {
        return new JSONArray().put(mode).put(seed).put(form).put(instrument)
                .put(preset).put(tempo).put(index).put(previous);
    }
    String profile() {
        return mode+"-"+form+"-"+instrument+"-"+preset+"-"+tempo;
    }
    Selection next(int lastForm) {
        Selection s = new Selection(array());
        s.seed = (seed + ThreadLocalRandom.current().nextInt(1,65536)) % 65536;
        s.previous = lastForm;
        s.index = (index + 1) % 48;
        return s;
    }
}
