# C.P.U. Bach research and Partita

This project investigates how the 1994 C.P.U. Bach for the 3DO composes music. It also includes **Partita**, an offline generative music studio for KDE/Linux and Android. Partita offers independently written arrangements, historical musical games and the C.P.U. Bach composer. Private Classic builds use the standalone C reconstruction. Other builds can run the original routines from a user-supplied disc.

## [Reverse-engineering report — How C.P.U. Bach composes](https://long-programming.github.io/cpu-bach/)

For seed 42, G–B–A–G [wins by three points](https://long-programming.github.io/cpu-bach/#opening). Then the composer throws it away. [Hear the rejected opening beside the one that survived](https://long-programming.github.io/cpu-bach/#review) and see why it took ten attempts.

[**How we recovered a working C music generator →**](https://long-programming.github.io/cpu-bach/#native) The native build matched the reference score digest across 2,176 movements. An independent Python model also matched the first fugue phrase attempt for [all 65,536 seeds](research/subject-validation.json).

**[How the new Python controller directs a complete fugue](https://long-programming.github.io/cpu-bach/#who-directs-the-searches)** · All 1,078 attacks in seed 42 match with the original director bypassed. Some passage routines still run from the disc in this test.

[Markdown edition](research/algorithm.md) · [Sources and historical editions](research/sources.md)

**[Download Partita for Android 0.4.1](https://github.com/long-programming/cpu-bach/releases/download/android-v0.4.1/Partita-Android.apk)** · Android 8.0+ (64-bit) · [SHA-256](https://github.com/long-programming/cpu-bach/releases/download/android-v0.4.1/Partita-Android.apk.sha256) · [Setup guide](android/README.md)

**New in 0.4.1** · Choose **Counterpoint → Mathematical counterpoint** for a four-part invention. Open **Sound → Instrument bank** to try Partita Chamber. Import your own US disc to add the original C.P.U. Bach instruments. If you already imported it in 0.4.0, choose **⋮ → Imported 3DO data → Import again** once.

One APK includes offline playback and Google Cast. Install over 0.4.0 or either 0.3.0 edition to keep your saved pieces. Tap the Cast icon beside **⋮** to choose a receiver. [What's new in 0.4.1](https://github.com/long-programming/cpu-bach/releases/tag/android-v0.4.1)

The public APK starts in Studio on a fresh installation. To enable **C.P.U. Bach · Classic (3DO)**, import your own supported US disc. [Local standalone builds](#standalone-classic-edition) start in Classic without a disc. The generated C composer and standalone binaries stay private.

## The 167-function offline engine

The [C11 reconstruction](research/clean.md) covers all 167 functions, including the 128 rewrites that replaced register operations and jumps. The [standalone edition](research/standalone.md) builds its initial tables in C and runs without the disc. The [earlier reconstruction](research/reconstruction.md) documents the original calling convention and the first-movement boundary.

[Verification results](android/classic-validation.json) cover 408 movements across 24 seeds and all 16 form choices. Both Android libraries matched the Linux workspace and the archived ARM digest. At seed 42 the Android emulator and KDE produced identical MIDI for all 16 choices. These checks cover composition and MIDI encoding. Playback sound depends on the synthesizer.

## Fugue in G major · Seed 42

[Listen in your browser](https://long-programming.github.io/cpu-bach/#listen) · [Download the MIDI score](https://long-programming.github.io/cpu-bach/examples/Fugue-42.mid)

The original 3DO routines generated 1,078 note attacks. Partita rendered the score at 100 bpm with the TimGM6mb harpsichord. The MP3 has 14 dB of added gain for listening. To reproduce the score, choose **C.P.U. Bach · Classic** (or **3DO** on the disc build), select **Fugue** explicitly and set the seed to **42**.

![Partita on KDE playing the four voices of the seed-42 fugue, with Cast beside Export](examples/Partita.png)

## Android

[Partita for Android](android/README.md) includes Studio variations, four historical games, eleven additional composers, and a C.P.U. Bach option. The private Classic edition composes offline without a disc. Listen with the screen off, save a favorite to Classics or export MIDI, WAV, FLAC or MP3. **Battery saver** prepares scores while charging and reuses them on battery.

<p align="center">
  <a href="examples/Partita-Android.png">
    <img src="examples/Partita-Android.png" width="310" alt="Android 0.4.0 playing the mathematical fugue at seed 42 with Cast in the top bar">
  </a>
  <a href="examples/Partita-Sound.png">
    <img src="examples/Partita-Sound.png" width="310" alt="Android sound settings including SoundFont, acoustics, tuning, speed and voice mixer">
  </a>
</p>

## First listen on KDE/Linux

Partita lets you compare historical games that assemble prepared measures, modern arrangements built with the [recovered key planner](partita/planner.py), and the original 3DO program searching for notes. The [harmony models](research/harmony.py) show how the program evaluates individual pitches and melodic patterns.

Run `./run` or select **Partita** in KDE after installing the desktop entry. The standalone edition opens in **C.P.U. Bach · Classic** with Fugue, harpsichord and a fresh random seed. Set the seed to 42 to reproduce the example. Builds without Classic start in Studio variations. Press **Space**. Click the score to jump to a passage. The readout under the score identifies each bar's key, decision or fragment number.

* Select **C.P.U. Bach · Classic** in the standalone edition. It uses the same C engine and score decoder as Android.
* In builds without Classic, select **C.P.U. Bach · Classic (3DO)** to run the local executable's composition routines. The first run takes several seconds. Changing composer cancels a pending job.
* Choose **Studio variations** for fast, disc-independent music. The key planner and weighted selection have been independently matched against the original. The subjects, accompaniments, patterns and arrangements here are new.
* Try **C. P. E. Bach**, **Kirnberger Minuet**, **Kirnberger Trio** and the **dice waltz attributed to Mozart**. See [the selection rules and editions](research/sources.md). Each is playable without the 3DO disc.

**New piece** changes the seed. Choose a concert to switch the form and instrument to weighted selection. Choose either explicitly to override that lottery. **Edit weights** sets the form distribution on the left and the instruments for the selected form on the right. Changes persist. **Restore preset** reloads factory weights when imported, otherwise Partita's independent defaults. The same seed with explicit choices is easiest to compare. Weighted mode also uses concert position and, on advancing, the previous form.

Use **Save to Classics** to keep the resolved selection. **Classics** loads, removes or plays saved pieces in order. Changing the generated piece cancels a saved queue. **Continuous play** generates new selections. **Export** saves format 0 MIDI or stereo WAV, FLAC or MP3. Shortcuts are Space for play/pause, Ctrl+N for a new piece and Ctrl+S for Classics.

## Sound and tempo in 0.4

Use **Sound and tempo** on KDE or **Sound** on Android. **Restore C.P.U. Bach Classic** returns to the Concert preset, Fugue, harpsichord, the original opening pulse and the built-in bank at 100% speed. It keeps the seed, saved pieces and any concert weight edits. The **Classics** list holds favorites from every composer.

**Instrument bank** remembers your choice across launches. Switching banks leaves the notes and exported MIDI unchanged.

* **Partita · built-in** is the default. Its instruments are synthesized locally.
* **[Partita Chamber](partita/fonts/README.md)** includes 151 CC0 samples from VSCO 2 Community Edition. Try Strings or Organ with Cathedral acoustics and 55% reverb.
* **C.P.U. Bach · Original** uses recordings from your own supported US disc. On KDE choose **Sound and tempo → Import 3DO disc**. On Android choose **⋮ → Import 3DO disc**. If you imported a disc in an older build, import it once more to extract the instruments. Then select the bank under **Instrument bank**. Importing leaves the current sound selected. The bank works with every composer. The modern synthesizer and mixer can sound different from the console.
* **Open SF2** on KDE and **Import SF2** on Android let you add a custom bank. The last custom choice remains available alongside the named banks. Keep the file in place on KDE. Android stores a private copy up to 128 MiB. The built-in instruments cover missing General MIDI programs.

* Choose Dry, Chamber, Concert hall or Cathedral. Adjust the level and stereo position of the four parts. Channels five through eight share those four mixer strips in order.
* Choose equal temperament, Werckmeister III or quarter-comma meantone and set concert A from 380 to 480 Hz. Meantone favors pure major thirds near C. The wide closing fifth lies between G♯ and E♭.
* For Classic, the US playback routine at `0x40658` converts the opening pulse to a timer period. With the [nominal 240 Hz clock](https://3dodev.com/documentation/development/opera/pf25/ppgfldr/mgsfldr/mprfldr/getaudiotime), the player rounds 14,400 divided by the period and the number of subdivisions per beat. The tempo stays constant through the selection, including both sections of Prelude & fugue. Run `.venv/bin/python -m research.verify_tempo` with the verified US disc and Classic library to compare 64 opening timers. This checks integer timing up to playback entry and the period conversion. Console timing and tempo changes during a performance remain unverified.
* For a slower interpretation, try 85% playback speed. The range is 50–125%. Choose **Partita form defaults** for the earlier fixed tempo per form. MIDI stores the score tempo and instruments. WAV, FLAC and MP3 capture the performance with speed, tuning, mixing and acoustics applied.

## Export a score video

In a build from this source, choose **Export → MP4 video** on Android or **Export → MP4** on KDE. Choose a destination and keep the app open until the export finishes. Rendering runs locally. This feature requires a new Android build and is unavailable in the linked 0.4.1 APK.

Every composer uses the selected performance, including its instrument, speed, tuning, mixer and acoustics. Video export applies up to 14 dB of gain while keeping sample peaks below −2 dBFS. The square 1080 × 1080 movie runs at 30 fps with H.264 video, stereo AAC and a one-second reverb tail.

* For the original example, choose **Cellular automata**, seed **51949**, harpsichord and 90 BPM. Each row shows one generation of 16 cells. Gold marks the current generation. The last bar plays a closing chord.
* In other modes, each row shows one bar. A lit cell indicates one or more note onsets in that sixteenth of the bar. The lower piano roll shows four bars with exact score timing. Sustained notes continue across page boundaries.
* KDE needs FFmpeg with the libx264 and AAC encoders on PATH. Android uses the device's AVC surface encoder and AAC codec. Allow space for a temporary uncompressed WAV and MP4. On Android, rotating the screen may cancel the export and the document picker can leave an empty file after cancellation.

Run `python3 -m unittest tests.test_video` for shared timeline checks. With PyQt6, FluidSynth and FFmpeg installed, run `QT_QPA_PLATFORM=offscreen python3 -m tests.video_export` for a local encoding check. With both debug APKs installed, run the device check with
`adb shell am instrument -w -e movie true org.longprogramming.partita.debug.test/org.longprogramming.partita.ListeningCheck`.
It renders seed 51949 in the app cache and checks the MP4 tracks, dimensions and durations.

## Choosing a composer

Both apps show one group at a time. Choose a group in the KDE sidebar or tap the gold composer name on Android. **Bach and Studio** contains C.P.U. Bach and Studio variations. **Historical** contains Einfall, Minuet, Trio and the dice waltz. The following original systems work offline without a disc.

| Group | Composer | Listen for |
|---|---|---|
| Mathematical | Markov chains | Weighted changes of harmony and melodic direction, with a cadence every eight bars |
| Mathematical | Cellular automata | A ring of 16 cells evolves by a binary rule. Live cells trigger notes and their neighbors choose the pitch |
| Mathematical | Euclidean rhythms | Four evenly spaced pulse patterns rotate against each other |
| Mathematical | Fractal variations | Recursive subdivision produces a line at three time scales, with inversion and reversal |
| Counterpoint | Canon at the octave | A second voice echoes the leader one bar later and an octave lower |
| Counterpoint | Four-part counterpoint | An optimized harmonization of a fixed upper melody |
| Counterpoint | Mathematical fugue | Four staggered entries, diatonic answers, inversion, return and a closing cadence |
| Counterpoint | Mathematical counterpoint | A four-part invention with a shared turn, inversion, passing notes and prepared suspensions |
| Experimental | Stochastic clouds | Xenakis-inspired bands of pitches gather and disperse as attack density changes |
| Experimental | Tintinnabuli | A bell voice follows a scale melody on the first or second triad note above or below it |
| Experimental | Twelve-tone serialism | Three voices exchange a row, its inversion and the two reversed forms |

Four-part counterpoint and Mathematical fugue use [dynamic programming](partita/counterpoint.py) to minimize a voice-leading cost over a finite set of major-key triads. Each step excludes crossings and parallel perfect fifths and octaves. Costs favor stepwise motion and discourage outer voices moving in the same direction. The comparison in the readout uses the same initial voicing and chooses the cheapest legal continuation at each beat that can still reach the cadence. The optimum applies to this particular melody, search space and cost function. The fugue is a compact first-species study.

**Mathematical counterpoint** creates a 32-bar **Four-part invention**. Try seed **42** with Strings at 80 bpm. The soprano introduces a five-note turn. Each voice takes it once per section. Listen for the inverted turn in bar 9, the shorter notes in bar 17 and the return in bar 25. On a suspension one voice holds a note while the harmony changes, then resolves down a step.

The [invention engine](partita/invention.py) chooses all four lines together. It searches over complete major-key triads in root position or first inversion. Each edge includes the intervening notes. The search rejects crossings and parallel fifths or octaves, requires the subject in its assigned part, and minimizes an integer cost for movement and deviations from the seed's preferred harmony and voice. The final readout gives the minimum for this particular set of choices. The composer needs no disc, solver package or network service.

The bar readout describes the current process. Match the system, seed, instrument and tempo to reproduce a piece on another device. Run `python3 -m unittest tests.test_systems tests.test_voice_leading tests.test_invention tests.test_sound` for musical invariants and `/usr/bin/python3 -m tests.systems_parity` for 1,408 comparisons between KDE and the Android bridge. For comparisons with the [installed Android app](android/README.md#composer-parity), capture the same cases on a test device. The comparison covers the score and MIDI. Different synthesizer builds can produce different audio samples.

## Listening and playback

On KDE open **Listening settings** in the sidebar. On Android open **⋮**. Both players start with **System default** and follow changes between light and dark. Select **Light**, **Dark** or **OLED black** to keep one appearance.

* **Listening history** keeps up to 100 recently played scores locally. Open one to hear those notes again, even after changing the concert weights. Clearing history leaves Classics intact.
* **Resume** restores the last piece and position without starting playback on launch. Both players save when pausing and periodically during playback. An abrupt shutdown can lose the last few seconds.
* **Sleep timer** pauses playback after 15, 30, 60 or 90 minutes. Choose **Off** to cancel it.
* **Continuous play** prepares a score ahead. KDE queues the audio on the same device. Android prepares a second player with the next rendered performance. Some devices need a manual handoff between the players, so small gaps are possible.
* **Battery saver** prepares 2, 4, 8 or 12 hours of scores on external power, up to 120 pieces per selected hour. On battery the player cycles through saved music, repeating the current piece if the queue is empty. KDE prepares music while Partita is open or in the tray. Choose **Replace the current queue** for a fresh set.

Check the Linux player in isolation with `/usr/bin/python3 -m tests.listening` and `/usr/bin/python3 -m tests.tray`. See the [Android guide](android/README.md) for background behavior and Cast controls.

### Google Cast on KDE

The desktop player supports optional [PyChromecast](https://github.com/home-assistant-libs/pychromecast) output. From the checkout run `./install-cast` once, using uv or Python 3.11+ with venv and pip. The installer uses a dedicated local environment with access to the system PyQt6 installation. Quit Partita from the tray and reopen it with the launcher or `./run`. Local playback still works without this dependency.

Choose **Cast** beside **Export**, select a device, then press **Cast**. The speaker starts at the current position with the same stereo mix, instruments, tuning and room effects. Pause, resume, seek and change pieces from Partita. **Stop casting** returns to the computer paused. Press Play to continue locally.

Discovery runs only when requested. Keep both devices on the same trusted IPv4 network. Partita serves one in-memory WAV through a temporary HTTP URL restricted to the chosen receiver address. Audio travels unencrypted on the LAN. Firewalls, network isolation and speaker groups can prevent playback. Starting or changing pieces can introduce a short gap.

### KDE system tray

Closing the window hides Partita in the system tray. Music, continuous play and composition keep running. Click the tray icon or launch Partita again to return to the same piece. To stop playback and exit, right-click the icon and select **Quit**. If Plasma groups the icon under hidden items, expand the tray to find it.

On desktops without a system tray, closing the window exits normally. Reopening the existing window from the launcher uses Qt D-Bus on the desktop session.

## KDE/Linux installation

The app uses the system `/usr/bin/python3` with PyQt6 and Qt SVG support on little-endian Linux. Playback needs `libfluidsynth.so.3`, `libSDL2-2.0.so.0` and the built-in bank. FLAC and MP3 export use `libsndfile.so.1` and `libmp3lame.so.0`. You can set `PARTITA_SF2` to a custom SF2 before configuring sound in the app. Local playback needs no network service.

```sh
./run
# Optional per-user KDE launcher pointing to this checkout
./install-desktop
```

Rerun the launcher installer if the checkout moves. It writes `org.longprogramming.Partita.desktop` in the user's XDG applications folder. Qt stores the saved pieces and edited weights in the user's settings for `long-programming/Partita`.

### Standalone Classic edition

To generate the [single-file composer](research/standalone.md) locally, first [configure your US disc](#enable-the-original-3do-composer). From the repository root, run the following commands with Python 3.11 or later and Clang installed.

```sh
python3 -m research.decompile
python3 -m research.clean_c
python3 -m research.standalone
./run
```

These steps create `local/standalone/composer.c` and intermediate files under the ignored `local/` directory. The launcher builds `libclassic.so` with Clang on first use or when the source changes. The C library has an independent workspace per movement. KDE runs it in a cancellable background process. Once built, Classic runs without the disc, original executable, external table file, emulator or Python virtual environment.

The previous 3DO option and Classic share a saved composer ID. Existing imported weights and KDE weight edits still apply. For weighted comparisons across devices, match the concert by name, weights, seed, position and previous form. Explicit form and instrument choices avoid the weight settings. The two platforms share the MIDI encoder. Both use the same FluidSynth rendering code. Library versions and hardware can change PCM samples.

Run `/usr/bin/python3 -m tests.banks` to exercise bank selection and persistence in a temporary profile. Run `/usr/bin/python3 -m tests.desktop --classic` after the first build to exercise playback and cancellation. See [Android checks](android/README.md#classic-verification) for cross-platform tests. Keep the private source and binaries local.

### Enable the original 3DO composer

Supply your own recognized US pressing as a single BIN in MODE1/2352 format, or a ZIP containing one such BIN. The hashes and layout are in the [disc identification section](https://long-programming.github.io/cpu-bach/#s2). In the project directory, set `DISC` to the actual file path.

```sh
DISC="/path/to/your/3DO-disc.zip"
uv venv .venv --python 3.13
uv pip install --python .venv/bin/python -r research/requirements.txt
.venv/bin/python -m research.import_presets "$DISC"
./run
```

The import writes a local path, seven concert banks and `instruments/Partita.sf2` under ignored `local/`. It verifies the executable, presets and 17 instrument packs before converting the 113 AIFF entries. The resulting SoundFont contains 104 distinct recordings. The standalone composer and the instrument bank work offline without the disc. For the legacy 3DO mode, keep the disc available. Its separate worker reads it on demand, verifies the executable's SHA-256 and runs only the composition path in an emulated ARM environment. It times out after 25 seconds per movement and reports failures in the GUI. No console BIOS is needed. The project excludes the original program, settings, images and samples. A clean checkout starts in Studio. The original disc composer needs the worker environment above.

## Coverage of the original menus

| Original controls | Partita |
|---|---|
| Concert, Sunrise, Sandman, Party, Soirée, Literary, Reverie | Seven editable weighted programs. Individual weights range from 0 to 8. |
| Classics | Saved selections, load, play all, remove and clear. No fifteen-slot limit. |
| 16 musical forms | Prelude & fugue, Prelude, Fugue, Fantasia, Dance suite, Allemande, Gigue, Chaconne, Sonata, Sonatina, Chorale, Chorale prelude, Concerto, Allegro, Adagio and Vivace. |
| 12 instrumental choices | Piano, Harpsichord, Organ, Synthesizer, Oboe, Flute, Recorder, Violin, Strings, Woodwinds, Chorus and Trumpet. Modern GM patches or ensembles. |
| Musical analysis | Seekable piano roll, voice colors and bar-by-bar annotations. |
| In concert | Keyboard and active note names. |
| Musical kaleidoscope | Geometric display driven by active pitches. |
| Picture gallery | Installed KDE wallpapers. Geometric fallback if no suitable files are found. |
| Optical medley | Cycles through views every three bars. |

These are modern interpretations of the controls. The 3DO mode executes original note generation with a supplied seed and playback disabled. It captures one generation per form, with two for Prelude & fugue. A full live console concert may carry additional state between movements. Instrument rendering, dynamics, timing beyond the opening pulse, bar grouping and visual presentation are Partita's. The original analysis narration and artwork are outside this implementation. [The report](https://long-programming.github.io/cpu-bach/#s9) identifies the remaining gaps in the independent reconstruction.

## Performance and tests

The UI sleeps between events when stopped. It caches the score image, refreshes at 10 Hz while playing and keeps up to twelve 3DO scores in memory. FluidSynth renders a complete buffer on first play. SDL queues that buffer without a Python audio callback. This trades initial rendering latency and about 10.6 MB per minute per PCM copy for low steady CPU use. The worker can briefly occupy a core during generation. Changing tempo invalidates the audio buffer.

```sh
/usr/bin/python3 -m unittest -v
/usr/bin/python3 -m tests.desktop
/usr/bin/python3 -m tests.tray
# With the local worker configured
/usr/bin/python3 -m tests.desktop --disc
.venv/bin/python -m research.verify_forms
```

The desktop test uses temporary Qt settings, offscreen Qt and SDL dummy output. It exercises play, pause, seeking, five views, mixer reset and saved queue transitions. The optional disc test also checks cancellation, the known fugue and weighted selection. One five-second sample on the development workstation measured 0.002% of one core idle, 0.814% playing Studio and 0.828% playing the 3DO fugue. Measurements exclude initial synthesis, emulation, the desktop compositor and a physical audio device. On this installation the system audio libraries log SDL3 and GLib/libinstpatch initialization warnings. SDL2 queued playback and WAV rendering passed the tests.

### Generating music from the research code

The [independent fugue model](research/short_subject.py) generates the opening subject from a seed using standard Python. It handles all three subject lengths, including [eight-unit variations](research/patterned.py). Hear how seed 42 changes between its first phrase and the tenth proposal that passes review.

```sh
python3 -m research.opening 42 --midi first-phrase.mid
python3 -m research.opening 42 --accepted --midi subject.mid
python3 -m research.opening 42 --answer --midi duet.mid
python3 -S -m research.opening 42 --episode --midi episode.mid
python3 -S -m research.opening 42 --bass --midi trio.mid
python3 -S -m research.opening 42 --sequence --midi sequence.mid
python3 -S -m research.opening 42 --restatement --midi return.mid
python3 -S -m research.opening 42 --development --midi development.mid
python3 -S -m research.opening 42 --connection --midi connection.mid
python3 -S -m research.opening 42 --middle --midi middle.mid
python3 -S -m research.opening 42 --continuation --midi continuation.mid
python3 -S -m research.opening 42 --cadence --midi cadence.mid
python3 -S -m research.opening 2 --reprise --midi inversion.mid
python3 -S -m research.opening 42 --response --midi response.mid
python3 -S -m research.opening 42 --resolution --midi resolution.mid
python3 -S -m research.opening 2 --bass-return --midi bass.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --modulation --midi exchange.mid
python3 -S -m research.opening 1 --arrival --midi arrival.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --stretto --midi stretto.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --closing-exchange --midi cadence.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --third-exposition --midi third.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --third-episode --midi episode.mid
```

The model matched the accepted subjects for [4,096 seeds](research/review-validation.json). The [two-voice model](research/fugue.py) now continues through the first answer for all three subject lengths. Both voices and the random state matched the [same 4,096 cases](research/entry-validation.json), including 61 interrupted fills. Try `--answer` with seed **1** to hear a short imitation, **30** to hear the result of a rejected imitation or **42** for a direct transposition.

With `--episode` you can hear the return to the home key before the bass enters. Try seed **42** for a fragment traded between two voices, **1** for paired variations and **0** for a short link. [All three routes](research/transition.py) matched the [4,096-seed comparison](research/transition-validation.json).

With `--bass`, listen for the subject returning an octave lower in seed **42**. The [third entry](research/bass.py) extends the preview to 30 units for this seed. The [comparison](research/bass-validation.json) checks the earlier notes again because the composer can change them as it writes a new part.

With `--sequence`, follow the three parts into the first new key in the plan. Seed **42** reaches B minor at unit 44. Seed **1** abandons its first plan and takes a six-unit detour into A minor. The [modulation](research/sequence.py) and [fallback](research/relay.py) matched [4,096 seeds](research/sequence-validation.json).

With `--restatement`, listen around **29 seconds** for the subject returning in B minor above a new bass line. The [three-part return](research/restatement.py) matched [4,096 seeds](research/restatement-validation.json). These previews need only standard Python and cover the opening of the fugue.

With `--development`, listen around **35 seconds** in seed **42** for the upper voice to start a descending sequence on B, A and G. The [next episode](research/development.py) takes six different routes across the [4,096 offline openings](research/development-validation.json). The [same test with player startup](research/development-playback-validation.json) checks the effect of the startup draws.

With `--connection`, listen at **42⅔ seconds** for two voices trading the same fragment of the subject. The [connection](research/connection.py) matched [4,096 seeds](research/connection-validation.json). The [report](research/algorithm.md#can-the-player-change-the-harmony) also shows how to hear two different harmonies for the same seed by changing when the player catches up.

With `--middle`, listen at **47 seconds** for the subject returning in the middle voice over a fresh bass. The [independent reconstruction](research/restatement.py) matched [4,096 seeds](research/middle-validation.json) through this entry.

With `--continuation`, listen at **52 seconds** for a pattern starting on B, then A, then G. The [report](research/algorithm.md#when-the-bass-changes-first) shows how the player can change this episode while the composer is still writing it.

With `--cadence`, listen at **56 seconds** for a quick close in B minor. C.P.U. Bach fits four units of music into two by keeping alternate ticks.

**Hear the subject turn upside down.** In seed **2**, a rising third becomes a falling third. [Listen to the 17-second comparison](https://long-programming.github.io/cpu-bach/#turning-the-subject-upside-down) with the original line, its inversion and the new bass. Both melodies were generated independently.

**When does the answer enter?** [Hear the two performances checked against Opera](https://long-programming.github.io/cpu-bach/#when-the-answer-has-to-wait). In the second excerpt, the composer abandons its first attempt and lets the upper voice and bass play two more beats before the middle voice joins them. Both excerpts use the independent Python composer and the same harpsichord. At [unit 70](https://long-programming.github.io/cpu-bach/#two-performances-meet-at-unit-70), each matches the running game in every pitch position and in the random state.

With `--bass-return`, hear the [inversion return in the bass](https://long-programming.github.io/cpu-bach/#when-the-bass-remembers-the-inversion) at unit 84 in seed **2**. The same section explains how a note in the next phrase helped synchronize the Strings performance in Opera.

With `--modulation`, [hear the two voices trade a figure on their way to C minor](https://long-programming.github.io/cpu-bach/#five-exchanges-on-the-way-to-c-minor). At **0:49** in seed **52127**, listen for the upper voice starting on C, then A♭, then F. The original running in Opera and the independent composer agree through unit 84.

With `--arrival`, [compare seeds 0 and 1](https://long-programming.github.io/cpu-bach/#does-the-music-need-a-bridge). Both reach C major at unit 110. Only the second needs a ten-unit bridge.

With `--stretto`, [follow three overlapping entrances](https://long-programming.github.io/cpu-bach/#three-entrances-in-six-units). In seed **52127** the middle voice starts at unit 84, the upper voice at 86 and the bass at 88. Use `--closing-exchange` to [continue through the cadence](https://long-programming.github.io/cpu-bach/#two-ways-to-close-the-exchange). With `--third-exposition`, [hear the inverted subject return](https://long-programming.github.io/cpu-bach/#when-the-short-subject-gets-another-turn). With [the following episode](https://long-programming.github.io/cpu-bach/#six-more-units-for-the-strings), all 1,444 pitch positions through unit 120 match the score captured in Opera.

**Does the instrument change the notes?** In seed **52127**, selecting Strings removes a line at the bass entry and changes the following phrases. Try the [listening comparison](research/algorithm.md#can-an-instrument-change-the-notes) at 9½ seconds. Both MIDI examples use harpsichord so you can hear the difference in the writing.

**Hear a concert opening.** Starting the player consumes 17 random choices that change the notes the composer writes next. The independent model matched [six fugue openings observed in Opera](research/opera-openings.json) through the middle entry. Five had a later frame that also matched through the next episode with the timing settings in the report. The [report](research/algorithm.md) explains one shared note already changed by the next phrase. To hear one in C major, run the first command below. The optional second command identifies the playing seed and key from your own US Opera save state, even when the composer is working on the next piece.

```sh
python3 -S -m research.opening 14351 --home 0 --development --playback --midi concert.mid
python3 -S -m research.now_playing path/to/game.state
```

For **complete scores in all 16 menu selections**, the [local decompiler](research/decompile.py) requires your recognized US disc configured as above, Python and Clang. Run from the repository root.

```sh
python3 -m research.decompile
(cd local/composition && clang -std=c11 -O2 composer.c -o compose)
python3 -m research.native 42 2 --midi fugue.mid
```

Open `local/composition/index.html` to browse the recovered C. The compiled worker reads `tables.dat` and runs without a disc or ARM emulator. Keep the generated files private. The Classic apps use the later standalone edition with reconstructed defaults.

For the differential checks, instrumented profiles and JSON trace command see [reproduction and limits](https://long-programming.github.io/cpu-bach/#s9).

## License

The original project code and documentation are available under the [MIT License](LICENSE). The [Partita Chamber samples](partita/fonts/README.md) use CC0. The historical musical-game transcriptions retain their separate [CC0 and MIT terms and attribution](research/sources.md). This project's license does not grant rights to the original C.P.U. Bach program, disc contents, third-party dependencies, or musical output generated by the original routines (including the example MIDI and recording). Those examples are provided for research and demonstration; no separate redistribution permission is asserted.
