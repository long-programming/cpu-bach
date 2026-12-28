/* Composition defaults for a fresh, zero-filled workspace. The engine uses
   big-endian words in its shared arrays, even on a little-endian host. */

static void put_words(u32 base, const int *values, u32 count) {
    for (u32 i = 0; i < count; ++i) store(base + 4 * i, (u32)values[i]);
}

/* Roots are semitones above the local tonic. These names assume C only
   to make the intervals readable. The engine transposes them at use. */
enum RelativeChord {
    Cmaj = 0, Ebmaj = 3, Fmaj = 5, Gmaj = 7, Abmaj = 8, Bbmaj = 10,
    Cmin = 32, Dmin = 34, Emin = 36, Fmin = 37, Gmin = 39, Amin = 41,
    Ddim = 48 + 2, Bdim = 48 + 11,
    C7 = 64, D7 = 66, Eb7 = 67, E7 = 68, G7 = 71, A7 = 73, Bb7 = 74, B7 = 75,
    Csdim7 = 112 + 1, Edim7 = 112 + 4, Fsdim7 = 112 + 6,
    Gdim7 = 112 + 7, Gsdim7 = 112 + 8, Bdim7 = 112 + 11,
    G64 = 128 + 7
};

static void build_scale_tables(void) {
    /* Lower the third for all minor forms, the sixth for harmonic and
       natural minor, and the seventh for natural minor only. */
    static const int major[] = {0, 2, 4, 5, 7, 9, 11};
    static const int degree[] = {0, 0, 1, 2, 2, 3, 3, 4, 5, 5, 6, 6};
    put_words(0x524b8, major, 7);
    put_words(DEGREE_TABLE, degree, 12);
    for (u32 mode = 0; mode < 4; ++mode) {
        u32 mask = 0;
        for (u32 i = 0; i < 7; ++i) {
            u32 pitch = major[i];
            if (mode < 3 && i == 2) --pitch;
            if ((mode == 0 || mode == 2) && i == 5) --pitch;
            if (mode == 2 && i == 6) --pitch;
            if (mode < 3) store(0x556c0 + 4 * (7 * mode + i), pitch);
            mask |= 1u << pitch;
        }
        store(0x55730 + 4 * mode, mask);
    }
    for (u32 i = 0; i < 16; ++i) store(0x525e0 + 4 * i, 1u << i);
    for (u32 i = 0; i < 12; ++i) {
        /* Circle of fifths, with six sharps preferred to six flats. */
        store(0x53074 + 4 * i, (7 * i + 5) % 12 - 5);
        u32 distance = i <= 6 ? i : 12 - i;
        u32 grade = distance == 0 ? 2 : distance <= 2 ? 39 :
                    distance <= 4 ? 0 : distance == 5 ? 3 : 4;
        store8(0x55714 + i, grade);
    }
    /* Probe unison first, then alternate below and above the target. */
    for (u32 step = 1; step <= 6; ++step) {
        store(0x541ec + 4 * (2 * step - 1), 0u - step);
        store(0x541ec + 4 * (2 * step), step);
    }
}

