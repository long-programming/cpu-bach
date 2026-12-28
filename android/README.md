# Partita for Android

[**Download Partita for Android 0.4.1**](https://github.com/long-programming/cpu-bach/releases/download/android-v0.4.1/Partita-Android.apk) · [SHA-256](https://github.com/long-programming/cpu-bach/releases/download/android-v0.4.1/Partita-Android.apk.sha256) · [Release notes](https://github.com/long-programming/cpu-bach/releases/tag/android-v0.4.1)

**New in 0.4.1** · Choose **Counterpoint → Mathematical counterpoint** for a four-part invention. Open **Sound → Instrument bank** to try Partita Chamber. Import your own US disc to add the original C.P.U. Bach instruments. If you already imported it in 0.4.0, choose **⋮ → Imported 3DO data → Import again** once.

One APK supports 64-bit ARM and x86 devices running Android 8.0 or later. It plays offline and includes optional Google Cast. Install over 0.4.0 or either 0.3.0 edition to keep your data. A fresh public installation opens in Studio. Import your own US 3DO disc to enable **C.P.U. Bach · Classic (3DO)**. The [local standalone build](../README.md#standalone-classic-edition) stays private.

<p align="center">
  <img src="../examples/Partita-Android.png" width="310" alt="Partita 0.4.0 playing the mathematical fugue with the Cast button beside the menu">
  <img src="../examples/Partita-Sound.png" width="310" alt="SoundFont, acoustics, tuning and voice controls in Sound and tempo">
</p>

## First listen with 0.4

Choose **Sound → Instrument bank** to switch between **Partita · built-in** (the default), **Partita Chamber**, **C.P.U. Bach · Original** after disc import, and your last custom SF2. Press **Apply** to save. The same panel controls acoustics, tuning, concert pitch, tempo and voice balance. See [sound and tempo](../README.md#sound-and-tempo-in-04) for details. **Restore C.P.U. Bach Classic** keeps the current seed and returns to the Classic harpsichord fugue. A build without the standalone C library requires a verified US disc import to use the original algorithm.

Install over your existing public version to keep saved selections. Start **Partita** and press **Play**. A new session normally chooses a random seed. Select **⋮ → On launch** to resume instead. Tap the gold composer name to switch engines.

Locally built Classic editions start in **C.P.U. Bach · Classic** with a harpsichord fugue. Upgrading to a Classic build replaces the old Studio starting selection once. Other saved selections and subsequent composer choices resume as before.

* **Studio variations** uses the reconstructed key planner and Partita's own arrangements. It works immediately, as do the four historical games and eleven additional composers.
* **C.P.U. Bach · Classic** uses the standalone C composer. All 16 forms work immediately. For original concert weights and instrument recordings, choose **⋮ → Import 3DO disc**.
* Builds without Classic instead offer **C.P.U. Bach · Classic (3DO)**, which uses the original composition routines from your own recognized US disc. Select the single-track MODE1/2352 BIN or a ZIP containing one BIN. Keep the player open until import finishes. It needs temporary space for the input file, up to 320 MiB. No BIOS is needed.
* **C. P. E. Bach, Kirnberger and the waltz attributed to Mozart** use the same historical transcriptions as the desktop version. See [sources and notices](../research/sources.md).

For Studio, Classic or 3DO, select a concert to draw from its weighted forms and instruments, or choose a specific form and instrument. All seven concerts, 16 forms and 12 instrument choices are available. Set **Fugue**, **Harpsichord**, **100 bpm** and seed **42** in Classic or 3DO mode to reproduce the [published MIDI](../examples/Fugue-42.mid). The app renders audio with FluidSynth and the selected SoundFont. The [report recording](https://long-programming.github.io/cpu-bach/#listen) uses a desktop SoundFont.

Tap the piano roll or scrub the timeline to seek. Tap the star to save or remove a selection in **Classics**. Classic can open previous 3DO selections. Weighted choices depend on the installed preset weights. **Export** saves MIDI, WAV, FLAC or MP3 through the system picker. **Continuous play** advances after each piece. Android's media session provides background playback and transport controls. The roll stops updating when the activity leaves the screen.

### Composer menu

Tap the gold name to choose **Bach and Studio**, **Historical**, **Mathematical**, **Counterpoint** or **Experimental**. Tap a heading to expand it and a name to compose. The [additional systems](../README.md#choosing-a-composer) include a short explanation below playback. C.P.U. Bach is the default when available. The composer choice is remembered across launches.

## Listening and quitting

Use **⋮** for **Listening history**, **Sleep timer**, **On launch**, **Appearance** and **Battery saver settings**. History stores up to 100 played scores including the MIDI and piano roll on this device. Clearing it keeps your Classics. The timer pauses after 15, 30, 60 or 90 minutes. Resume starts paused at the saved position. A forced interruption can lose a few seconds. **System default** follows light and dark mode. Light, Dark and OLED black override it.

Home, switching apps and locking the screen keep music playing. Swipe Partita away from Recents or tap **⋮ → Quit Partita** to stop playback, disconnect Cast and stop preparing music until you reopen the app. The notification's Stop action ends playback. A normal pause leaves the media session available for a few minutes. Continuous play prepares the next local MIDI player early. Transitions depend on device support.

## Google Cast

Local playback works offline. Casting needs Google Play services and network access. Connect the phone and one receiver to the same trusted Wi-Fi network, then select the Cast icon just left of **⋮**. Selecting a device starts the current piece on that receiver. Use the usual transport controls or tap the filled Cast icon to return to the phone paused.

The phone serves the same rendered stereo WAV used for local playback for the [default media receiver](https://developers.google.com/cast/docs/web_receiver). The phone must stay on the network. Only the selected receiver address can request the current stream at its temporary, random HTTP URL. Audio is unencrypted on the local network. Network isolation, VPNs and speaker groups may prevent playback. Cast loads one piece at a time and transitions can have gaps. The new stereo path needs a hardware check.

## Battery saver

1. Select the composer and settings you want to hear. Switch on **Battery saver** and connect the charger. Turn on **Continuous play** for hands-free listening.
2. Android schedules a charging job when storage permits. The counter below the switch shows how much music is ready. Allow time for Android to start the job. Long 3DO searches can take several seconds per score.
3. The job stores compressed MIDI, note and display data until the queue reaches the selected 2, 4, 8 or 12 hours or the cap of 120 pieces per selected hour. It rechecks power between pieces and cancels an in-progress search when Android stops the job. Played scores remain available until replaced on charge.
4. On battery, **New piece** and continuous playback cycle through the queue without running the composer. An empty queue repeats the current piece. Tap the queue description to refresh the collection, which discards the old queue.

Manual setting changes, imports and loading a Classic can still trigger composition on battery. Changing the engine, form, concert, instrument or tempo replaces the active queue when saver is enabled. Disabling saver stops the job and restores fresh generation for each new piece. The app keeps the last score for relaunch. Actual energy use depends on the phone, synthesizer and audio output.

## Local data and implementation

Public builds contain no original program, instrument recordings, preset dump or BIOS. The file picker provides access to the selected file only. Both editions verify the US disc and save a 1,088-byte concert bank and a local SoundFont. The 3DO interpreter build also saves the executable. The app deletes the temporary image after import. You can then move the BIN or ZIP off the phone.

Imports from older releases still work. Choose **⋮ → Imported 3DO data → Import again** once to add the recordings. The instrument bank appears in **Sound** after import. Choose **Remove** in the same data menu to delete the private import and playback queue. This keeps saved pieces and custom SoundFonts.

[Chaquopy](https://chaquo.com/chaquopy/doc/current/android.html) runs the shared Python engines. In Classic, the [shared binding](../partita/classic.py) calls a freestanding C library with a separate 1 MiB workspace and cancellation flag per movement. In the legacy build a [bounded interpreter](src/main/c/notes.c) executes a big-endian ARM instruction subset inside a private 1 MiB memory image. It has no guest file, OS or device services. The [phone wrapper](src/main/python/phonearm.py) limits instructions and elapsed time per movement. The desktop and phone share [score decoding](../research/score.py). As on KDE, this reproduces isolated composition calls. The original concert controller, hardware timbres and console graphics are outside this implementation.

## Audio libraries

The [audio staging script](sound-libs.py) verifies SHA-256 digests of all three downloads. It requires curl, Clang, LLD and llvm-strip. The first build populates the Gradle user cache. Subsequent builds can use `--offline`.

* [FluidSynth 2.6.4](https://github.com/FluidSynth/fluidsynth/releases/tag/v2.6.4) and [libsndfile](https://github.com/libsndfile/libsndfile) are LGPL libraries. The Android archive supplies Oboe, FLAC, Ogg, Opus and Vorbis support libraries.
* [LAME 3.100](https://lame.sourceforge.io/) is LGPL. The script links a separate shared object from the pinned prefab static archive with 16 KiB alignment.
* The C++ runtime comes from the fbjni 0.7.0 archive. It is LLVM libc++ under Apache 2.0 with LLVM exceptions. See [audio library notices, license texts and sources](src/main/assets/audio-licenses/README.md).

## Build and check

The tested Linux build uses JDK 17, Gradle 8.13, Android SDK platform 35, build tools 35.0.0, Clang and LLD 21 on PATH. Set JAVA_HOME and ANDROID_HOME. Android Gradle Plugin 8.10.1 and Chaquopy 17.2.0 are pinned in [build.gradle](build.gradle). The interpreter and Classic composer are freestanding. Place the verified private C source at `local/standalone/composer.c` before building to include Classic. The adapter needs Python 3.10 or later. Keep the resulting Classic APK private. Gradle copies a fixed list of Python modules and historical data. The build does not need the original game. A private Classic build can also include your already converted `local/instruments/Partita.sf2` with `-PoriginalInstruments=true`. This is off by default. Keep any such APK private.

From the repository root, with a test device selected in adb, run

```sh
cd android
gradle assembleDebug lintDebug
adb install -r build/outputs/apk/debug/Partita-debug.apk
adb shell am start -n org.longprogramming.partita.debug/org.longprogramming.partita.MainActivity
```

Run `./checks/cast-stream` with JDK 17 to verify WAV decoding, seeking and HTTP lifecycle on the host. For device checks, use a disposable debug installation. The instrumentation changes playback and history.

```sh
gradle assembleDebug assembleDebugAndroidTest
adb install -r build/outputs/apk/debug/Partita-debug.apk
adb install -r build/outputs/apk/androidTest/debug/Partita-debug-androidTest.apk
adb shell am instrument -w org.longprogramming.partita.debug.test/org.longprogramming.partita.ListeningCheck
```

For a public build, use a clean checkout without `local/standalone/composer.c`. Run `gradle assembleRelease`. Confirm the APK excludes `libclassic.so` and sign it with your own key using `apksigner`. Keep the key private. Updates to an existing install require the same signing key.

### Composer parity

To test the installed debug APK and its test APK, run these commands from the repository root with one Android test device selected. The instrumentation writes a ZIP in the debug app cache. It leaves saved scores and preferences alone.

```sh
adb shell am instrument -w -e systems true org.longprogramming.partita.debug.test/org.longprogramming.partita.ListeningCheck
adb exec-out run-as org.longprogramming.partita.debug cat cache/systems.zip > local/systems.zip
/usr/bin/python3 -m tests.systems_parity --captures local/systems.zip
```

Expect 128 seeds per composer, including 0, 42, 32768 and 65535. The KDE test selects each composer and compares the displayed title, tempo, instrument, bar explanations, note events and MIDI bytes. For a manual spot check, tap the gold composer name, then **Counterpoint → Mathematical counterpoint**. The player shows **Four-part invention** and the key.

### Classic verification

On x86-64 Linux, run these commands from the repository root after building the APK. The first comparison uses the KDE worker and Android bridge, including weighted choices. The next two read the libraries directly from the APK. ARM64 requires Unicorn and `readelf`.

```sh
python3 native/build.py
/usr/bin/python3 -m tests.classic_parity
APK=android/build/outputs/apk/debug/Partita-debug.apk
python3 android/verify_classic.py "$APK"
.venv/bin/python android/verify_classic.py "$APK" --arm64
```

Each ABI must match the desktop workspace across 24 seeds and 16 choices, including the paired fugues. The aggregate digest must match the 408-movement ARM reference. To test the running debug app, choose Classic, seed 42, harpsichord and each explicit form with its default tempo. Save each completed score with `adb exec-out run-as org.longprogramming.partita.debug cat no_backup/current.gz | gzip -dc > "device-$form.json"` for form indices 0–15. Run `/usr/bin/python3 -m tests.classic_parity --captures .` to compare all notes, bar labels, titles, tempos and exact MIDI bytes with the desktop.

### Legacy verification

For the optional differential test on x86-64 Linux, complete the [desktop disc setup](../README.md#enable-the-original-3do-composer) and run from the repository root

```sh
android/build-native
.venv/bin/python android/verify.py
```

The test compares the interpreter's scores and traces to Unicorn for all 16 forms at seed 42 and two explicit key cases. It checks cancellation, the six composer choices and byte equality with the published MIDI. For a device check, import the disc, export the seed-42 fugue and compare it with `examples/Fugue-42.mid`. Then fill a queue, disconnect power and try pause, resume and next with the screen off. The KDE weight editor, extra visualizations and WAV export remain desktop features.

An additional Linux check runs the ARM64 binary from your locally built APK under Unicorn, then compares its chorale and fugue with the desktop worker. It requires `readelf`. Nested emulation can take several minutes, so this test alone extends the wall-clock allowance fivefold. Use `.venv/bin/python android/verify_arm64.py /path/to/Partita.apk`.
