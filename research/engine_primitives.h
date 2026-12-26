/* Handwritten replacements. Inputs and results follow the 32-bit worker ABI.
   The generator resolves each CALL(address) against the same routine catalog.
   The caller owns the active part of the emulated stack. */
static void f_00ce4(void) {
    /* No effect at this hook in the offline worker. */
}

static void f_00cf4(void) {
    /* No effect at this hook in the offline worker. */
}

static void f_11d3c(void) {
    do {
        if (load(PLAYER_PENDING)) CALL(42a90);
        CALL(40a1c);
    } while (r0 != ~0u && (int32_t)r0 <= 124);
    r1 = units_in(60);
    r0 = 0;
    CALL(381a4);
    r0 = 0x52e14;
    store(r0, 1);
}

static void f_1296c(void) {
    for (r0 = 0; r0 < 10; ++r0) store(0x52e4c + 4*r0, ~0u);
    store(0x52e0c, ~0u);
    store(SECTION_START, 0);
}

static void f_17b54(void) {
    store(FORM_TYPE, 13);
    r0 = 1;
    CALL(18118);
}

static void f_1a08c(void) {
    u32 pitch = (int32_t)r0 % 12;
    while ((int32_t)pitch < (int32_t)(r1 - 6u)) pitch += 12;
    r0 = pitch;
}

static void f_1addc(void) {
    CALL(11d3c);
}

static void f_2247c(void) {
    u32 start = r0, length = r1;
    for (u32 i = 0; (int32_t)i <= (int32_t)length; ++i) {
        u32 path = load(PATH_OFFSET) + i;
        store(CHORDS + 4*(start + i), load(PATH_CHORDS + 4*path));
        store8(KEYS + start + i, load(PATH_KEYS + 4*i));
    }
}

static void f_23d28(void) {
    u32 width = load(WIDTH), tick = width * r1;
    u32 lane = PITCH_GRID + 1840*r0;
    u32 i = 0;
    do {
        r0 = (int8_t)load8(lane + tick + i);
        if ((int32_t)r0 > 0) return;
    } while ((int32_t)++i < (int32_t)width);
}

static void f_24284(void) {
    store(INSTRUCTION_COUNT, 0);
    for (u32 i = 0; i < 32; ++i) store(INSTRUCTIONS + 16*i, ~0u);
    for (r0 = 0; r0 < 4; ++r0) store8(0x54184 + r0, 0);
}

static void f_24660(void) {
    u32 offset = r0 - (r1 & 15) + 12;
    u32 pitch_class = (int8_t)load8(PITCH_CLASSES + offset);
    u32 octave = (int32_t)offset / 12;
    r0 = 7*octave + load(0x524d4 + 4*pitch_class);
}

static void f_26a54(void) {
    CALL(22360);
    for (u32 i = 0; i < 8; ++i) {
        store(0x554e8 + 4*i, i);
        store(0x5550c + 4*i, 0);
    }
    r0 = 0x5550c;
}

static void f_26c7c(void) {
    CALL(26cc8);
    for (u32 i = 0; i < 32; ++i)
        store(SAVED_WEIGHTS + 4*i, load(PREFERENCES + 4*i));
    CALL(26d6c);
}

static void f_26cc8(void) {
    static const unsigned weights[] = {4, 6, 8, 11, 16};
    for (u32 i = 0; i < 32; ++i) {
        r0 = 5;
        CALL(4ad6c);
        store(PREFERENCES + 4*i, weights[r0]);
    }
    r0 = PREFERENCES;
}

static void f_27078(void) {
    for (r0 = 0; r0 < 32; ++r0)
        store(PREFERENCES + 4*r0, load(SAVED_WEIGHTS + 4*r0));
}

static void f_270b4(void) {
    for (u32 i = 0; i < 32; ++i) {
        u32 slot = PREFERENCES + 4*i;
        int32_t weight = load(slot);
        r0 = weight ? 64 / weight : 0;
        if (weight) store(slot, r0);
    }
}

static void f_27de0(void) {
    u32 voice = r0, unit = r1, allow_third = r2;
    u32 chord = load(CHORDS + 4*unit);
    if (chord == ~0u) chord = load(LOCAL_KEY);
    u32 center = load(REGISTERS + 4*voice);
    for (u32 i = 1; i <= 12; ++i) {
        u32 pitch = i & 1 ? center + i/2 : center - i/2;
        r0 = pitch;
        r1 = chord;
        CALL(36e34);
        u32 role = r0;
        r0 = pitch;
        if (role == 1 || (role == 2 && voice != 3 && allow_third)) break;
    }
}