static void build_route_tables(void) {
    /* Pairwise substitutions when a section changes mode. */
    static const int swaps[] = {
        Cmaj,Cmin, Dmin,Ddim, Emin,Ebmaj, Fmaj,Fmin, Gmaj,Gmaj,
        Amin,Abmaj, Bdim,Bbmaj, Gmaj,Gmin, B7,Bb7
    };
    /* Index zero is home. The five draws use indices 1 through 5.
       Repeated proposals double the probability of that move. */
    static const int proposals[] = {
        Cmaj,Gmaj,Fmaj,Amin,Emin,Fmaj, Cmin,Fmin,Ebmaj,Gmin,Ebmaj,Bbmaj
    };
    static const int pivots[] = {
        Dmin,Emin,Fmaj,Gmaj,Amin,C7,E7, Ebmaj,Fmin,Gmin,Abmaj,Bbmaj,C7,Eb7
    };
    static const int vocabulary[] = {
        Cmaj,Dmin,Emin,Fmaj,Gmaj,Amin,Bdim,G7,D7,C7,
        Cmin,Ddim,Ebmaj,Fmin,Gmaj,Abmaj,Bbmaj,G7,D7,C7
    };
    /* The longer and shorter expansion searches use 14 and 8 possible
       starting positions. Each row closes on its tonic. */
    static const int longRoutes[] = {
        Cmaj,C7,Fmaj,Bdim,Bdim,B7,Emin,E7,Amin,A7,Dmin,D7,Gmaj,Bdim7,Cmaj,
        Cmin,Edim7,Fmin,-1,Bbmaj,-1,Ebmaj,-1,Abmaj,-1,Ddim,-1,Gmaj,-1,Cmin
    };
    static const int shortRoutes[] = {
        Cmaj,B7,Emin,C7,Fmaj,D7,Gmaj,G7,Cmaj,
        Cmin,Bb7,Ebmaj,C7,Fmin,D7,Gmaj,G7,Cmin
    };
    put_words(0x52ffc, swaps, 18);
    put_words(0x53044, proposals, 12);
    put_words(0x53c38, pivots, 14);
    put_words(0x53c70, vocabulary, 20);
    put_words(0x577e0, longRoutes, 30);
    put_words(0x578a0, shortRoutes, 18);
}

static void build_harmonic_graphs(void) {
    /* Each row gives a source, its class and an ordered successor list.
       Order and duplicate destinations affect traversal and tie breaking.
       The sentinel ends a row. Zero is a valid destination. */
    static const struct {
        int source, group, next[8];
    } rules[] = {
        {Cmaj,0,{Fmaj,G7,Amin,Dmin,C7,Edim7,Cmaj,-1}},
        {Gmaj,1,{Cmaj,G7,Amin,E7,C7,Gsdim7,-1}},
        {G7,1,{Cmaj,Amin,E7,C7,Gsdim7,-1}},
        {Bdim,1,{Emin,Cmaj,G7,Amin,-1}},
        {G64,2,{G7,Fsdim7,-1}},
        {Dmin,2,{G7,Bdim,G64,-1}},
        {Fmaj,2,{Bdim,G7,Dmin,G64,D7,-1}},
        {Amin,3,{Dmin,Fmaj,D7,Fsdim7,G7,-1}},
        {Emin,3,{Amin,A7,Csdim7,-1}},
        {C7,3,{Fmaj,-1}}, {D7,2,{G7,-1}},
        {A7,3,{Dmin,D7,-1}}, {E7,4,{Amin,A7,-1}},
        {Edim7,3,{Fmaj,-1}}, {Fsdim7,2,{G7,G64,-1}},
        {Csdim7,3,{Dmin,Fsdim7,-1}}, {Gsdim7,4,{Amin,Csdim7,-1}},

        {Cmin,0,{Fmin,G7,Ddim,C7,Edim7,-1}},
        {Gmaj,1,{Cmin,G7,Abmaj,-1}},
        {G7,1,{Cmin,Abmaj,Bdim,-1}},
        {Bdim,1,{Cmin,Gmaj,Abmaj,-1}},
        {Bdim7,1,{Cmin,Abmaj,-1}},
        {Ddim,2,{G7,Ebmaj,-1}},
        {Fmin,2,{G7,Ddim,Bdim,Bbmaj,-1}},
        {Abmaj,3,{Ddim,Ebmaj,Bbmaj,D7,Fsdim7,-1}},
        {Ebmaj,3,{Abmaj,Bbmaj,Gmin,-1}},
        {Bbmaj,4,{Ebmaj,Cmin,-1}}, {Gmin,4,{Fmin,Abmaj,-1}},
        {C7,3,{Fmin,-1}}, {D7,2,{G7,-1}}, {Eb7,4,{Abmaj,-1}},
        {Edim7,3,{Fmin,-1}}, {Fsdim7,2,{G7,-1}}, {Gdim7,4,{Abmaj,-1}}
    };
    _Static_assert(sizeof rules / sizeof *rules == 2 * 17, "incomplete harmonic graph");
    for (u32 i = 0; i < 34; ++i) {
        u32 row = 0x53554 + 40 * i;
        store(row, rules[i].source);
        store(row + 4, rules[i].group);
        for (u32 j = 0; j < 8; ++j) {
            int destination = rules[i].next[j];
            store(row + 8 + 4 * j, destination);
            if (destination == -1) break;
        }
    }
}

