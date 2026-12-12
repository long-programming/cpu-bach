# Partita for Android

Partita 0.1 is an offline player for 64-bit ARM and x86 Android devices running Android 8.0 or later. The first build was tested on an Android 15 x86-64 virtual phone. Real-world battery life, Bluetooth devices and individual phone MIDI synthesizers still need hardware testing.

<img src="../examples/Partita-Android.png" width="310" alt="The Android player showing a four-voice fugue in G major, with continuous play and Battery saver on">

## First listen

Open the signed APK on your phone to install. Start **Partita** and press **Play**. The first piece is a Studio fugue at seed 42. Tap the gold composer name to switch engines.

* **Studio variations** uses the reconstructed key planner and Partita's own arrangements. It works immediately, as do the four historical musical games.
* **C.P.U. Bach · 3DO** uses the original composition routines from your own recognized US disc. Select the single-track MODE1/2352 BIN or a ZIP containing one BIN. Keep the player open until import finishes. It needs temporary space for the input file, up to 320 MiB. No BIOS is needed.
* **C. P. E. Bach, Kirnberger and the waltz attributed to Mozart** use the same historical transcriptions as the desktop version. See [sources and notices](../research/sources.md).

For Studio or 3DO, select a concert to draw from its weighted forms and instruments, or choose a specific form and instrument. All seven concerts, 16 forms and 12 instrument choices are available. Set **Fugue**, **Harpsichord**, **100 bpm** and seed **42** in 3DO mode to reproduce the [published MIDI](../examples/Fugue-42.mid). The phone supplies its own MIDI sounds. The [report recording](https://long-programming.github.io/cpu-bach/#listen) uses a desktop SoundFont.

Tap the piano roll or scrub the timeline to seek. Tap the star to save or remove a selection in **Classics**. These are reproducible settings, so a saved 3DO selection still needs the import. **Export MIDI** saves a playable file through the system picker. **Continuous play** advances after each piece. Android's media session provides background playback and transport controls. The roll stops updating when the activity leaves the screen.

## Battery saver

1. Select the composer and settings you want to hear. Switch on **Battery saver** and connect the charger. Turn on **Continuous play** for hands-free listening.
2. Android schedules a charging job when storage permits. The counter below the switch shows how much music is ready. Allow time for Android to start the job. Long 3DO searches can take several seconds per score.
3. The job stores compressed MIDI, note and display data until the queue reaches about two hours or 240 pieces. It rechecks power between pieces and cancels an in-progress search when Android stops the job. Played scores remain available until replaced on charge.
4. On battery, **New piece** and continuous playback cycle through the queue without running the composer. An empty queue repeats the current piece. Tap the queue description to refresh the collection, which discards the old queue.

Manual setting changes, imports and loading a Classic can still trigger composition on battery. Changing the engine, form, concert, instrument or tempo replaces the active queue when saver is enabled. Disabling saver stops the job and restores fresh generation for each new piece. The app keeps the last score for relaunch. Actual energy use depends on the phone, synthesizer and audio output.

## Local data and implementation

The APK contains no disc image, original program, preset dump or BIOS. It requests no network access or general storage access. After checking SHA-256 fingerprints for the executable and preset payload, the app retains those two resources in private, non-backed-up storage and deletes the temporary input. The original BIN or ZIP can then be moved off the phone. Use **⋮ → Remove imported 3DO music data** to clear the import and queue. Clearing app storage also removes Classics.

[Chaquopy](https://chaquo.com/chaquopy/doc/current/android.html) runs the shared Python engines. A [bounded interpreter](src/main/c/notes.c) executes a big-endian ARM instruction subset inside a private 1 MiB memory image. It has no guest file, OS or device services. The [phone wrapper](src/main/python/phonearm.py) limits instructions and elapsed time per movement. The desktop and phone share [score decoding](../research/score.py). As on KDE, this reproduces isolated composition calls. The original concert controller, hardware timbres and console graphics are outside this implementation.

## Build and check

The tested Linux build uses JDK 17, Gradle 8.13, Android SDK platform 35, build tools 35.0.0, Clang and LLD 21 on PATH. Set JAVA_HOME and ANDROID_HOME. Android Gradle Plugin 8.10.1 and Chaquopy 17.2.0 are pinned in [build.gradle](build.gradle). The native interpreter is freestanding and has no NDK library dependencies. Gradle copies a fixed list of Python modules and historical data. The build does not need the original game.

From the repository root, with a test device selected in adb, run

```sh
cd android
gradle assembleDebug lintDebug
adb install -r build/outputs/apk/debug/Partita-debug.apk
adb shell am start -n org.longprogramming.partita/.MainActivity
```

For a distributable build use `gradle assembleRelease` and sign the resulting unsigned APK with your own key using `apksigner`. Keep the key private. Updates to an existing install require the same signing key.

For the optional differential test on x86-64 Linux, complete the [desktop disc setup](../README.md#enable-the-original-3do-composer) and run from the repository root

```sh
android/build-native
.venv/bin/python android/verify.py
```

The test compares the interpreter's scores and traces to Unicorn for all 16 forms at seed 42 and two explicit key cases. It checks cancellation, the six composer choices and byte equality with the published MIDI. For a device check, import the disc, export the seed-42 fugue and compare it with `examples/Fugue-42.mid`. Then fill a queue, disconnect power and try pause, resume and next with the screen off. The KDE weight editor, extra visualizations and WAV export remain desktop features.

An additional Linux check runs the ARM64 binary from your locally built APK under Unicorn, then compares its chorale and fugue with the desktop worker. It requires `readelf`. Nested emulation can take several minutes, so this test alone extends the wall-clock allowance fivefold. Use `.venv/bin/python android/verify_arm64.py /path/to/Partita.apk`.