static void f_27ea0(void) {
    if ((int32_t)load(SUBJECT_LENGTH) <= 4) return;
    if (load(WIDTH) == 3) {
        if (r0 & 4) r0 &= ~1u;
    } else {
        if (r0 == 15 || r0 == 5) --r0;
        if ((r0 & 12) == 8) r0 = 8;
    }
}

static void f_2bcdc(void) {
    u32 end = PITCH_GRID + 1840*r0 + r2;
    r3 = (int8_t)load8(end);
    u32 pitch_class = (int8_t)load8(PITCH_CLASSES + r3);
    u32 grade = load(UPCOMING + 4*pitch_class);
    if (r0 == 3) grade *= 2;
    CALL(2bd78);
    r0 += grade;
}

static void f_2c440(void) {
    for (r0 = 0; r0 < 8; ++r0) {
        store(RANKED_LINES + 40*r0, -9999);
        store(RANKED_LINES + 40*r0 + 4, -9999);
    }
    store(0x54730, 0);
}

static void f_2c5bc(void) {
    for (int i = 7; i > (int32_t)r0; --i) {
        u32 slot = RANKED_LINES + 40*i;
        for (u32 j = 0; j < 40; j += 4)
            store(slot + j, load(slot + j - 40));
    }
}

static void f_36124(void) {
    for (r0 = 0; r0 < 8; ++r0) {
        store(0x55674 + 4*r0, 0);
        store(0x55654 + 4*r0, 0);
        store(0x55634 + 4*r0, 0);
        store(0x55694 + 4*r0, -999);
    }
}

static void f_36d3c(void) {
    u32 key = load(CURRENT_KEY);
    u32 pitch_class = (int8_t)load8(PITCH_CLASSES + r0 - (key & 15) + 12);
    u32 mask = key & 32 ? load(0x55730 + 4*load(MINOR_MODE)) : load(0x5573c);
    r0 = load(0x525e0 + 4*pitch_class) & mask;
}

static void f_36f94(void) {
    int root = (int)(r0 & 15) - (int)(r1 & 15);
    if (root < 0) root += 12;
    r0 = (r0 & 0xfff0) | (u32)root;
}

static void f_36fd8(void) {
    u32 root = (r0 & 15) + (r1 & 15);
    if (root >= 12) root -= 12;
    r0 = (r0 & 0xfff0) | root;
}

static void f_37ccc(void) {
    r1 = units_in(1024) + 17*r1;
    r2 = 16;
    r3 = 0;
    CALL(37ea0);
}

static void f_37d0c(void) {
    u32 destination = r0;
    r0 = units_in(1024) + 17*r1;
    r1 = destination;
    r2 = 16;
    r3 = 0;
    CALL(37ea0);
}

static void f_40a1c(void) {
    r0 = load(PLAYER_POSITION);
}

static void f_42a90(void) {
    store(PLAYER_PENDING, 0);
    r0 = PLAYER_PENDING;
}

static void f_494a4(void) {
    store(DANCE_SELECTOR, r0);
    r0 = DANCE_SELECTOR;
    CALL(494f8);
}

static void f_494c4(void) {
    store(DANCE_SELECTOR, r0);
}

static void f_494dc(void) {
    r0 = load(DANCE_SELECTOR);
}

static void f_4ad6c(void) {
    u32 bound = r0;
    store(DRAW_COUNT, load(DRAW_COUNT) + 1);
    lr = 0x4ad94;
    CALL(4adf0);
    r0 = sar(bound * r0, 15);
}

static void f_4add8(void) {
    store(RANDOM_STATE, r0);
}

static void f_4adf0(void) {
    u32 state = 0x015a4e35u * load(RANDOM_STATE) + 1;
    store(RANDOM_STATE, state);
    r1 = 32767;
    ip = 0x015a4e35;
    r0 = (state >> 16) & 32767;
}

static void f_4ae94(void) {
    if ((int32_t)r0 < (int32_t)r1) r0 = r1;
    if ((int32_t)r0 > (int32_t)r2) r0 = r2;
}

static void f_4aec8(void) {
    if ((int32_t)r0 < 0) r0 = 0u - r0;
}

static void f_4aef4(void) {
    r0 = ((int32_t)r0 > 0) - ((int32_t)r0 < 0);
}

static void f_4c9b8(void) {
    r0 = 0;
}