static void build_voice_tables(void) {
    /* Five prelude patterns, three voices per pattern, eight positions.
       Positive selectors 1..5 choose an existing voice candidate. A 15
       means descend one scale step. Zero and -1 pass through unchanged. */
    static const int8_t patterns[5][3][8] = {
        {{0,3,2,1,-1,-1,-1,-1}, {4,-1,4,-1,2,15,2,3}, {5,-1,-1,-1,3,-1,4,-1}},
        {{0,0,3,2,1,3,2,1}, {0,4,-1,-1,-1,-1,-1,-1}, {5,-1,-1,-1,-1,-1,-1,-1}},
        {{1,2,15,2,3,2,15,2}, {0}, {5,-1,-1,-1,4,-1,-1,-1}},
        {{0,4,3,2,1,2,3,2}, {0,0,0,0,4,-1,-1,-1}, {5,-1,-1,-1,-1,-1,-1,-1}},
        {{0,2,1,15,1,2,15,2}, {0,0,3,-1,0,0,3,-1}, {5,-1,-1,-1,4,-1,-1,-1}}
    };
    for (u32 pattern = 0; pattern < 5; ++pattern)
        for (u32 voice = 0; voice < 3; ++voice)
            for (u32 tick = 0; tick < 8; ++tick)
                store8(0x530e0 + 24 * pattern + 8 * voice + tick, patterns[pattern][voice][tick]);

    /* Signed search offsets, motion bias and attack bonuses. */
    static const int8_t weights[][16] = {
        {2,4,4,-2,-4,0,0,0,0,0,0,4,4,8,0,-8},
        {0,2,6,4,-2,-2,0,0,0,0,0,1,1},
        {3,0,0,1,2}
    };
    for (u32 bank = 0; bank < 3; ++bank)
        for (u32 i = 0; i < 16; ++i)
            store8(0x54650 + 16 * bank + i, weights[bank][i]);
    static const int phase[] = {8,2,6,4,7,3,5,3};
    put_words(PHASE_WEIGHTS, phase, 8);
}

static void initialize_composition_defaults(void) {
    static const u32 unset[] = {
        GROUP, 0x52e20, 0x52e34, 0x530dc, 0x53b34, 0x54578,
        0x5496c, 0x54970, PLAYER_POSITION
    };
    for (u32 i = 0; i < sizeof unset / sizeof *unset; ++i) store(unset[i], ~0u);
    store(0x5246c, 50);
    store(FORM_TYPE, 7);
    store(WIDTH, 4);
    store(PERIOD, 2);
    store(0x525dc, 1);
    store(METER_MASK, 255);
    store(0x52fec, 2);
    store(0x52ff8, 1);
    store(0x531c0, 15);
    store(0x5334c, 15);
    for (u32 i = 0; i < 3; ++i) store(0x540cc + 4 * i, 8);
    store(0x54150, 16);
    for (u32 i = 0; i < 32; ++i) store(PREFERENCES + 4 * i, 8);
    store(0x5497c, 1);
    store(0x572f8, 1);
    store(RANDOM_STATE, 1);
    build_scale_tables();
    build_route_tables();
    build_harmonic_graphs();
    build_voice_tables();
}
