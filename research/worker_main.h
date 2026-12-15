static u32 selected_type;

int main(int argc, char **argv) {
    if (argc != 4) return 10;
    unsigned long seed = strtoul(argv[1], NULL, 10);
    unsigned long form = strtoul(argv[2], NULL, 10);
    long home = strtol(argv[3], NULL, 10);
    if (seed > 65535 || form >= 16 || home < -1 || home > 43) return 11;
    FILE *tables = fopen("tables.dat", "rb");
    if (!tables || fread(mem + 0x522f8, 1, 0x9ec4, tables) != 0x9ec4) return 12;
    fclose(tables);

    switch (setjmp(done)) {
    case 0:
        break;
    case 1:
        /* The reference reports the menu type even if the composer changed it. */
        store(FORM_TYPE, selected_type);
#ifdef MEASURE
        fwrite(covered, 1, sizeof covered, stderr);
#endif
        return fwrite(mem + 0x52000, 1, 0x21000, stdout) == 0x21000 ? 0 : 13;
    default:
        return error_code;
    }

    store(0x57314, -1);  /* playback idle */
    store(RANDOM_STATE, seed);
    store(0x524b0, 10);
    store(0x52e38, 1);  /* explicit seed */
    sp = 0xf0000;
    lr = 0xf1000;
    initialize_26a54();
    lr = 0xf1000;
    reset_score_26aa8();
    r6 = form;
    r7 = ~0u;
    choose_form_31828();
    selected_type = load(FORM_TYPE);
    store(RANDOM_STATE, seed);
    r0 = (u32)home;
    compose_0f54c();
    return 14;  /* the normal path exits at the score boundary */
}
