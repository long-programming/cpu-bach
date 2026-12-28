/* A repeated minor chord can inherit the prior vote, including the
   caller's initial value when the first units in the span are major. */
static u32 inflect_minor_line(u32 startUnit, u32 lengthUnits, u32 initialVote) {
    const u32 end = startUnit + lengthUnits;
    const u32 mark = load(MARKS + 4 * startUnit);
    const u32 lead = (mark & 244) == 4 ? mark - 4 : ~0u;
    const u32 width = load(WIDTH);
    u32 vote = initialVote;

    for (u32 unit = startUnit; (int32_t)unit < (int32_t)end; ++unit) {
        u32 key = signed_byte(load8(KEYS + unit));
        if (!(key & 32)) continue;
        u32 chord = load(CHORDS + 4 * unit);
        u32 next = chord;
        for (u32 distance = 1; ; ++distance) {
            next = load(CHORDS + 4 * (unit + distance));
            if (next != chord || (int32_t)distance >= (int32_t)lengthUnits) break;
        }

        /* Harmony supplies the initial bias. Strong votes have magnitude 99. */
        u32 current = subtract_chord_root(chord, key);
        u32 following = subtract_chord_root(next, key);
        u32 previousVote = vote;
        vote = -99u;
        if ((current == 7 || current == 71 || current == 59) && following == 32)
            vote = 99;
        if ((current == 7 && following == 8) || current == 32) vote = -1u;
        if (current == 37) vote = -3u;
        if (current == 66) vote = 99;

        /* Count stepwise approaches, including one tick beyond the unit.
           Give the marked voice twice the weight of another part. */
        u32 exceptionVoice = ~0u, exceptionTick = 0;
        const u32 classes = PITCH_CLASSES - (key & 15);
        for (u32 voice = 0; voice < 4; ++voice) {
            if (unit && voice != lead && signed_byte(load8(KEYS + unit - 1)) != key)
                continue;
            const u32 line = PITCH_GRID + 1840 * voice + width * unit;
            const u32 weight = voice == lead ? 4 : 2;
            u32 prior = signed_byte(load8(line - 1)), priorTick = 0;
            if ((int32_t)prior <= 0) prior = ~0u;
            for (u32 tick = 0; (int32_t)tick <= (int32_t)width; ++tick) {
                u32 pitch = signed_byte(load8(line + tick));
                if ((int32_t)pitch <= 0) continue;
                u32 chromatic = signed_byte(load8(classes + pitch));
                u32 degree = load(DEGREE_TABLE + 4 * chromatic);
                if (prior != ~0u && absolute_signed_value(prior - pitch) <= 3) {
                    u32 from = load(DEGREE_TABLE + 4 * signed_byte(load8(classes + prior)));
                    u32 motion = degree - from;
                    if (motion == 1 || motion == -6u) {
                        if ((tick && from == 6) || chromatic == 11 || (tick < width && degree == 6))
                            vote += weight;
                    } else if (motion == -1u || motion == 6) {
                        if ((tick && from == 5) || chromatic == 8 || (tick < width && degree == 5))
                            vote -= weight;
                        if (exceptionVoice == ~0u && tick && from == 5) {
                            exceptionVoice = voice;
                            exceptionTick = priorTick;
                        }
                    }
                }
                if (degree == 5 && tick < width &&
                    (exceptionVoice != voice || exceptionTick != priorTick))
                    exceptionVoice = ~1u;
                priorTick = tick;
                prior = pitch;
            }
        }
        if (unit > startUnit && chord == load(CHORDS + 4 * (unit - 1)) &&
            chord != key && previousVote && absolute_signed_value(vote) < 50)
            vote = previousVote;

        /* Apply the decision to the current unit only. A descending
           exception always takes the lower member of its pair. */
        if (!vote) continue;
        for (u32 voice = 0; voice < 4; ++voice) {
            u32 line = PITCH_GRID + 1840 * voice + width * unit;
            for (u32 tick = 0; (int32_t)tick < (int32_t)width; ++tick) {
                u32 pitch = signed_byte(load8(line + tick));
                if ((int32_t)pitch <= 0) continue;
                u32 chromatic = signed_byte(load8(classes + pitch));
                if (chromatic < 8 || chromatic >= 12) continue;
                int lower = (voice == exceptionVoice && tick == exceptionTick) || (int32_t)vote < 0;
                if (lower && (chromatic & 1)) store8(line + tick, pitch - 1);
                if (!lower && !(chromatic & 1)) store8(line + tick, pitch + 1);
            }
        }
    }
    return end;
}
