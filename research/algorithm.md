# How C.P.U. Bach composes

**An executable study of the US 3DO release** · Partita · December 2026

C.P.U. Bach makes several different kinds of decision. A concert is a weighted lottery over forms and orchestration. A composition starts with a seed, rhythmic parameters, preferences and a home key. A form-specific routine plans departures from home, writes material into a common score and calls helpers that can try many alternative pitches. A separate player interprets the result. Some forms skip expensive searches entirely.

For a concrete example, select **C.P.U. Bach · 3DO → Fugue → seed 42** with an explicit form. The first large-scale plan is G major → B minor → D major → G major. The first eight harmonic units already contain G, C, D and D7. The first unit in D major arrives *before* the planned B minor region. The four-key plan is a set of destinations. The intervening music has its own local keys, chords and voice assignments. The finished score has **1,078 note attacks**. During composition the program entered one recursive voicing routine **236,964 times**. A seed-42 plain chorale uses that routine **zero times**.

## How to read the evidence

* **Measured** means that a run of the supplied executable produced the value inside the isolated ARM harness. A count at an instruction is a visit count, including recursion and abandoned candidates.
* **Translated** means the local decompiler followed the original control flow and expressed it in C. This preserves implementation choices, including some we cannot yet explain musically.
* **Reconstructed** means there is independent Python code expressing the arithmetic and a comparison against the ARM result. See [planner.py](../partita/planner.py), [concert.py](../partita/concert.py), [harmony.py](harmony.py) and the tests below.
* **Interpreted** describes the musical function inferred from reads, writes and callers. Names like “unit”, “register target” and “phase” are ours. A word's musical meaning can depend on the caller.
* **Design context** comes from [Meier and Briggs, US5496962A](https://patents.google.com/patent/US5496962A/en). Their distinction between constraints and graded musical preferences helps explain why the binary has both membership tests and additive scores. We use the binary for all exact constants and experiments. See [historical sources and related work](sources.md).

The [three recursive searches](#6-three-recursive-searches) now run independently in Python. With those three searches replaced inside the original controller, **2,048 of 2,048 comparisons matched** across all 16 selections. See the [verification results](validation.json). The [opening model](subject.py) takes just a seed. It matched the first fugue phrase attempt for **all 65,536 seeds**. For **all three lengths**, the [independent subject generator](short_subject.py) also reproduced the accepted line and the number of attempts for [4,096 seeds](review-validation.json). The independent reconstruction continues through the [first modulation](sequence.py), the [return of the subject in the new key](restatement.py), the [following episode](development.py), the [connection](connection.py), the [middle-voice entry](restatement.py), the [next episode](#when-the-bass-changes-first), its [cadence](cadence.py), the [next statement of the subject](#turning-the-subject-upside-down), [its answer](#when-the-answer-has-to-wait), [the return to the local tonic](#two-performances-meet-at-unit-70), [the bass entry](#when-the-bass-remembers-the-inversion) and [the next change of key](#five-exchanges-on-the-way-to-c-minor), including [the approach to the tonic](#does-the-music-need-a-bridge), [the overlapping entries](#three-entrances-in-six-units), [the next cadence](#two-ways-to-close-the-exchange) and [the optional third exposition](#when-the-short-subject-gets-another-turn) with [its episode](#six-more-units-for-the-strings). The [offline run](third-episode-validation.json) and [player startup run](third-episode-playback-validation.json) each cover 4,096 seeds. Comparing the running game in Opera with both workers revealed how [the concert instrument](#can-an-instrument-change-the-notes) and playback itself can change the notes. A full performance still involves form-specific construction, controller state and scheduling. Partita’s 3DO mode uses the original composition routines. **Studio variations** uses the reconstructed planner and new arrangements.

## 1. Locating the program

Offsets are hexadecimal, relative to the start of `launchme` mapped at zero. Words are big-endian. The tested single-track MODE1/2352 image has 2,048 payload bytes beginning 16 bytes into each sector. The first copy of the root directory starts at logical block `0x12bfb`. [check.py](check.py) reads its block number at label byte 100. A directory record has byte length of file at +16, name at +32, last copy index at +64 and first block at +68. Advance by `72 + 4 × last_copy_index`. [3dt filesystem notes](https://github.com/trapexit/3dt/blob/master/docs/filesystem.md) describe the wider format.

| Object | Location | SHA-256 |
|---|---|---|
| Raw BIN, uncompressed | Whole track | `3595dfbe3dcfc5da2be0e36e5090b547612e17b91bb8fabde871d8f73e99bf16` |
| `launchme` | Block `0x1973d`, `0x6645c` bytes | `58234ff010c7793e93e09d7fde90ea1e2e19a97e1972f40c54f4cc1ecb621b6b` |
| `cpubach.dta` | Block `0x12bfa`, 1,517 bytes | `b8a71422a689897ddf04226033d98ad360efd1e250fcfc73a584fcba1527c895` |

The ARM image has `0x522f8` read-only bytes and `0x9ec4` initialized writable bytes. Copy their sum, `0x5c1bc`, into zero-initialized memory. Treating the remainder of the file as initial variables would corrupt the workspace. [original.py](original.py) checks the executable hash, maps 1 MiB, sets a private stack, initializes music at `0x26a54`, clears the workspace via `0x26aa8` and enters the visible form switch at `0x31828`. It stops at the composition entry `0xf54c`, supplies the chosen piece seed and optional home key, and runs through finalization to `0xfc14`. A timeout, unexpected stop, abort flag or invalid dimensions fails the probe.

The harness keeps playback idle and returns immediately from preferences `0x31c4c`, diagnostics `0x51738`, player start `0x40470`, instrument setup `0x32238`, audio services `0x3529c` and a dance title string operation `0x51d78`. All such changes occur in temporary memory. No OS calls or device interfaces are provided to the guest. This removes the live player's timing feedback, an important qualification for every measurement.

### From the disc to working C

Can the music generator run as a native Linux program? **Yes.** We traced the standalone composition path, translated it to C and compiled it. The resulting program generated all 16 menu selections. It needs a small file of initialized data extracted during setup. It runs without reading the disc or executing ARM instructions.

There are two ways to study the result. For the exact order of decisions, follow the [local translation tool](decompile.py) and its generated source reader. For the meaning of the decisions, start with [the subject generator](short_subject.py), [the three searches](#6-three-recursive-searches) and [the review rules](review.py). The translation retains register names, explicit memory addresses, jumps and temporary storage. We supplied the descriptive routine names. We have no original source comments or author-assigned variable names.

| Check | What we learned |
|---|---|
| [Reference corpus](native-validation.json) | The SHA-256 digest of the ordered grids matched the earlier ARM comparisons for 128 seeds × 16 choices. This covers 2,176 movements and 1,764,006 attacks. The paired selection contributes a second movement. |
| [Fresh comparisons](native-holdout.json) | All 80 choices at seeds 128, 1090, 2026, 32768 and 65534 matched the ARM worker directly, including 85 movements, 70,244 attacks, final grids, key and chord sequences, section records and draw counts. Both sides use the same score decoder. |
| [Function coverage](native-coverage.json) | The reference corpus entered 155 of the 167 translated functions. The instrumented build produced the same ordered digest. This counts entry into a function, without implying coverage of every branch. |

#### What about the other twelve functions?

The [helper experiment](verify_helpers.py) starts with initialized musical state and calls selected routines on both sides. For each of 48 synthetic cases we compared the set of helper entries reached, the return register and every byte from `0x522f8` through `0x72fff`. [All twelve functions](native-helpers.json) were reached and the comparisons matched. This establishes behavior under the supplied inputs. It leaves open when the original interface would invoke these paths.

| Entry addresses | Controlled test |
|---|---|
| `18f28` | Start the upper voice on C, E or G over C major. The fifth triggers two descending scale steps. |
| `1addc`, `42a90`, `4c9b8` | Set the playback position to idle with a pending flag. Check the clearing path and the separate zero-return helper. |
| `270b4` | Supply preference values 0 through 31. Leave zero unchanged and replace each positive value *x* with the integer quotient of 64 divided by *x*. |
| `32e84`, `494dc`, `4add8` | Start from seeds 0, 42 and 65535. Draw with bound 65535, record the selection and dance setting, and use the result as the new seed. |
| `2c440`, `2c4a4`, `2c5bc`, `2c628` | At widths 3, 4 and 6, offer eleven continuations to eight slots. Include ties and a late winner. Verify the ordering, retained pitches and display copy. |

#### How the translation works

1. **Identify the program.** Check the executable digest above. Begin at initialization, reset, menu dispatch, composition and the known voicing callback. These entry points lead to 38,298 distinct locations in the translation, including the stop boundaries. Keep the 1,029 directly referenced literal words separate from the instruction walk.
2. **Recover the control flow.** Follow both sides of each conditional branch. Use the bounds checks before jump tables to reconstruct C switches. Convert direct calls into named functions. The indirect harmony callback at `0x21eb0` must point to `0x233e4`. The worker stops on other targets. There is no loop fetching and decoding instructions at run time.
3. **Preserve the musical state.** Resolve PC-relative constants during translation. Keep the eight score lanes, temporary grids and two random streams in a checked big-endian workspace. Initialize it from 40,644 bytes of writable data. The [runtime](worker.h) supplies arithmetic and memory operations. The [driver](worker_main.h) reproduces the same offline conditions as the ARM measurements, including the six omitted services.
4. **Keep selection and composition separate.** We initially recorded the form number at the end. The note grids agreed, yet the very first fresh comparison reported type 9 for seed 128’s prelude. At dispatch it was type 6. Saving the selected type before composition fixes the discrepancy. The program can reuse that field while it works.

#### A worked reading of the recovered control flow

In the local reader, filter for `12d94` and follow the call to `subject_penalty_143d0`. After the call, the section builder increments a counter, multiplies it by the planned length, chooses a divisor from the section start and branches back on a strict greater-than comparison. Here is that part expressed with descriptive names. The counter starts at one.

```c
penalty = review_subject(proposal);
++counter;
allowance = counter * length / (start == 0 ? 64 : 16);
if (penalty > allowance)
    goto try_again;
```

The strict comparison matters. Seed 42's tenth draft survives on equality. The [independent review model](review.py) reproduces the calculation and the later listening example compares two of those drafts.

#### Reproduce the native result

After configuring the recognized disc in the [project setup](../README.md), use Python 3 and a C11 compiler from the repository root. We tested Clang 21 on x86-64 Linux. The last two commands need the pinned emulator environment.

```sh
python3 -m research.decompile
(cd local/composition && clang -std=c11 -O2 composer.c -o compose)
python3 -m research.native 42 2 --midi fugue.mid
python3 -m research.verify_native --jobs 4
python3 -m research.verify_coverage --jobs 4
.venv/bin/python -m research.verify_holdout --jobs 4
.venv/bin/python -m research.verify_helpers
```

Open `local/composition/index.html` offline. The [reader](source_reader.py) links each function to its callers, callees and branch destinations. Follow `compose_0f54c` to `fugue_0fc74`, then `fugue_material_11044`. The generated C, binary, browser copy and data stay in the ignored local directory. Keep those files private. The published repository contains the translation tools, independent models and aggregate checks.

## 2. From listener choices to a piece

The local menu artwork (`CPUBachArt/menu2cels.pak`, records 0, 2, 23, 24 and 25 in CCB order) provided a second check on labels. The visible concert order maps to internal indices `7, 0, 1, 6, 4, 3, 2, 5` via `0x2f628`. Index 7 selects Classics. The others are Concert, Sunrise, Sandman, Party, Soirée, Literary and Reverie in that visible order.

The preferences loader at `0x31c60` places the concert bank at `0x69804`. Skip the two-byte prefix, then read eight 136-byte records. For each ordinary program read 16 form weights from eight bytes, even index in the low nibble. Each form then has eight bytes for its instrument row. Only the first twelve nibbles are choices. Editing a flute weight under Fugue should leave the flute weight under Chorale intact. The editor exposes values 0 through 8. [import_presets.py](import_presets.py) reads the seven ordinary programs locally.

### The concert loop

`0x31510` initializes the position and previous form. `0x31588–0x3177c` implements two cumulative lotteries. For weights `w` draw `u` in `[0,sum(w))`, then take the first index whose cumulative weight exceeds `u`. Zero weight excludes a choice. If the form total is at least 9, redraw a repeat of the previous form. Otherwise the routine discards the previous index. It then samples an instrument conditional on the chosen form. Partita bounds repeated retries at 256 and rejects an empty row in its editor.

`0x317a0–0x31824` chooses the concert tonic. Position starts at 0 and wraps at 48. With position bit 1 clear choose major, otherwise minor. For `r = draw(9) − 4` compute `(7r + 48) mod 12` in major or `(7r + 57) mod 12` in minor, then set bit 5 for minor. Thus the mode pattern is major, major, minor, minor. This is a distribution over signatures up to four steps from the center. The concert driver passes the result explicitly in register r0. Partita uses this rule in weighted 3DO mode. A fixed form uses the composer's own default-key draw, useful for controlled comparisons.

### Two levels of dispatch

The visible selection uses a switch at `0x31828`. Some choices also set the group at `0x524b0` or a display type at `0x5488c`. The composer uses `0x52474` for the actual generator. `0xfaa8` indexes its own branch table at `0xfac0` after subtraction of one. The type label table at `0x52518` helps separate labels from implementations.

| Menu index | Choice | Type and entry | Seed 42 attacks |
|---:|---|---|---:|
| 0 | Prelude & fugue | 6 then 7, retain home | 1,450 |
| 1 | Prelude | 6 · `0x1adf0` | 372 |
| 2 | Fugue | 7 · `0xfc74` | 1,078 |
| 3 | Fantasia | 15 · `0x18fe4` | 1,208 |
| 4 | Dance suite | 8 · `0x492ec` | 609 |
| 5 | Allemande | 11 · `0x494f8`, selector 2 | 592 |
| 6 | Gigue | 11 · `0x494f8`, selector 1 | 1,098 |
| 7 | Chaconne | 12 · `0x16e94` | 628 |
| 8 | Sonata | 18 · `0x45644` | 1,019 |
| 9 | Sonatina | 20 · `0x458dc` with 0 | 1,211 |
| 10 | Chorale | 4 · `0x11da4` with 0 | 182 |
| 11 | Chorale prelude | 23 · `0x11da4` with 1 | 660 |
| 12 | Concerto | 3 · `0x1bbc0` | 803 |
| 13 | Allegro | 5 · `0x1bd84` | 1,349 |
| 14 | Adagio | 13 · `0x17b54` on draw 0 of 3, else 14 · `0x1dfd8` | 932 |
| 15 | Vivace | Draw 0, 1 or 2 selects 7, 2 · `0x1cdcc` or 20 respectively | 1,364 |

The last two choices used types 14 and 2 in this run. For a dance `0x494c4` writes the selector at `0x57ad0`. The same type can sound different when the group differs. Entering type 11 directly without the original Gigue menu setup yielded just 458 attacks in an earlier probe. Running the real switch fixes that discrepancy.

Other internal paths include type 1 via `0x31490`, 9 via `0x15bf4`, 10 via `0xfc74`, 16 via `0x194c`, 17 via `0x11da4` with 1, 19 via `0xd04` with 1, 21 via `0x1a1a8`, 22 via `0x17b54`, and the final/default branch via `0x458dc` with 1. The menu and internal type numbers are different namespaces.

### Classics

The original stores compact generation parameters. Fifteen 28-byte records begin at `0x6a084` after the settings header and bank. Follow `0x32e84`, `0x32f20` and the restore path at `0x330c0`. Identified fields include seed +4, type +8, key byte +12, form byte +13, group +16, instrument +20 and dance +24. In a normal new-piece path `0xf54c` can request a new seed via a draw with bound 65,535 and reseed for the piece. Setting `0x52e38` selects the supplied-seed path. Partita saves the resolved form, instrument, seed, optional concert tonic, composer, tempo and preset. Its library can exceed fifteen items. It does not modify console saves.

## 3. How the seed becomes a musical plan

### Randomness is stateful and reproducible

There are two linear congruential streams with states at `0x57ae0` and `0x57ae4`. Their setters are `0x4add8` and `0x4ae38`, updates `0x4adf0` and `0x4ae50`, and bounded draws `0x4ad6c` and `0x4adac`. Startup paths at `0x4ad08` and `0x4ad3c` mask system-derived values to 15 bits. The secondary stream appears in performance paths including `0x40520` and `0x40d94`. Advancing it leaves the primary state intact.

```python
state = (0x015A4E35 * state + 1) & 0xffffffff
sample = (state >> 16) & 32767
result = (sample * bound) >> 15
```

This scales a 15-bit sample. A modulo operation would make different choices. `0x57adc` counts draws. `0x26c68` clears that count without rewinding the stream. Counts since reset and draws from the initial seed therefore differ. Even draws whose return values get overwritten must be preserved.

### What Lean proves about every draw

The original computer uses 32-bit words and signed right shifts. Python uses integers of arbitrary size. Could that change a musical decision? The [Lean proof](lean/Stream.lean) shows that the two arithmetic models give identical answers for **every starting word and every finite list of bounds from 1 to 65,535**. The final state agrees exactly and the counter agrees modulo 2³². The theorem covers an uninterrupted sequence of primary draws.

Two facts make this possible. The mask after the first shift throws away every sign bit introduced by that shift. The largest possible product, 32,767 × 65,535, is still smaller than 2³¹. The second signed shift therefore gives the same result as Python’s shift of a nonnegative integer.

The [replay script](verify_stream.py) reads the arithmetic expressions directly from [Stream.draw](../partita/planner.py) and asks Lean to check them against its model. From the repository root, with Elan on the path, run the first command to check the proof. The second also requires the owner’s US disc setup and the local C translation.

```sh
python3 -S -m research.verify_stream
.venv/bin/python -m research.verify_stream --references
```

**Where the proof ends.** The ARM model is a manual reading of the instructions. The [720 boundary cases](lean/README.md) check the original routine, compiled translation and Python implementation directly. They all agree. Equivalence of the entire composer would also require proving that both programs request the same draws and make the same musical choices between them.

### Type 7 setup, reconstructed

The following is the fixed-seed path tested with the initial globals. See [plan](../partita/planner.py) for the executable specification.

1. At `0xf5dc–0xf88c` consume bounds 10, 10, 10 and 4. A branch sets the same parameter on both sides. The next draw of 4 selects width 3 on zero, otherwise 4. Width is ticks per harmonic unit.
2. Start with length parameter 4, mask 255 and weights `[8, 4 if width == 3 else 2, 6, 4, 7, 3]`. Draw 16 and apply the table below. The length parameter is an input to construction. The finished piece has a separate length.
3. `0x26c7c` and `0x26cc8` fill 32 preference words at `0x54584` from the five values 4, 6, 8, 11, 16. Copy the initial set to `0x68bb0`. Several later routines modify the live preferences.
4. `0x26d6c` creates eight rows at `0x69018`, stride 40 bytes. The comparison covers nine meaningful words per row. The masks use the weights at `0x57760` and sampling logic around `0x43d3c`.
5. Around `0xf9b8` draw from `[0,41,7,5,34]`, or C major, A minor, G major, F major and D minor. An explicit home key replaces the result after the draw. Home is at `0x52e10` and the mutable local key is at `0x52470`.
6. The type 7 handler invokes `0x159dc` at `0xfce0` with four key slots. The result starts at `0x52f18`.

| Draw | Change from defaults |
|---|---|
| 0–2 | Length 6 |
| 3–5 | Length 8 for width 3, otherwise 6 |
| 6–8 | Length 8 |
| 9 | Width 6, second weight 2. Draw 2. On one use mask 25. On zero use mask 45 and set weights at indices 2 and 3 to 4 and 6. |
| 11 | Width 4, length 8, mask 5, second weight 2 |
| 10, 12–15 | Keep defaults |

**Rhythmic masks.** Start a trial with bit zero already set. Still draw for every position `i`, including zero. Set its bit if `draw(8) < weight[i] + offset`. Retry on 3 or, for width four, on 7 with a nonzero coin flip. Apply the mask after the rejection checks. For each row first sample with offset `draw(5) − 2`. Rows 4–7 replace that result with the corresponding first-half value. Let `F = (1 << width) − 1`. If the low four bits of the first pattern have at most `floor((width+1)/2)` ones, use `F` as fill, else `F & 85`. The nine words are first, fill, fill, sample(−3), sample(row offset), sample(2), F, F & 85, 1. Row offsets are `[−2,0,−1,1,−3,−1,−2,0]`.

### Modulation as a constrained walk

The pitch class is the low nibble of the key word. Bit `0x20` indicates minor. The signature table at `0x53074` is equivalent on valid keys to the following arithmetic. Convert a minor root to its relative major by adding 3 modulo 12. For the resulting root `r` use `(7r + 5) mod 12 − 5`. This gives an integer from −5 to +6. The routine compares these integers directly.

Given the current mode, choose a step from one of two five-entry tables at `0x53044` and `0x5305c`. Repeated entries make some proposals more likely.

| From | Five proposals, expressed as semitone displacement and destination mode |
|---|---|
| Major | +7 major, +5 major, +9 minor, +4 minor, +5 major |
| Minor | +5 minor, +3 major, +7 minor, +3 major, +10 major |

`0x36fd8` adds roots modulo 12 and retains flags from the first operand, here the step. The candidate is relative to the current key. Its cost is relative to home.

```text
repeat
    path = [home]
    for left from count - 1 down to 1
        try at most 99 proposals from the last accepted key
            d = abs(signature(home) - signature(candidate))
            cost = d + int(candidate.mode differs from home.mode)
            accept if left > cost and (d <= 1 or count > 6)
        append the accepted candidate or the last trial on exhaustion
until the last key equals home
```

In short plans the signature must normally stay within one step of home. With one slot left the strict inequality normally forces cost zero. The final equality check also protects against exhausted retries. The Python implementation bounds whole-plan restarts at 1,024 and mask retries at 2,048. The original can keep trying.

At seed 42 the planner consumes 283 primary draws to this checkpoint. Width is 4, length parameter 8, mask 255, first row `[13,5,5,1,5,13,15,5,1]`, keys `[7,43,2,7]`, final state 3,946,152,089. The B minor and D major destinations share a two-sharp signature. Going to B minor also incurs the mode-change cost.

## 4. The shared score and musical vocabulary

The form generators share a common representation of music. Think of it as a score with eight voice lanes: each lane records attacks, continuations and releases at successive ticks. Parallel structures record the local key, harmony and other information at the coarser harmonic-unit level. The distinction matters because a melody may change several times while its underlying chord stays the same. Section records and the construction cursor keep track of larger-scale work. The following table identifies the principal structures observed in the executable; some metadata fields remain only partly understood.

| Address | Role in the examined paths |
|---|---|
| `0x52478 / 0x5247c` | Local span and temporal subdivision |
| `0x52484` | Voice register targets, word per voice |
| `0x526b0` | Abort flag |
| `0x52e04 / 0x52e08` | Final length and construction cursor in harmonic units |
| `0x52e24 / 0x52e28` | Setup mask and length parameter |
| `0x52e3c / 0x66a30` | Section count and up to 64 records of 52 bytes |
| `0x5c2bc` | Eight signed-byte voice lanes, each 1,840 ticks |
| `0x5fea4` | Local key bytes |
| `0x6010c` | 460 harmony words, with −1 used for unresolved entries |
| `0x60aa0` | Workspace normally cleared as 460 rows of four words |
| `0x630f0 / 0x64418` | Additional per-position metadata, including theme or entry flags |

### Pitch, chord and scale arithmetic

To reuse the same musical material in different keys, the program needs to distinguish absolute pitch from a note's position within a chord. A chord can be represented by its root and a set of flags, while a pitch class is independent of octave. These representations support chord membership tests and transposition.

During initialization, `0x22360` builds a 128-entry pitch-class table at `0x6518c` and 256 harmony masks at `0x67f10`, classifying pitches 12 through 23 with `0x36e34`. Membership tests at `0x22408` use a mask. The root-subtraction helper at `0x36f94` complements the addition helper, allowing the form generators to express harmonic material relative to a key.

For a positive pitch take `d = (pitch − (chord & 15)) mod 12`. The following tests are ordered. Return the first applicable role. Nonpositive pitches and unmatched intervals have role 0.

| Test | Role |
|---|---|
| d = 0 | 1, root |
| d = 5 if bit 128 is set, otherwise 3 if bit 32 is set, otherwise 4 | 2, fourth or third |
| Bit 256 and d = 11 | 4, major seventh |
| Bit 16 | 3 at d = 6, or 4 at d = 9 with bit 64 |
| Otherwise bit 128 | 3 at d = 9 |
| Otherwise | 3 at d = 7, or 4 at d = 10 with bit 64 |

For example, 66 is D with the seventh flag, so D, F♯, A and C have roles 1 through 4. The direct classifier supports bit 256 even though the startup mask table has only 256 entries. [chord_role](harmony.py) was compared on every combination of 32 flag patterns, 12 roots and 12 pitch classes.

Melodic movement introduces a different problem: a step along a scale need not be a fixed number of semitones. The composer can ask for a signed number of scale steps, starting even from a pitch outside the selected scale. The routine at `0x36c44` handles this operation, with a zero step able to return immediately. For off-scale pitches it uses chromatic/degree mappings including `0x524d4`, `0x524b8` and `0x556c0`; for movement it walks semitones, counting scale members through `0x36d3c`.

The scale is determined by the key at `0x54550` and, for minor keys, a mode chosen by the caller. The masks around `0x55730–0x5573c` encode major `0xab5`, harmonic minor `0x9ad`, ascending melodic minor `0xaad` and natural minor `0x5ad`, with bit zero representing the tonic. Minor mode 0, 1 or 2 selects the respective minor mask. Moving downward does not by itself select a different mask.

In the ordinary register range, the independent [diatonic function](harmony.py) can use direct indexing. For a nonzero displacement, divide pitch minus root by 12 to get octave and pitch class. Map the pitch class through `[0,0,1,2,2,3,3,4,5,5,6,6]`. Add the signed step count, then use quotient and remainder on division by seven to compute the octave shift and the index in the selected scale. For instance C♯ in C major maps to degree zero. A step up yields D, a step down yields the B below, and a zero step keeps C♯. We checked 12 roots × 24 starting pitches (1–12 and 36–47) × 15 displacements from −7 through +7 × four scales against the original.

**The low bass exception.** The seed-93 Gigue diverged on voicing call 494. The scale membership test adds 12 to pitch minus root. The initial correction for a chromatic pitch omits the 12. In G harmonic minor, internal pitch 5 puts that second lookup two bytes before the table, where the observed value is zero. A movement of +2 then walks through 6 and 7. Treating this as ordinary octave arithmetic gave 9 and changed the following voicing. Preserving the original lookup behavior reproduced all 3,829 voicing calls and the complete 1,158-attack Gigue.

## 5. How the forms write music

A common score representation does not imply a common composition strategy. The fugue constructs opening material and works through a tonal plan, while the plain chorale can produce a four-part texture by a more direct path. The form-specific routines decide when to create sections and when to call the shared musical helpers. The examples below show how these choices affect the structure of the resulting piece.

### Fugue

The fugue begins by choosing an opening and establishing the tonal route described in Section 3. Even the choice of which voice enters can depend on the random stream. Before composing, `0x1296c` clears ten scratch words, a sentinel and the construction cursor; around `0xf928` the program prepares 64 section slots, marking the first word and eight trailing words with −1.

Type 7 builds its route and calls `0x11044` for opening material. Around `0xfd24` a coin flip affects which of the first two voices enters, and flags including `0x10` or `0x80` are written to the metadata at `0x64418`. Later, the transition helper at `0xe114` and the section constructors alternate between local material and planned destinations. The program can even request playback at `0x40470` while composition is still in progress.

A section record is more than a description of a finished passage: creating one can immediately cause the program to write music. This is why the constructors at `0x12618` and `0x127b8` are useful entry points for tracing composition. In the latter, the record contains the encoded key in word 0, another parameter in word 1, length in word 3 and the cursor at creation in word 4. Words 5–8 can carry individual voice instructions; word 2 and the remaining fields should be treated as opaque unless the caller is known.

The processing routine at `0x12d94` acts on a record immediately, updating the local context and potentially invoking `0x27688`, `0x1e550` and `0x14e6c` among other helpers.

The first five records of the worked example illustrate why simply concatenating sections fails.

| Record | Key | Cursor | Length | First four instruction words |
|---:|---|---:|---:|---|
| 0 | G major | 0 | 8 | −1, 16, −1, −1 |
| 1 | D major | 8 | 2 | −1, 32, −1, −1 |
| 2 | D major | 10 | 8 | 16, 2, −1, −1 |
| 3 | G major | 22 | 8 | −1313, 2, −1, 16 |
| 4 | B minor | 44 | 8 | 16, −1, −1, 2 |

The record cursors are not the boundaries of a simple sequence of adjacent passages: there are gaps, and records 4 and 5 share cursor 44. Moreover, some local keys arise in the course of realizing a region. The first 16 harmony words are `7 7 0 0 2 2 2 66 | 7 73 2 2 7 7 9 9`, which decode as G G C C D D D D7 | G A7 D D G G A A. At unit 8 the local key changes to D while the chord is G. The same chord that was the tonic of G major now functions as the subdominant in D major.

### Chorale and chorale prelude

The plain chorale and the chorale prelude illustrate how two related forms can use very different amounts of search. In the seed-42 plain chorale, the program builds a four-part texture without entering either recursive routine profiled below, registering only 63 primary draws since reset. The chorale prelude, by contrast, uses the section machinery and both recursive searches.

Both forms enter `0x11da4` with different arguments. The plain path fixes width four and prepares starting pitches through `0x1a08c`. It chooses four or six key slots around `0x11fc4–0x11fe4`, and the block loop can reuse an earlier destination. At `0x1218c` it invokes `0x1e61c`, which reads the harmony and key, initializes a missing harmony, uses per-voice register values and accesses the note lanes.

### Comparing the other forms

The counts reveal how differently the forms use the shared machinery. For example, at seed 42 the prelude enters the note-level search but not the voicing search, whereas the fugue and sonatina make extensive use of both. The plain chorale enters neither.

These are instruction visits measured with [profile.py](profile.py), each with seed 42, standalone home selection and player disabled. This is evidence about individual runs. A zero does not prove a routine is unreachable for every seed.

| Form | Key route `159dc` | Section `12d94` | Voicing `234fc` | Note search `293e0` | Interval `2c204` | Terminal `2bd78` |
|---|---:|---:|---:|---:|---:|---:|
| Prelude | 1 | 0 | 0 | 2,558 | 5,741 | 1,921 |
| Fugue | 1 | 22 | 236,964 | 26,194 | 47,623 | 18,228 |
| Fantasia | 1 | 17 | 7,551 | 25,279 | 48,958 | 20,207 |
| Dance suite | 199 | 6 | 7,657 | 12,127 | 20,735 | 6,575 |
| Allemande | 199 | 6 | 7,622 | 11,338 | 20,198 | 6,909 |
| Gigue | 1 | 11 | 50,745 | 9,278 | 13,854 | 4,592 |
| Chaconne | 1 | 29 | 4,216 | 4,622 | 8,434 | 3,417 |
| Sonata | 1 | 20 | 17,519 | 7,496 | 12,589 | 5,717 |
| Sonatina | 1 | 22 | 300,196 | 23,648 | 45,323 | 17,580 |
| Chorale | 1 | 0 | 0 | 0 | 0 | 0 |
| Chorale prelude | 1 | 30 | 12,796 | 5,200 | 7,951 | 4,399 |
| Concerto | 1 | 17 | 12,042 | 7,922 | 12,931 | 5,818 |
| Allegro | 1 | 16 | 156,344 | 34,083 | 64,660 | 26,030 |
| Adagio | 1 | 15 | 24,363 | 19,331 | 38,811 | 15,852 |
| Vivace | 1 | 11 | 50,759 | 26,040 | 40,959 | 12,511 |

The paired selection invokes the prelude then the fugue. The profiler measures the first movement of a selected form. The complete probe captures both in separate machines with a shared tonic and seed. A visit to the route entry is a call, not a count of key changes. In particular the dance counts warrant further study of rejection in the caller.

### Choosing simultaneous pitches

At `0x1f72c`, the [counterpoint search](counterpoint.py) keeps two candidates for the current chord. For each candidate it ranks two ways to reach the next chord. It adds the current score to the better of those two continuation scores, commits the winning current chord, then keeps **both** of its continuations. A tie goes to the second parent.

For example, in a [two-part test](../tests/test_counterpoint.py) the two approaches score −54 and −61. Their best continuations score −15 and −13. The second continuation sounds better in isolation according to the model, yet the first approach wins by five points, −69 to −74. This one-chord lookahead lets the parts move together without exploring every possible ending.

The recursive step at `0x1fb34` checks spacing and part motion, penalizes repeated perfect intervals with an outer voice, and looks for chord tones and doubled leading notes. A tritone participates in both the fourth and fifth tests. An unset key label can affect the minor scale used on the next branch.

[Testing this search in isolation](verify_counterpoint.py) across ten seeds and all 16 selections gave [33,608 matching rankings](counterpoint-validation.json) in 3,673 passages, including 160 unsuccessful searches. This test takes the chords, fixed pitches and other inputs from the original at each invocation. It covers the search in the first movement of each selection. It does not establish that we can generate those inputs independently for every form.

## 6. Three recursive searches

In the first draft of the seed-42 fugue, the second note could have been A or B. Both scored **32**. The difference emerged when the program scored the paths through the next chord. The best continuation through A reached **117**. The best through B reached **120**. That won a place in a draft the composer would discard. The finished fugue begins G–D–B–C.

Three decisions interact here. Which chords can come next? How can the parts realize those chords? Which notes should connect one beat to the next? The program can call the voicing search while it is still exploring chords. In other passages it sends the best available harmony for each pitch class to the melody search.

| Search in the seed-42 fugue | Calls from outside the search | Visits including recursion | Complete candidates |
|---|---:|---:|---:|
| [Chord progression](progression.py) · `0x214d4` | 104 | 75,903 | 14,340 |
| [Voicing](voicing.py) · `0x234fc` | 13,930 | 236,964 | 42,206 |
| [Melodic continuation](melody.py) · `0x293e0` | 1,310 | 26,194 | 18,228 |

A completed candidate can lose. A visit can end before any pitch is scored, or try many pitches in succession. For example, the 26,194 melody visits produced **44,053 scored trials**. The voicing search received 13,926 calls from completed harmonic paths and four direct calls. The plain chorale exercises the harmonic search alone at this seed.

### Why the first draft begins G–B–A–G

The opening G is given to the second voice. The eight rows below show every second note that reached the scoring stage, in trial order. The last column gives a highest-scoring path through each note. Pitch names follow Partita's mapping to MIDI. The counts and endpoint scores were observed at `0x2b764` and independently reproduced from the inputs.

| Second pitch | Partial score | Endings tried | Best final score | Four-note path |
|---|---:|---:|---:|---|
| G3 · 31 | −27 | 13 | 34 | G4–G3–A3–B3 |
| B3 · 35 | 0 | 12 | 52 | G4–B3–C4–B3 |
| D4 · 38 | 21 | 23 | 73 | G4–D4–C4–B3 |
| F♯4 · 42 | 30 | 7 | 104 | G4–F♯4–A4–G4 |
| A4 · 45 | 32 | 7 | 117 | G4–A4–B4–C5 |
| **B4 · 47** | **32** | **23** | **120** | **G4–B4–A4–G4** |
| D5 · 50 | 6 | 21 | 66 | G4–D5–C5–B4 |
| G5 · 55 | −39 | 11 | −10 | G4–G5–F♯5–E5 |

Follow the winning path in internal pitch numbers. After the prepared 43, trial 47 scores 32. Pitch 45 brings the running score to 38. Returning to 43 raises it to 102. G fits the E minor alternative worth 20. At this boundary the register center is 44, one semitone away, with a multiplier of two. **102 + 20 − 2 = 120**. The first window used 166 small random draws and reached 117 endpoints. No appeal to a general rule about Bach's style is needed to explain the three-point win.

Run `python3 -m research.opening 42` with standard Python. The [first phrase](subject.py) continues through a second window worth 134, giving **G4–B4–A4–G4–F♯4–E4–D4–C4**. The last C is the attack on the following boundary. The model derives the route and harmonic choices from the seed. It uses a reduced major and minor vocabulary for this short search. The 14 endings arise during recursion.

### Why the tenth draft survives

A fugue subject is the tune that other voices will take up. The composer judges it as a whole at `0x143d0`. The melody search rewards higher scores. The [subject review](review.py) counts penalties, so lower is better.

Seed 42's first complete proposal gets two penalties. Its highest pitch arrives at subdivision 2, and the lowest pitch occurs more than once. That leaves no qualifying extreme in the second half. Its last pitch is D against the home chord of G major. The fifth costs another point here. The tenth proposal still loses a point for its contour, but it ends on G. The first eight attacks of this proposal also match the finished score. With the recognized disc configured, run `.venv/bin/python -m research.verify_review --seed 42` to print the attempts and their opening pitches.

| Attempt | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Penalty | 2 | 101 | 102 | 100 | 1 | 1 | 4 | 3 | 102 | **1** |
| Allowed | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | **1** |

At `0x132c4` the program increments the attempt counter before comparing. For an opening of length *L*, accept attempt *k*, counting from 1, if its penalty is at most **floor((k + 1) × L / 64)**. For eight units, a score of 1 fails on tries five and six. It could pass from try seven onward. The next 1 arrives on try ten. This explains how C.P.U. Bach can reject and later accept the same score. The branch for a later start divides by 16. The measurements below cover opening subjects.

The review uses information that no single window has.

* **Shape and range.** Track the highest and lowest attacks and where they occur. A repeated low invalidates its position. A repeated high does so when reached from a different pitch. Add one point if neither position reaches halfway. For ordinary opening motion the span in semitones must exceed `min(11, L + 2)` and stay at or below `L + 9`. At least `floor(L / 2)` moves must repeat a pitch or move more than two semitones. Failure, an octave jump or a failed range or motion test sets the penalty to 99. Later charges can raise it further.
* **Rhythm and repetition.** For four units with matching mask pairs after setting the first attack bit, compare the two halves in diatonic steps. Sum the absolute differences at corresponding subdivisions, using 99 for missing steps. A sum below four returns 99 immediately. This comparison can also change the pitches. In minor, `0x375a8` adjusts degrees six and seven using harmony and nearby motion. For example, attempt six at seed 34 lowers C♯ to C at subdivision 6. The step comparison uses degrees recorded before these changes.
* **Balance.** Count each attack once and give the current pitch class another count on each subdivision from the first attack onward. The tonic starts at −1. Each class above one third of the combined subdivision and attack count adds two. Other charges test density, syncopation, chord quality, register, the ending and the position of a preferred unit. That position follows byte 4 of each window's result history. A new value above the running threshold sets the position and replaces the threshold with that value minus three.

### From the seed to the subject

[The planner](../partita/planner.py) supplies the length, subdivision width, initial rhythm bank, keys, preferences and random stream. Draw the entering voice once. The length determines the next steps in the type 7 opening.

| Planned units | First phrase | How the controller prepares it |
|---:|---:|---|
| 4 | 4 | Aim for the home chord and submit the whole result for review. |
| 6 | 4 | Draw a choice of home or dominant for the end of this phrase. Two units still follow. |
| 8 | 2 | Consume a repetition pattern, rebuild the rhythm bank and leave the first destination open. Six units still follow. |

For each unresolved boundary, search the short harmonic routes and project the scores onto twelve pitch classes. Prepare the voice, current rhythm, previous matching pattern, register target and contour bias. Run the melody search. Commit its notes, steps, flags, next chord and advanced random state before preparing the next window. A failed search ends that phrase. In a six-unit subject the controller still attempts the ending.

For all three lengths, [the retry loop](short_subject.py) restores the starting material while keeping the stream moving. From the second attempt onward, draw a fresh rhythm bank. On every fourth attempt, first redraw all 32 preferences and build an extra bank. Skipping that unused bank changes the music. Try `python3 -m research.opening 34 --accepted --midi subject.mid`. The ninth proposal in D minor survives. The MIDI uses Partita's pitch mapping, a harpsichord and a demonstration tempo of 90 BPM.

### A subject can survive a failed phrase

For six units, `0x13118` asks for the opening four. At `0x13120` the program redraws its preferences and rhythm bank. It then writes two units starting at the preceding boundary, this time aiming for home. When the opening search fails, it zeros the failed window's note and step buffers. The preceding rhythm mask can persist. A boundary with no sounding pitch may require a fresh entrance, and the note search can reach back through the gap to the last attack. The second call resets the failure flag.

This happens in **34** of the 10,636 six-unit proposals checked. One survives. Run `python3 -m research.opening 1090 --accepted`. Proposal 11 leaves subdivisions 13–16 empty. Its ending succeeds, the combined line costs one point and the allowance is `floor(12 × 6 / 64) = 1`. Discarding every proposal with a failed first phrase would choose a different subject for that seed.

### How an eight-unit subject reuses a tune

At `0x25908` the controller saves the starting material and divides the subject into four pairs. It selects a repetition pattern and uses the low two bits of each index to identify earlier material. The first two pairs leave their destination open. Pair three aims for the dominant and pair four for the tonic. When a pattern has no earlier source, or the current entry pitch equals the source entry pitch, the program draws a new rhythm bank and writes a fresh pair. Otherwise it can adapt the earlier material. If a pass used no adaptation at all, the program restores the saved material and tries another pattern.

Seed 42's first draft uses slots **0, 1, 0, 1**. The first two pairs supply material for the last two. The arranging routine at `0x225b0` searches for chord paths and pitches on the boundaries. It can retain three alternatives. For each occupied slot, it transfers the source rhythm and diatonic motion, then tries to fill the intervening notes. When the constrained attempt fails it can relax the requirements and search again. Fewer relaxations take priority, with the higher voicing score breaking a tie. In the third pair the three ranks are −113, −82 and −79. The chosen pair ends on internal pitch 33.

The [independent pair arranger](patterned.py) reconstructs that contest in three steps.

1. **Find the outline.** Measure the scale steps between the first attacks of the source units. A leap of more than two semitones to a chord tone inside the second unit can add another anchor. The next step then starts at that anchor.
2. **Fit it to new harmony.** Search two changes of harmony from the current chord. Give the voicing search the harmonic score divided by eight, rounded toward zero. Keep three candidate paths together with their pitches. The voicing workspace survives between paths. Clearing it can change the result when the entering voice is silent.
3. **Fill in the notes.** First keep the boundary pitches, imitate the source rhythm and favor the original scale steps. On failure, relax the step requirement. On a second failure, draw new rhythm indices. Both fallbacks count as a single relaxation. An unrelaxed result beats a relaxed one, then the higher voicing score wins. A tie keeps the earlier slot.

The source itself can change. When seed 13 reaches its third proposal in A minor, the first pair contains F followed by G♯ and A. Preparing the later imitation raises that F to F♯. The vote on the sixth and seventh degrees considers the following boundary. An opening voice has twice the weight of an ordinary continuation. In a separate register adjustment, a continuation averaging more than nine semitones from its target can move by an octave. The two-unit ending of a six-unit subject suppresses that adjustment.

A failed search can leave surprisingly durable state. When no harmonic path qualifies, the arranger restores its last saved pair, initially empty. Restoring a winning pair leaves the random stream and the last search’s failure flag where the final trial put them. An aborted window can leave a rhythm word outside the meter’s range. We represent that unusable mask with one sentinel and check the review decision against the original word.

Try `python3 -m research.opening 42 --accepted --midi subject.mid`. The independent generator produces penalties **2, 101, 102, 100, 1, 1, 4, 3, 102, 1**. At the tenth attempt the allowance is one, so the line survives. This gives us the complete opening subject in one voice.

To check the model without emulation, run `python3 -S -m research.subject_sweep --jobs 4` from the repository root. Compare the output to `independent_sha256` in [review-validation.json](review-validation.json). The [digest](subject_sweep.py) covers the stream state, acceptance decision, penalty and reviewed pitches of each independent attempt. It omits discarded pitches and penalties when the final search failed.

### When the second voice comes in

Run `python3 -S -m research.opening 42 --answer --midi duet.mid` to hear the next ten units. Listen for the delayed entrance. The first voice begins on G, halfway through the first unit. After eight units of subject and a two-unit link, the other voice enters on D with the same delay. The first voice keeps moving underneath it.

The [entry procedure](fugue.py) makes three distinct decisions.

1. **Move to the dominant.** The two-unit link inherits the last pitch of the subject. A temporary note in the other part constrains the arrival. The composer removes that note before placing the answer.
2. **Choose the octave.** The transfer at `0x150fc` preserves the intervals. To place the first note, the controller looks for an attack in the first two ticks and otherwise uses the voice's register. It adjusts the lower limit by half the motion to the next strong beat, truncating toward zero. Seed 42 transposes the whole line up seven semitones.
3. **Write against the answer.** First choose simultaneous pitches at harmonic boundaries. Then [fill the spaces](accompaniment.py) by comparing rhythms and notes while the answer sounds. Repetition can force an earlier rhythm. An unsuccessful trial still consumes random draws. Even a minor answer uses a major tonic as the target during this fill. Finally, both lines [vote together](review.py) on the sixth and seventh degrees in minor. A descending sixth can retain its lower form.

### Why shorter answers can sound different

Run `python3 -S -m research.opening 1 --answer --midi imitation.mid` and listen to the result. Here the second voice arrives as the first finishes the subject. The composer has already tried several ways to make this change of key work. It can preserve the rhythm and direction of the tune while changing the size of its steps.

For a four- or six-unit subject, [the imitation procedure](imitation.py) at `0x247dc` starts by measuring the motion between the first attacks of successive units. A leap onto a chord tone can split one of those movements in two. The procedure then searches for a chord path and boundary notes that fit this outline. It can pivot through a chord shared by two keys, and keeps up to three realizations.

Each realization gets a chance to reproduce the original motion. If this fails, the program relaxes the motion constraint and eventually tries fresh rhythms. The preferred realization is one that needed no relaxation, with the path grade breaking ties. When the composer writes against this line it also tries a prospective bass. This third part affects the scores, even though we hear only two voices.

Now try **seed 30**. None of its realizations passes the strict test. The program discards the two-voice trial, keeps the random draws and writes a two-unit transition before transposing the original tune. This fallback also uses the rhythm indices drawn for the last two units of the six-unit subject.

Two details matter in minor. The scale state after the last trial can survive even when the composer chooses an earlier trial. Resetting that state changed the accompaniment at seed 2043. Later, each unit uses its local key when both parts vote on alterations. For seed 457, the passage goes from C major through E minor to G major. Treating the whole answer as major misses three alterations.

### Checking both voices from the seed

The [comparison](verify_entries.py) starts from a seed with no musical inputs from the worker. It checks the opening pulse, pitches, chords, rhythm masks, marks and random state. Unusable rhythm masks count as a single out-of-range bit. Both parts and the random state matched in [4,096 cases](entry-validation.json).

| First answer | Seeds | Example |
|---|---:|---:|
| Short imitation accepted | 2,141 | 1 |
| Imitation rejected, then bridge and transfer | 737 | 30 |
| Eight-unit subject, bridge and transfer | 1,218 | 42 |

The checks include the rejected trials and their local keys. On the transfer route they also cover the bridge, octave choice, answer, fill and joint pitch alterations. The original interrupted **61** accompaniment fills on this route. The model preserves their partial grids. This comparison stops at the end of the first answer, before the next episode or entry.

Run `python3 -S -m research.entry_sweep --count 4096 --jobs 4` for the same digest using standard Python alone. The [seed-only test](entry_sweep.py) can detect a change to the model. Only the comparison with the original checks the model against the historical program.

### How the voices find their way home

The first answer leaves the music away from its starting key. How does the composer bring it back? The answer depends on which voice started and how the second voice entered. The [controller](transition.py) follows three routes.

| Opening and response | Return passage | Seeds | Listen with |
|---|---|---:|---:|
| Lower part starts | Four-unit episode | 2,019 | 42 |
| Upper part starts, short imitation accepted | Two simultaneous variations | 1,061 | 1 |
| Upper part starts, answer transposed | Two-unit link | 1,016 | 0 |

**Seed 42** starts in the lower part. At unit 18 the two voices begin an [episode](episode.py). Listen for the rhythm of units 4 and 5 in the subject, counting from zero. The lower part plays four attacks in the first unit and three in the second. The upper part takes that rhythm over two units later. The harmony underneath moves through D, D, G, D7 and G, including the closing boundary.

To choose a fragment, the composer grades successive pairs of units. It rewards attacks and leaps of more than two semitones. A fresh attack at the far boundary costs 64 points in these opening cases. A tie in the grade favors the later pair. The composer draws a direction for each of two possible outlines, although this passage uses only the first. To predict a useful register it looks **eight units** ahead in the source. That look ahead can extend into the answer.

The path search can use dominant sevenths of the subdominant and dominant as pivots. It tries to preserve both rhythm and motion in each half, then prefers the path that relaxed fewer halves. The harmonic and voicing grade breaks a tie. Of the 2,019 episodes, 1,734 kept both halves strict, 217 relaxed one and 68 relaxed both. The other part fills the spaces around each imitation.

**Seed 4051** shows why comparing pitches alone can miss a mistake. The upper voice holds through the middle boundary. While filling the first half, the worker places the next attack there temporarily, then restores the tie. Omitting the temporary pitch gave us the same sounding notes and a different random state.

**Seed 1** follows a different plan. The upper voice varies the subject over a new chord path. The lower voice varies the line that accompanied the first answer. Its harmony is already fixed by the upper part. If reproducing the motion fails, the [variation search](variation.py) first relaxes the motion, then releases the boundary pitches while retaining the rhythm. Each pass can change the minor inflections heard by the next search.

**Seed 0** needs only a short link. The lower voice aims for the home key with a temporary bass note at the far boundary. The upper voice then fills against it. The temporary note disappears before the bass makes its real entrance.

Run `python3 -S -m research.opening 42 --episode --midi episode.mid` to hear the first 22 units. Change the seed to hear the other routes. The MIDI preview uses a fixed tempo and instrument.

The [differential test](verify_transition.py) checks the two lines including their shared endpoints, rhythm masks, chords, local keys, marks and random state before and after the passage. It also checks the fragment choice and number of relaxed halves on the episode route. The [standard Python run](transition_sweep.py) reproduced the [same digest](transition-validation.json) in isolation with `python3 -S -m research.transition_sweep --count 4096 --jobs 4`. These checks stop before the bass enters.

### The subject returns in the bass

Run `python3 -S -m research.opening 42 --bass --midi trio.mid`. After 22 units, listen for a half-unit of silence in the bass. Then G–D–B–C returns an octave below the opening. The bass has inherited both the subject and its late start. The eight units that follow bring this preview to 30 units.

How does the composer supply two more lines above it? The [third entry](bass.py) takes shape in three passes.

1. **Place the subject.** Choose an octave for the bass using the first two ticks or, if neither has a note, the register of the new voice. Carry over the rests and ties. In minor, review the new line against the chords.
2. **Vary an earlier part.** If the upper voice opened, borrow its accompaniment to the first answer. If the lower voice opened, borrow the subject for a direct imitation or start at the beginning of the bridge when there was one. Keep the harmony under the bass fixed. Try to preserve the motion and anchor pitches, then drop the motion constraint, then allow the anchors to move while keeping the rhythm.
3. **Write the remaining line.** Search for compatible pitches at the unit boundaries, fill the subdivisions and review the parts together in minor. The score uses lanes 0, 1 and 3 at this point. Lane 2 is silent.

**Reusing a line can change the original.** In seed 457 the accompaniment passes through a minor key. When the composer reads the passage again in the opening major scale, it raises pitch 51 to 52 at tick 33 and lowers 54 to 53 at tick 35. A copy of the completed duet saved before this step would give the wrong notes in the three-voice score.

The [comparison with the offline worker](verify_bass.py) checks the intermediate variation and the completed passage, including its chords, local keys, marks, rhythm indices, masks and random state. It rechecks all four pitch lanes from the beginning. Unusable masks share a single out-of-range value. **All [4,096 seeds](bass-validation.json) matched.** In 1,723 the variation kept the strict constraints. The last fill stopped early in 73 cases, and the reconstruction preserves the resulting partial lines. These two counts describe different steps.

### How three voices change key

In seed 42, the subject has just ended in the bass. The music is back in G major. The next destination in the plan is B minor. Play `python3 -S -m research.opening 42 --sequence --midi sequence.mid` and listen from **20 seconds** into this 90 BPM preview. The upper voices take turns playing a short tune. Each time it comes back, the harmony underneath has moved.

| Units from the start, counting from zero | What to listen for |
|---|---|
| 30–31 | The upper voice sketches a two-unit tune. The bass has only a few pitches fixed so far. |
| 32–33 | The middle voice imitates the tune. The harmony arrives at B minor, a chord that also belongs to G major. |
| 34–41 | The two voices trade the tune in the new key. The middle voice adds counterpoint when the upper voice leads. |
| 42–43 | A dominant seventh resolves to B minor at the boundary of unit 44. |

The [sequence builder](sequence.py) starts with the rhythm of a fragment chosen from the original subject. It remembers **when the fragment was chosen**. In seed 3357, grading the subject again after the bass statement would choose units 4–5 instead of 2–3 because earlier pitches have changed.

**Making a tune worth repeating.** The first search can try four times. It includes the attack at the far boundary in its review. The composer wants a range of at least six semitones and at least two moves that either repeat a note or leap by more than two semitones. After a playable line misses that test, the composer redraws the preferences and doubles the weight at index 12. A playable fourth attempt goes through without the test. Failed attempts consume random draws even when their notes are discarded.

**Finding a pivot.** For a minor destination, move by a scale step in the chosen direction. For a major destination, advance three places around the seven diatonic triads. A chord shared with the destination allows the composer to switch scales. It derives each pair of units from the preceding harmony, but the first tune remains the model for the melodic motion. The imitation can keep the rhythm and release the motion rule after a failed search.

**Finishing the bass.** The bass fills in once the upper parts are in place. In seed 28 the first bass fails. The second search keeps a regular two-attack rhythm. At a tonic cadence, the composer searches backward over the previous unit for the last attack outside the dominant pitch class and replaces it with the dominant in the bass register. That last edit matters even when the search scores and random state match.

**When the sequence fails.** Try seed **1**. The upper parts make several attempts before the composer abandons the sequence. The [fallback](relay.py) starts at the same boundary with the random stream already advanced. It ranks six-unit paths, hands the fragment from the upper voice to the middle and back, and fills in the other lines. In seed 113 the original rhythm is unusable. Four searches fail before the new passage begins.

The [independent sweep](sequence_sweep.py) generated 4,096 openings using standard Python. The [comparison](verify_sequence.py) checked **34,333 phrase searches** against the US offline worker, including rejected trials, and rechecked the complete pitch grid through this boundary. [All 4,096 matched](sequence-validation.json). The initial two-unit tune took 7,016 attempts in total. **66** seeds used the fallback and **83** needed another bass search on the ordinary route. The modulation lasted six to fourteen units. These results cover the explicit Fugue selection with the default settings.

### How the subject comes back in B minor

Play `python3 -S -m research.opening 42 --restatement --midi return.mid`. At **29⅓ seconds**, listen for the top voice. The tune that opened the fugue in G major has come back in B minor. The three voices do three different things here.

| Part | Where the material comes from | What changes |
|---|---|---|
| Upper | The opening subject | It keeps the arrival note from the sequence, then carries the tune into the new register and mode. |
| Bass | A fresh search under the transferred chords | It chooses attacks and pitches, with extra weight on the approach to the tonic. |
| Middle | The line that accompanied the first answer | It tries to keep the old motion and rhythm against the new outer voices. |

**The upper part.** At `0xfdc4` the controller calls the statement builder for eight units. The [transfer](restatement.py) reads the current version of the subject. The change of mode preserves scale degrees. In minor the local chord and direction help decide whether to lower the sixth and seventh. In this example the last three attacks in the upper voice are A♯, F♯ and B. The leading tone A♯ comes from the approach to B minor.

**The bass.** The copied progression can still change. In seed 946 the transfer ends on A minor, but the bass search first resets the last chord to C major, the destination tonic. The bass also consults an unexpected rhythm. The calculation at `0x2c04c` addresses the rhythm grid as `4 × voice + unit`. The grid elsewhere uses `4 × unit + voice`. The penultimate bass grade can therefore depend on a rhythm much earlier in the piece.

**The middle part.** At `0xfe14` the controller returns to the start of this passage. It [adapts the accompaniment](variation.py) against both completed voices. For seed 42 the first search fails. The second releases the motion constraint and keeps the main pitches and rhythm. A further retry can release those pitches too. When the composer compares several possible lines, an earlier strict success can beat a later, less constrained one. Seed 422 exercises exactly that case.

There is a second reason to compare the music from the beginning. In seed 110, rereading the accompaniment lowers one note and raises another at ticks 34 and 38. The new statement starts at tick 120. Checking only the last passage misses both changes.

The [independent run](restatement_sweep.py) and the [ARM comparison](verify_restatement.py) agree for [all 4,096 openings](restatement-validation.json) at `0xfe18`. The check includes the transfer, the outer voices together, **11,570 trial lines** with their random states, the finished harmony and rhythms, and all four pitch lanes from the beginning. **2,689** openings changed mode and **1,563** kept a strict middle line. The comparison groups out-of-range rhythm masks together, as in the preceding tests. It ends before the next episode.

### What happens after the subject returns?

Play `python3 -S -m research.opening 42 --development --midi development.mid`. At **34⅔ seconds**, listen to the highest voice. It begins B–D–F♯, then starts again on A, then on G. Each time it keeps the rhythm and fits the intervals to the harmony. The final F♯ belongs to the next phrase too.

| Start in units | Start at 90 beats per minute | First three attacks | Last attack before the next block |
|---:|---:|---|---|
| 52 | 34⅔ s | B–D–F♯ | C♯ |
| 56 | 37⅓ s | A–C♯–E | B |
| 60 | 40 s | G–B–D | A |

**Why these three statements?** At `0x43ed8` the first choice bypasses an exchange between the two high voices. The second permits a [chain](development.py). The composer picks a four-unit model, takes a descending step and sets up three blocks. It first sketches the outer voices at the boundaries. A search fills the upper line of the first block. The next two searches take that line as their model. Only then does the composer write the bass across all twelve units and fit the middle voice above it. In this case all five searches succeed on the first try.

With other seeds the composer tries up to four versions of the model. It counts leaps and repeated notes and measures the range. If a promising four-unit line repeats an endpoint halfway through, the next attempt can change harmony more often. The search also carries its count of completed candidates across successive windows. Resetting it too soon changes seeds 429 and 873.

**What if the plan fails?** The composer can abandon a chain, keeping every random choice it spent on the attempt. Some fixed pitches survive too. They constrain the [alternative search](cycles.py), even when the player will never hear the rejected line. Seed **9** switches to a descent by fifths. Its three voicings score −288, −192 and −64. The composer also checks how many imitations each voicing can carry without relaxing the rules.

| Route at the end of the episode | Example seed | Offline openings |
|---|---:|---:|
| Two voices exchange a two-unit figure | 1 | 1,948 |
| The exchange fails and a six-unit relay takes its place | 1212 | 47 |
| The top voice carries a chain | 42 | 1,157 |
| A succession of dominants | 0 | 325 |
| A descent by fifths | 9 | 306 |
| A repeated figure over freely chosen harmony | 36 | 313 |

Of these 4,096 openings, **168** tried a chain and abandoned it. The table counts each opening once, under the route that survived. Borrowing a fragment can change a note or extend a tie in the original subject, so the [ARM comparison](verify_development.py) checks every pitch lane from the beginning at `0xfe48`. It also checks each trial line, its random state and success flag, the selected route, the ranked alternatives for the last three routes, chords, keys, marks and rhythms. As before, unusable rhythm masks share one out-of-range value.

The [independent sweep](development_sweep.py) generated **42,887 trial lines** in the [offline run](development-validation.json), including 4,111 interrupted searches. The [player startup run](development-playback-validation.json) added the 17 draws described below and checked **41,504 trial lines**, including 4,013 interrupted searches. Both runs matched the original through this episode. Each run covers seeds 0–4,095 with the default tonic. To reproduce a digest without any game files, run `python3 -S -m research.development_sweep --count 4096 --jobs 4` and add `--playback` for the second run. These checks stop before the connection to the next entry.

### Two voices borrow the same fragment

Play `python3 -S -m research.opening 42 --connection --midi connection.mid`. At **42⅔ seconds**, the descending sequence ends on F♯. Listen for two voices taking turns over the bass. The middle voice starts. The upper voice answers one unit later. Three exchanges carry the music through G, A, B minor, E minor and F♯7 to B minor.

Where do the notes come from? At `0x251dc` the composer chooses a direction for the melodic contour, then picks twice from the two busiest single units of the accepted subject. Both choices can point to the same place. In seed **42** they both pick the eighth and last unit and invert its contour. In seed **1** the two voices borrow different units, the fifth and sixth.

The [connection](connection.py) starts at unit 64 in seed 42. Earlier edits can change the pitches the composer borrows, but the ranking of the fragments survives from the original subject. An opening leap can be suppressed on a later entrance. The composer then subtracts it from the motion still required. The [voicing search](imitation.py) awards all three surviving candidates 5 points apiece. The next step tries to realize their contours, preferring fewer compromises. The composer makes **19 trial lines** in all, including the bass.

| What happens at the end of the episode | Seeds out of 4,096, offline |
|---|---:|
| Already on the local tonic, proceed without drawing | 704 |
| Alternate one-unit motifs | 2,261 |
| Exchange longer figures, aiming for the tonic | 1,099 |
| Try the exchange and fall back to a six-unit relay | 32 |

The exchange starts when a draw from three gives zero. Its destination is constrained, unlike the earlier modulation. A failed search can also leave useful work in memory. In seed **905** the alternating search produces no voicing. The composer recovers a draft saved during the earlier episode and tries just the bass. Starting with an empty draft loses the harmony.

The [offline check](connection-validation.json) covered **53,342 trial lines**, including 2,334 interrupted searches. The [second check](connection-playback-validation.json) covered **53,795 trial lines**, including 2,250 interrupted searches, after the player’s startup choices. Both compare seeds 0–4,095 at `0xfeac` with the default home key and the playback clock idle. They include all four pitch rows from the beginning, the shared endpoint, harmony, rhythm and random state. To repeat the independent run, use `python3 -S -m research.development_sweep --connection --count 4096 --jobs 4`. Add `--playback` for the second digest. The [ARM comparison](verify_development.py) accepts the same options with the original disc configured.

### How starting the player changes the notes

Play the opening of seed **14351** in C major twice, first with the ordinary offline worker and then with the player starting up. The first difference is at tick 122, a little over twenty seconds into these MIDI previews. Both versions bring the subject back at unit 38. What changes is the path the voices take.

```sh
python3 -S -m research.opening 14351 --home 0 --restatement --midi offline.mid
python3 -S -m research.opening 14351 --home 0 --restatement --playback --midi concert.mid
```

The player starts while the composer is still working. Just after the bass entry, the player makes **sixteen binary choices** at `0x40724` and **one choice from three** at `0x4073c`. It saves the results at `0x5741c` and `0x57418`. The composer draws from the same stream when it writes the next passage. Two earlier timing calls use a separate stream. Through the first transposed return the [independent model](performance.py) needs only the seventeen shared draws.

**Two ways to check this.** The [controlled test](verify_restatement.py) runs just the original startup loop in the isolated ARM worker, leaving device services out. With `--playback` the two implementations agreed for [4,096 seeds](playback-validation.json) through the first transposed return, including 11,605 trial lines and all four pitch lanes. The first run exposed two errors. A gap before the top voice enters permits an octave correction in seed 598. A failed bass search in seed 1693 leaves the first attack tied into the next tick.

The second check lets the entire US program run in RetroArch with Opera. Four of 33 concert starts opened with a standalone fugue. At the end of the first transposed return, every pitch, rest and tie in the four lanes agreed in all four cases. Omitting the shared draws changed all four openings.

| Seed | Home | Ticks per unit | Units checked | First different tick without startup |
|---:|:---|---:|---:|---:|
| 14351 | C major | 4 | 46 | 122 |
| 21251 | C major | 4 | 34 | 73 |
| 28613 | A♭ major | 3 | 28 | 51 |
| 48595 | D major | 3 | 32 | 51 |

The [fingerprints](opera-openings.json) cover four consecutive pitch rows, one byte per tick, each including the shared final tick. To compare a local Opera save at that precise construction cursor, run `python3 -S -m research.verify_opera path/to/game.state`. The [checker](verify_opera.py) rejects a different cursor. Later passages can revise earlier notes, and the composer eventually reuses the workspace. These tests establish the opening score through this boundary. Instrument sound and later passages need separate checks.

**One more episode in Opera.** The same four performances reached the next checkpoint. Seed 14351 traded the figure between voices until unit 54, 21251 took a chain until unit 40, 28613 traded the figure until unit 36 and 48595 used freely chosen harmony until unit 38. All four complete prefixes agreed up to the start of the next phrase.

One frame shows why the exact instant matters. At unit 54 in seed **14351**, the isolated ARM worker and the model both leave the top voice silent at tick 216. Opera already shows pitch 48 there. Tracing the next call at `0xfea4` shows that the following phrase writes that note while the cursor still reads 54. The other three shared ticks agree. Use `python3 -S -m research.verify_opera --development path/to/game.state` at this later checkpoint. The development fingerprints cover the completed ticks in each lane. The checker reports the observed and predicted boundary separately. The controlled ARM comparison includes the shared tick in every case.

### Can the player change the harmony?

**Yes, even with the same seed and the same startup choices.** In seed **28613** listen from **24 seconds**. The two previews below share the opening. In the second, the composer has less time to choose the harmony for the next six units.

```sh
python3 -S -m research.opening 28613 --home 8 --playback --connection --midi full.mid
python3 -S -m research.opening 28613 --home 8 --playback --connection --late-at 8 --midi concert.mid
```

We first let the independent model and the isolated ARM worker finish the search. They agreed with each other. The middle voice is the first to differ from Opera in both performances. In seed 28613 it changes at tick **109**, three ticks before the upper voice at 112. In seed 21251 it changes at tick **161**, three ticks before the upper voice at 164.

The missing input is **where the player has got to**. After trying a harmonic path and its voicing, the composer reads the player at `0x23470`. If it has tried at least eight paths and the first score slot holds a viable result, it can stop looking. The player must be active and strictly past `(start unit − 12) × ticks per unit` for this passage. Another setting uses 20 units of lead. The current candidate still counts. The stop flag prevents the next one.

| Seed | Start unit | Last tick permitting more work | Paths with idle clock | One matching stop | Three scores with idle clock | Three scores at stop |
|---:|---:|---:|---:|---:|---|---|
| 21251 | 40 | 112 | 98 | 35 | 64, 64, 84 | 64, 64, 60 |
| 28613 | 36 | 72 | 201 | 8 | 176, 176, 173 | 23, 23, 14 |

The [timing test](verify_timing.py) holds the ARM player's position exactly at the limit until the indicated path and then advances it by one tick. The original routine decides whether to stop. The independent model uses `--late-at` to specify the first path on which the player is past the limit. These examples reproduce every completed pitch, tie and rest in the Opera frames through units 46 and 42 respectively. **The frames alone cannot tell us the exact stopping path.** Several candidates in a row can leave the same three scores in place. Predicting this from a seed alone would require a model of the playback clock and the work done per frame.

**A check during the search.** Two more standalone fugues appeared in subsequent runs of the Opera core. Both matched the earlier startup and episode checks. In seed **14187** in D major, the passage starts at unit 44 with four ticks per unit. We observed the path counter advance from 192 to 193 while the player was at the limit of 128. At tick 129 the counter reached 194, then the composer moved on. The three scores already stood at 139 each. Finishing all 201 paths in isolation gave the same completed notes.

Across [six performances](opera-openings.json), four agreed through the connection with the clock idle. These were 14351 and 33705 after an exchange, and 48595 and 14187 after alternating motifs. The other two required the timing condition above. In all four alternating cases Opera already showed a middle-voice attack at the shared endpoint. Running the next ARM call at `0xfed4` reproduced all four attacks without changing earlier pitches. The connection check stops just before this entry.

To check a matching frame locally, use `python3 -S -m research.verify_opera --connection --late-at 8 path/to/game.state` for the second example. Run `python3 -m research.verify_timing` with the original worker configured to repeat the controlled tests. Neither the score comparison nor the MIDI previews test the original instrument sound.

### The subject moves to the middle voice

Play `python3 -S -m research.opening 42 --middle --midi middle.mid`. At **46⅔ seconds** the upper part lands on B and holds it for one unit. Halfway through that unit the middle voice takes up the subject on that same B. Listen for **B–F♯–D–E** against the rising bass. The subject keeps the half-unit delay from the very beginning of the fugue.

The instruction at `0xfed4` calls the same phrase builder used for the high entry. This time the [independent composer](restatement.py) transfers the subject to voice 1. It keeps a note already sounding on the boundary and maps scale degrees into the local key. It then searches once for a bass line. The upper voice usually falls silent. There is no new countertheme to fit.

**One switch changes the bass.** The high entry rewarded roots near the cadence in the [chord grades](harmony.py) and in the [melody search](melody.py). Both bonuses are off for the middle entry. In a controlled comparison on seeds 0–63, leaving the bonuses on changed **44 bass lines** and the outgoing random state in **34 cases**.

**What a discarded line can leave behind.** In seed **141** an abandoned sequence has already written upper notes beyond the later, shorter episode. These notes and their rhythms survive into the middle entry, changing the bass underneath. In seed **162** the earlier draft also leaves its harmonic context. In seed **1** with player startup the last leap of the relay reaches one tick past the boundary. That pitch changes the bass rhythm in the first two units. In seed **2486** even the final notes can agree while the next random state differs. The test therefore checks both.

**Minor inflections can depend on the entry mark.** In seed **101**, the mark at the start is 5. The low bits identify the middle voice, which gets twice the usual weight in the [vote on the sixth and seventh degrees](review.py). The corresponding pitches in D minor rise from B♭ and C to B and C♯. In seed 42 the mark is 37. Its extra bit disables this special weighting.

The [offline results](middle-validation.json) include 1,537 four-unit, 1,341 six-unit and 1,218 eight-unit entries. The [player startup run](middle-playback-validation.json) covers the same seeds. The [ARM check](verify_development.py) compares the transferred line and harmony before the bass search, the bass before the final minor adjustments, the full four-row grid through the shared endpoint at `0xfed8`, the rhythms, marks, keys and random state. Use `python3 -S -m research.development_sweep --middle --count 4096 --jobs 4` to reproduce the independent digest. Add `--playback` for the second run.

All [six Opera performances](opera-openings.json) agree on the completed ticks after using the same connection timings as before. The checkpoints are units **70, 50, 46, 48, 74 and 56** in the order recorded there. In four frames an upper note is already visible at the shared boundary. The [frame comparison](verify_opera.py) reports it separately. To compare the second timing example after this entry, run `python3 -S -m research.verify_opera --middle --late-at 8 path/to/game.state`.

### When the bass changes first

At **52 seconds** in the [independent MIDI example](opening.py), seed **42** begins a six-unit sequence. The first four notes in the upper voice are B, F♯, D, F♯. Two units later the same shape starts on A, and two units later on G. The last harmony is F♯ major, the dominant of B minor. To hear it, run `python3 -S -m research.opening 42 --continuation --midi continuation.mid`.

The controller calls [the same episode routine](development.py) again at `0xfef8`. Its choices now depend on what the middle entry left behind. In seed **2993** with player startup, the original tried a long sequence and abandoned it. A high A from that attempt survived two ticks into the new passage. Keeping it in the [voicing search](cycles.py) changed the first upper outline from C, C, C to C, G, A. The melody search rejected that first attempt. Clearing the A too soon produced a playable line and sent every subsequent draw down a different path.

**A second look at the D major performance.** Earlier in seed **14187**, letting the composer finish the search made no audible difference. At unit **56** it does. The player catches up at the first tick past `(56 − 12) × 4 = 176`. Two consecutive samples from Opera show why a single snapshot can be misleading.

| Sample | Player tick | Harmonic paths tried | Scores kept |
|---|---:|---:|---|
| Before crossing | 176 | 325 | 73, 74, 75 |
| After crossing | 177 | 326 | 73, 74, 75 |

The search then moves on. In a [controlled comparison](verify_timing.py), advancing the player past the limit on path **326** reproduced all four pitch rows through unit **62**, including the shared endpoint. The frame samples bracket the change in player position. They cannot pinpoint the instruction that read it. With the player still, the composer found scores of **135, 134, 134**. The two versions differ in 15 voice and tick positions. Listen near **37⅔ seconds**. The bass changes first at tick **226**, then the upper voice at **227**.

```sh
python3 -S -m research.opening 14187 --home 2 --playback --continuation --midi full.mid
python3 -S -m research.opening 14187 --home 2 --playback --continuation --episode-late-at 326 --midi live.mid
```

Five of the [six Opera runs](opera-openings.json) had a frame for this comparison. They agree through units **58, 54, 56, 80 and 62**, using the earlier timing settings for the connection and the new one for 14187. The capture of 14351 stops before unit 82. To compare your own matching frame for 14187, use `python3 -S -m research.verify_opera --continuation --episode-late-at 326 path/to/game.state`.

The [offline sweep](continuation-validation.json) and [player startup sweep](continuation-playback-validation.json) each cover seeds 0–4,095 with the playback clock idle. Both compare the route, trial melodies, random state, rhythms, harmonies and four pitch rows at `0xfefc`. The [independent sweep](development_sweep.py) needs only Python. Run it with `--continuation --count 4096` and add `--playback` for the second result.

### Four units in the space of two

At **56 seconds** in seed **42**, the upper voice plays F♯, C♯, B, D, C♯, G, E, F♯ and lands on D. The bass comes home to B. Use `python3 -S -m research.opening 42 --cadence --midi cadence.mid` to hear the arrival.

The [cadence](cadence.py) starts with a question at `0xff1c`. Does the final chord already equal the local tonic? If it does, the composer skips this entire passage. Otherwise it writes the bass first, adds the middle voice and then the upper voice. Each new line can use notes from the ones already written.

| Route | Condition | Offline | Player startup |
|---|---|---:|---:|
| Skip | Already on the tonic | 616 | 693 |
| Ordinary | Two units at the current pulse | 1,205 | 1,145 |
| Compressed | Four ticks per unit and bit 3 of the rhythm mask set | 2,275 | 2,258 |

On the fast route, `0x419c` doubles the requested length, changes the rhythm mask and raises the melody search’s direction parameter by nine. The routine at `0x4338` keeps ticks **0, 2, 4, …, 16** of the four-unit draft. Its chord, key and marking labels follow a different rule. Each pair is written twice to the same slot, leaving the second label in place. In seed 42 the four draft harmonies are F♯ major, G major, C♯ diminished and F♯ seventh, resolving to B minor. The two surviving labels before the resolution are G major and F♯ seventh.

**A failed bass still leaves a chord.** The search remembers the most recent suggested chord and key for each pitch class. When a line fails, the program writes zero in the last note slot. For an unresolved harmony, that zero selects the suggestion for C. It can come from an earlier passage. In seed **1110**, preserving the chord alone still gave the wrong stream state. The chord was C major but its remembered key was G major. This also explains why treating a chord code of zero as empty loses information. The [tests](../tests/test_cadence.py) cover both keys, the short pulse and the compressed draft.

In seed **1369** with player startup, the notes and random state agreed even when four suggestions were wrong. A rhythm mask of 17 cannot fit into four ticks. The program still evaluates the harmony *before* rejecting the rhythm. That changes the suggestion for C from C major to F major. The episode ends on the tonic, so the cadence leaves that choice intact.

Across seeds 0–4,095 in both settings, the four pitch rows, outgoing random state, final chord, key and mark labels, and all twelve chord and key suggestions matched the ARM worker at `0xff5c`. The rhythm comparison uses the same sentinel for all unplayable masks. Run `python3 -S -m research.development_sweep --cadence --count 4096` with or without `--playback` to reproduce the independent digests. They also include the internal trial melodies. The [ARM verifier](verify_development.py) checks those trials individually on selected cases.

### Where the harpsichord sound comes from

The composer writes a score. The 3DO player gives the notes their sound using a separate collection of recordings. On the US disc, `CPUBachAIFF/paks/` contains **17 banks** with 113 AIFF entries. Counting identical sound chunks once leaves 104. A separate audiovisual stream is also present. We found no standalone Standard MIDI files in the directory listing.

The solo and duet harpsichord banks are byte-for-byte identical. Each contains eight mono, 16-bit recordings. The reference pitches are spaced a fifth apart, from MIDI 39 to 88. Each recording supplies a pitch range and a forward sustain loop. The ranges together span MIDI 30 through 90. These are file metadata. Establishing exactly how the player tunes and loops the notes requires a separate playback comparison.

This explains why a matching score can sound different on another machine. Partita can export the notes as MIDI and render them with a modern SoundFont. None of the original recordings are included here.

### Can an instrument change the notes?

Listen to the **same seed in E♭ major** twice. Start just before **9½ seconds**. The lower voice takes up the subject. With keyboard scoring there is a moving upper part above it. With Strings, the upper voice holds its arrival and falls silent. The difference is easiest to hear when the sound itself stays the same.

```sh
python3 -S -m research.opening 52127 --home 3 --playback --scoring harpsichord --cadence --midi keyboard.mid
python3 -S -m research.opening 52127 --home 3 --playback --scoring strings --cadence --midi strings.mid
```

The `--scoring` option sets the instrument used **while composing**. Both sketches use the same harpsichord patch. The first pitch difference is in the middle voice at tick **43**. The keyboard version reaches this checkpoint at unit **50**, the Strings version at **58**.

**What Opera revealed.** For this performance the isolated C translation and the independent model agreed with each other but disagreed with Opera. At unit 14 the original game had left the upper slot empty. The [concert lottery](verify_choices.py) stores the instrument number at `0x5496c`. At `0xfcc8` the composer adds four to the number and tests bit 3. It consults the result again at `0x1182c` and `0x11d08`, depending on which voice introduced the subject.

| Instrument positions | Concert choices | Third entry |
|---|---|---|
| 0–3 | Piano, harpsichord, organ, synthesizer | Write both accompanying voices |
| 4–11 | Oboe, flute, recorder, violin, strings, woodwinds, chorus, trumpet | Omit the upper line |

In 52127 the missing variation also changes which rhythm the middle voice follows. The original uses the **subject’s repetition pattern**. Before the player starts, the random stream is at 2,249,686,948 with keyboard scoring and 4,000,616,185 with Strings. The later episodes can now take different routes. The [twelve-instrument test](scoring-validation.json) checks the split on four seeds by changing the setting supplied to the ARM worker.

**Three ways to check the same passage.** Opera runs the full game from the owner’s disc. The private translation runs separately, with the player’s random choices enabled and a stop at `0xff5c`. The independent Python composer starts with the seed, key and instrument. In both [captured performances](opera-cadences.json), all four pitch rows agree through unit **58**, including the shared endpoint. At three ticks per unit that gives 700 positions per performance. The two isolated workers also agree on the outgoing stream state. The full game has already drawn more numbers by the sampled frame.

| Seed | Concert setting | State at the worker boundary | State in the later frame |
|---:|---|---:|---:|
| 48595 | D major, organ | 3,499,788,306 | 3,211,793,515 |
| 52127 | E♭ major, strings | 851,158,751 | 3,937,562,234 |

To repeat the [three-way check](verify_audition.py), generate the [local C worker](decompile.py) and run `python3 -S -m research.verify_audition`. It builds a temporary diagnostic copy and compares against the recorded fingerprints. Run `python3 -m research.verify_audition --instruments` for the original ARM comparison. To compare a matching live frame from your own copy, use `python3 -S -m research.verify_opera --cadence path/to/game.state`. The frame supplies the scoring choice automatically. The listening examples above need only Python.

### Turning the subject upside down

**Listen for C, E, C, D, E.** In seed **2** the subject begins with a rising third, returns to C, then climbs by step. At unit **68** the middle voice answers that shape with A, F, A, G, F. The third now falls and the steps descend. There is an extra A on the downbeat because the previous phrase ends there.

[Listen to the inversion](https://long-programming.github.io/cpu-bach/examples/Fugue-2-inversion.mp3) · [Download the MIDI comparison](https://long-programming.github.io/cpu-bach/examples/Fugue-2-inversion.mid)

The 17-second example isolates the subject, then the inversion at **5.3 seconds**, then repeats the inversion with its bass at **10.7 seconds**. Both melodies come from the independent Python composer. The excerpt uses Partita’s harpsichord playback. In the [full prefix](opening.py) the inversion enters at about **45 seconds** at 90 BPM.

At `0x11044` the program draws a voice, upper or middle. For a six-unit subject with no change of mode, it sends the whole subject to `0x246c8` with a negative length. That reverses the direction of the intervals. The [independent implementation](reprise.py) reflects the outline and the optional leaps within each chord, then fits new pitches to the destination harmony. It can relax the requested motion or replace the rhythm if a trial fails.

| Seed 2 | First candidate | Second | Third |
|---|---:|---:|---:|
| Harmony and voicing grade | −5 | −6 | −6 |
| Strict imitation survived | Yes | Yes | Yes |
| Chords before the final F major | F, F, F, Gm, Gm, C7 | F, Dm, Dm, Gm, Gm, C7 | F, F, Dm, Gm, Gm, C7 |

All three kept the requested motion and rhythm, so the first wins on grade. The bass follows a regular pulse. **Reading the source can change it.** In seed 52 the three trials also change a note in the original A minor subject. The F at tick 15 becomes F♯. This is why the comparison checks all the earlier pitches again.

The other route copies the subject into the new key. In **seed 42**, the upper part enters in B minor at unit **86**. Listen at **57⅓ seconds** in the second example below. The earlier middle voice holds its B for one unit, then drops out.

```sh
python3 -S -m research.opening 2 --reprise --midi inversion.mid
python3 -S -m research.opening 42 --reprise --midi return.mid
```

**One attack separates the frames.** In two Opera performances the cursor reads **62** at the end of this entry. All 744 pitch positions before the shared tick agree with the C translation and the independent composer. The difference is one pitch at tick **186**, where the next answer begins. At the stop inside the composer, the middle part is silent. Running the original ARM program to the first melody call of the answer reproduces both the [captured notes and the random state](opera-reprises.json). In each case the harmonic preferences consumed eight draws.

| Performance | State after the entry | State at the first melody call and in Opera | New middle pitch |
|---|---:|---:|---|
| 48595, organ | 2,589,827,010 | 1,108,035,386 | F♯ |
| 52127, strings | 982,424,542 | 2,477,808,086 | E♭ |

The [comparison](verify_audition.py) runs with `python3 -m research.verify_audition --reprise` on a configured research machine. The two MIDI commands above use only standard Python. The [offline sweep](reprise-validation.json) and [player startup sweep](reprise-playback-validation.json) cover seeds 0–4,095 with the playback clock idle. All **8,192** comparisons matched at `0x1127c`, including **922 inversions**. The [verifier](verify_development.py) checks the trial melodies, grades, labels, rhythm masks, chord suggestions, entire pitch grid and outgoing random state.

**The right music can hide the wrong search.** With player startup enabled, seed 67 exposed a difference in the order of two candidates. Discarding everything after the compressed cadence produced grades of −125, −125, −126. Two notes from a much longer draft still constrained the fourth unit ahead. Restoring that constraint recovered the original order of −125, −126, −125. The final notes and random state were identical in both runs. All **12,171 trial melodies** now agree across the two sweeps.


### When the answer has to wait

At unit **62**, the original game in Opera appeared to be writing a new middle voice in both concerts. Only one of those entrances survives.

[Hear the two answers](https://long-programming.github.io/cpu-bach/examples/Fugue-answers.mp3) · [Download the MIDI comparison](https://long-programming.github.io/cpu-bach/examples/Fugue-answers.mid)

Both excerpts start at unit 58. The independent composer wrote the notes using each concert’s scoring setting. We play both on harpsichord at 90 BPM so the entrances are easy to compare.

* **0:00 · Seed 48595, D major, organ setting.** The upper voice opens with D down to G. At **2.7 seconds**, the middle voice answers with F♯ down to C♯. The new bass completes the passage at unit 66.
* **0:06.7 · Seed 52127, E♭ major, strings setting.** Listen to the upper line climb from A♭ to C. The middle voice was about to enter on E♭ at **9.3 seconds**. Instead the upper voice and bass carry on alone for two more beats. At **10.7 seconds** the middle voice finally enters on E♭, rising to G. It reaches the end of the answer at unit 68.

**Why the delay?** For a four- or six-unit subject, the [composer](response.py) first tries to fit an imitation against the continuing voice. An inverted subject becomes the new model. The program can rank up to three harmonizations and try each melody again under looser rules. Even if the winning melody needed that concession, the composer still writes its accompaniment. It then discards the passage, keeping every random draw it spent on the attempt. In the strings example all three strict attempts failed.

An eight-unit subject goes straight to the bridge. The same bridge follows a rejected answer. The composer plants a temporary note at the far end to guide both parts, then removes it. It borrows the subject and an earlier accompaniment, fits the lines to their new registers and writes a fresh bass. At the far end it makes the arrival chord major even in a minor key.

**Did Opera and the decompiled program agree?** Opera ran the original game. We ran the private C translation separately, stopping at the end of the answer. The independent Python composer used the same seed, tonic, scoring and player startup. All four pitch rows agreed with the [two captured performances](opera-responses.json), including the last shared attack. Each position can hold a note, a tie or a rest.

| Performance | Positions checked | Random state after the answer | Further draws before the observed state | State in Opera |
|---|---:|---:|---:|---:|
| 48595 | 796 | 2,518,474,107 | 8 | 117,180,243 |
| 52127 | 820 | 3,642,069,021 | 32 | 552,958,077 |

Advancing the original ARM routines by those draws reproduced both states with the same pitches. This locates a point in the search consistent with each frame. It does not identify the exact instruction the console was executing. Run `python3 -m research.verify_audition --response` with the local research setup to repeat the [comparison](verify_audition.py). To write either score from the beginning using standard Python alone, run

```sh
python3 -S -m research.opening 48595 --home 2 --scoring organ --playback --response --midi direct.mid
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --response --midi delayed.mid
```

Across the [offline](response-validation.json) and [player startup](response-playback-validation.json) sweeps, **4,222** answers entered directly, **1,534** followed a rejected attempt and **2,436** skipped the attempt. The [ARM comparison](verify_development.py) checks all **42,614** melody trials, including **5,922** interrupted trials. It also checks every earlier pitch. In seed 413, rereading the inverted subject lowers a bass note at tick 206 by a semitone, ten ticks before the new answer begins.


### Two performances meet at unit 70

The strings took two beats longer to answer. By unit 70, both performances have reached the same place in the form. The organ performance filled four units with variations. The strings needed only a two-unit link. Each is back on its own local tonic, ready for the bass to enter.

| Opera performance | Answer ends | Return to tonic | Units at the next entry | Random state |
|---|---:|---|---:|---:|
| 48595, organ | 66 | Four units of variation | 70 | 278,746,583 |
| 52127, strings | 68 | Two-unit link | 70 | 2,566,496,037 |

This time, the [Opera frames](opera-resolutions.json), the private C translation, the isolated ARM routines and the independent Python composer agree on **all 844 pitch positions per performance** and the corresponding random state. No extra draws are needed. The examples come from different seeds, keys and instrument choices. The matching lengths illustrate the structure of these two pieces, without isolating the effect of any one setting.

The [return to the tonic](resolution.py) takes three routes. The deciding voice is the one that introduced the subject at the start of the second exposition.

* **Upper voice, immediate answer.** Vary the subject over a new progression. Keep the chosen chords fixed while varying the accompaniment from the first exposition. Restore the ordinary preferences for the bass. This takes the length of the subject, four or six units.
* **Upper voice, delayed answer.** Start with a short middle line. Fit the bass beneath it and finish with an upper line against both. The two units here balance the bridge heard earlier.
* **Middle voice.** Choose a two-unit fragment of the opening subject. Trade it between the middle and upper voices, write a complementary middle line in the second half and add the bass. This takes four units.

**Earlier edits change which fragment wins.** Seed 2324 first favors units 4–5 of its subject. When the composer returns to the same material, the pitches have changed enough for units 0–1 to win. Keeping the old choice misses all three voicing grades. The revised choice reproduces three equal grades of −3.

The [offline](resolution-validation.json) and [player startup](resolution-playback-validation.json) runs match through this point for seeds 0–4,095. Together they include **2,087** pairs of variations, **1,975** short links and **4,130** exchanges. The [comparison](verify_development.py) checks **57,287** trial melodies, including **7,875** interrupted searches. It stops at `0x11778` or `0x11c9c`, before the bass subject can overwrite the shared beat.

Use `python3 -S -m research.opening 42 --resolution --midi link.mid` for an independent preview. On the research machine, `python3 -m research.verify_audition --resolution` repeats the [four-way comparison](verify_audition.py).


### When the bass remembers the inversion

Listen to seed **2** again with `python3 -S -m research.opening 2 --bass-return --midi bass.mid`. At unit **84**, the bass takes the inverted melody we heard earlier. The rising third from the opening still falls. In seed **42**, the bass brings back the original subject at unit **106**. These examples use the offline stream.

[Listen to the full minute on harpsichord](https://long-programming.github.io/cpu-bach/examples/Fugue-2-bass.mp3) · [Download MIDI](https://long-programming.github.io/cpu-bach/examples/Fugue-2-bass.mid)

The bass enters at **0:56** in this preview. The independent composer supplied the notes. Partita played them with its General MIDI harpsichord at 90 beats per minute.

The [bass entry](bass_return.py) finishes the second exposition. The composer takes the chosen subject from the score as it now stands, moves it into the bass register and adapts it to the local mode. Even a change between two minor keys can trigger this adjustment. The original uses a signed remainder to compare the register shift with the distance between tonics. The difference matters when a line drops by more than an octave.

The composer then varies a second melody against that bass. Which melody depends on who led the exposition.

| First voice | Immediate answer | Delayed answer |
| --- | --- | --- |
| Upper | Use the upper line during the answer | Skip the bridge and use the upper line during the answer |
| Middle | Use the new subject itself | Begin two units earlier, at the start of the bridge |

It tries to keep the original motion and rhythm, then the important pitches, then just the rhythm. The [third line](bass.py) fits around the two already in place. In concert settings 4–11 the composer omits the upper line. Depending on which voice led, this can remove either the variation or the free line.

Three details are easy to miss if we compare only the final music.

* **A scoring note can disappear.** In seed 15 a draft places pitch 42 just past the shared beat. That note participates in ranking the variation. The winning line starts 38, 37, 42, 43. The second pitch is now 37.
* **Reading a line can change the earlier score.** In seed 1 the composer lowers two older bass notes from 39 to 38, at ticks 308 and 312. All sounding voices participate in the minor-key decision. In **291 of 8,192** comparisons at least one earlier pitch changed.
* **A discarded idea can narrow the next search.** With player startup and Strings, seed 34 leaves pitches 53 and 33 beyond the next subject. Testing the harmonies against them reduces ten candidate progressions to the two observed in the original. The voicing search sees a cleared grid after the harmony test.

The [offline](bass-return-validation.json) and [player startup](bass-return-playback-validation.json) comparisons through `0xffc4` each cover 4,096 seeds with the default worker settings. Each set contains **3,635** ordinary subjects and **461** inversions. Across both sets the [verifier](verify_development.py) checks all **24,422** melody trials, including **7,504** interrupted searches, the entire four-part score so far and the random state. To repeat a small independent run, use `python3 -S -m research.development_sweep --bass-return --count 32`.

**What was Opera doing at unit 74?** The [Strings frame for seed 52127](opera-bass-returns.json) agrees with the independent composer, the private C translation and the original ARM worker in all **888** pitch positions before the shared beat. At that beat the upper line is empty in the three workers. Opera already shows pitch 48. Advancing the original worker into the next episode supplies exactly that pitch. After eleven more random choices, the four boundary pitches and the random state also match the frame. This comparison concerns the score under construction. It does not measure the audio waveform or the precise instant a listener hears a note.

On a research machine with the local reference materials, `python3 -m research.verify_audition --bass-return` repeats the [comparison](verify_audition.py). The standalone preview runs with standard Python alone.

### Five exchanges on the way to C minor

After the bass entry, listen for a short figure that moves back and forth between the two upper voices. In the Strings performance of seed **52127** the upper voice starts on C. Four units later it starts on A♭. Four more units bring it down to F. The middle voice takes the intervening turns.

| Unit | Voice carrying the figure | First six ticks | Key label at entry |
|---|---|---|---|
| 74 | Upper | C E♭ F D♭ C D♭ | A♭ major |
| 76 | Middle | B♭ C D♭ C B♭ C | A♭ major |
| 78 | Upper | A♭ B♭ C B♭ A♭ B♭ | C minor |
| 80 | Middle | E♭ F G E♭ D E♭ | C minor |
| 82 | Upper | F A♭ B♭ G F G | C minor |

<a id="modulation"></a>

[Listen to seed 52127, with the exchange at 0:49](https://long-programming.github.io/cpu-bach/examples/Fugue-52127-cadence.mp3) · [Download MIDI](https://long-programming.github.io/cpu-bach/examples/Fugue-52127-cadence.mid)

The harmony anticipates the change. The C minor triad at unit **77** can still be heard as iii in A♭ major. At **78** the [sequence](sequence.py) starts using the new scale. The bass takes D, G and C into the last chord. To hear the passage in context, run `python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --modulation --midi exchange.mid`. Strings determines the writing. The preview plays it on harpsichord.

**Which fragment gets a turn?** The [ranking routine](episode.py) rewards attacks and leaps. On an ordinary restatement, the original calls the two scans again at `0x1116c` and `0x11184`, using the opening as it sounds now. It inserts candidates into the existing list. A fragment whose grade changed can occupy two places. Seed **836** has unit **3** in both leading single-unit slots. When the subject is inverted, the old rankings survive. In seed **3357**, starting the player leads to a sequence using the rhythm at units **2–3**. Using the fragment from the first exchange instead would choose **4–5** and alter the first two-unit melody.

**What does the game keep when a plan fails?** The [episode controller](development.py) can trade a fragment between voices or shift a model by a scale degree at each repetition. It can also [join a familiar progression partway through](cycles.py). In offline seed **69** the arrival chord C is already the dominant of the destination, F major. The composer needs only C, C7 and F, holding each of the first two chords for two units.

* **A destination.** In seed **2293**, the alternating voices try to close in A minor. The melody fails twice. The next search still requires an A minor ending, so the [six-unit relay](relay.py) closes with D minor, E7 and A minor.
* **An unfinished draft.** Seed **465** abandons a sequence and finds no playable voicing in the open search. The composer retrieves the earlier four-unit bass entry from before the free voice was filled. Two units remain blank in the six-unit passage. The middle part and bass each attempt one of the missing chords. Even a failed attempt can leave a chord from a previous recommendation.
* **A different rhythm.** In seed **2857** the first bass fails. The retry spaces its attacks at ticks zero and four of each six-tick unit. Moving the second attack to tick two changes the subsequent middle voice.

**How Opera checks the reconstruction.** The [live frame at unit 84](opera-modulations.json) matches all **1,012** signed pitch positions across four lanes, including the shared attack. The independent program and the local C translation reach random state **546,472,200**. Advancing the original ARM worker eight more random calls gives the exact frame state **3,475,079,360** with the same notes. The [diagnostic](verify_audition.py) checks that offset separately. This comparison concerns the written score and random stream. It does not compare audio samples.

The [offline](modulation-validation.json) and [player startup](modulation-playback-validation.json) runs cover seeds **0–4,095** with default settings and an idle playback clock. The [ARM comparison](verify_development.py) checks the whole score prefix, each melody trial, the local harmony, rhythm masks, index and mark fields, chord recommendations and random state at `0x10000`. Across the two runs, 78,857 trials include 8,229 interruptions. The top two-unit fragment and the two leading one-unit choices matched. Some lower ranks remain unresolved, including the second two-unit slot in seed 265. All twelve instrument settings matched the ARM worker in four additional playback checks per setting, using the two concert seeds above and seeds 2 and 15.

### Does the music need a bridge?

Try `python3 -S -m research.opening 1 --arrival --midi arrival.mid`. In seed **1** the preceding episode reaches the key of C major but ends on D minor. The [connection](connection.py) adds ten units. It visits G and C, moves away to F and finally reaches C through a diminished triad on B and a G7 chord. In seed **0** the preceding episode already has the right final chord. Both scores reach this checkpoint at unit **110**.

The [controller](performance.py) compares the chord at the cursor with the planned tonic. When they agree it goes straight on without drawing a random number. Otherwise one draw selects a longer exchange or six short alternating fragments. An unsuccessful exchange can fall back to the six-unit relay.

| Route to the next entry | Offline | With player startup |
|---|---:|---:|
| Already on the tonic | 1,698 | 1,700 |
| Six alternating fragments | 1,598 | 1,613 |
| Exchange completed | 766 | 761 |
| Relay after an unsuccessful exchange | 34 | 22 |

**The key at the cursor matters.** In offline seed **2429**, an earlier failed search left the music in E minor while the plan calls for D major. Starting the next search directly in D changes the chords. Following the [local key](imitation.py) gives A minor, D, E minor, B, E minor, A7 and D. The key label switches at the A7.

**The extra two units matter too.** With player startup, seed **3934** restores an eight-unit variation into a six-unit passage. The following search can still see the last two units, including C7 and F. A rhythm index of **5** even survives into the new phrase. The [tests](../tests/test_arrival.py) check this separately from the pitches.

Across the [offline](arrival-validation.json) and [startup](arrival-playback-validation.json) comparisons through `0x10064`, all 8,192 prefixes matched the original worker at the same settings as above, including 77,515 melody trials and 3,450 interruptions. The standalone generator uses standard Python. The [reference check](verify_development.py) requires the local research setup.

### Three entrances in six units

The middle voice has only sung half its theme when the upper voice comes in. Two units later the bass joins them. In a fugue this overlap is called **stretto**. Here is the plan for seed **52127** in the Strings performance. Each column spans two units.

| Voice | 84–86 | 86–88 | 88–90 |
|---|---|---|---|
| Upper | Holds, then rests | Begins on D | Finishes its statement |
| Middle | Begins on C | Finishes its statement | Adds counterpoint |
| Bass | Accompanies | Accompanies | Begins on F |

The [stretto controller](stretto.py) fits all three entrances to a common set of chords. It starts with the first four units of the subject, even when the original subject was longer. The bass gets only the first two. The [voicing search](imitation.py) retains three settings here, with scores of **−142, −128 and −142**. Each setting gets its own attempt at all three entries.

For this seed each of those nine attempts to copy both the motion and the rhythm fails. All nine retries with the rhythm alone succeed. Once the winner is known, the [accompaniment](relay.py) fills the first four units of the bass and the last two units of the middle part. That makes **20 melody searches** to write six units of music.

```sh
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --stretto --midi stretto.mid
```

**What was in the score while Opera was playing?** The [frame at unit 90](opera-strettos.json) contains the same **1,084 pitch positions** as the independent generator, including rests, ties and the shared attack on E♭, G and C. The local C translation and the isolated ARM worker also agree. The worker stops with random state **266405228**. Advancing the ARM program by eleven more draws reaches Opera’s **3419201923** without changing the score so far. The [comparison](verify_audition.py) checks the score again at that point. This tests the notes in the running game. It does not compare rendered sound.

Two [regression cases](../tests/test_stretto.py) show why checking only the newest notes is insufficient. In seed **76**, rereading the opening for the short bass entry lowers a G♯ to G back in the first phrase. In seed **1480**, a retry holds a middle note from an unfinished line. Leaving that hold out changes the upper part of a discarded draft and the random state, even though the winning notes still agree.

Through `0x10094`, the [offline](stretto-validation.json) and [startup](stretto-playback-validation.json) checks matched all **8,192 prefixes** against the original worker, including **111,869** melody trials of which **21,814** were interrupted. These runs cover seeds 0–4,095 twice with the player clock idle. The live frame is a separate check.

### Two ways to close the exchange

[Play the harpsichord example](#modulation). At **0:56** the stretto begins. At **1:00** the two upper parts start trading a figure again. At **1:04** a G major chord turns into G7, then resolves to C minor. The composer chose to give that cadence its own two units before writing any of the exchange.

```sh
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --closing-exchange --midi cadence.mid
```

The [controller](after_stretto.py) draws once. It can require the exchange to reach the tonic itself, or leave the ending open and call the [cadence routine](cadence.py) afterwards. When the sequence fails, the [fallback](relay.py) has room for three entrances in the first case and only two in the second.

| How the passage closes | Offline | With player startup |
|---|---:|---:|
| Exchange reaches the tonic | 1,991 | 1,971 |
| Six-unit fallback reaches the tonic | 76 | 76 |
| Exchange and ordinary cadence | 693 | 675 |
| Short fallback and ordinary cadence | 31 | 33 |
| Exchange and compressed cadence | 1,267 | 1,301 |
| Short fallback and compressed cadence | 38 | 40 |

**A note beyond the boundary.** In seed **0** the bass lands on C at the end of the stretto. Its winning voicing has already placed an E one tick beyond that C. It constrains the upper voice’s next trial even though the finished bass plays a different line. The winning voicing predicted an extra attack in **3,361** of the 8,192 comparisons and none in the rest. The [tests](../tests/test_closing_exchange.py) also cover seed **1714**, where copying a rhythm index out of the preceding phrase would change a missing index into a zero.

**What agrees with Opera?** The [Strings frame at unit 98](opera-closing-exchanges.json) matches the independent score and local C translation across **1,180 pitch positions**. The [ARM check](verify_audition.py) advances nine more random draws from the worker’s stopping point to match the frame, with all these pitches unchanged. The recording uses the independent score with a modern harpsichord sound.

Through `0x10154` the [offline](closing-exchange-validation.json) and [startup](closing-exchange-playback-validation.json) comparisons against the original worker matched **76,052 melody trials**, including **3,683 interruptions**. These totals cover the new passage for the same 4,096 seeds in each setting.

### When the short subject gets another turn

In seed **52127**, the cadence at unit 98 sounds like a good stopping place. Instead, the upper voice turns the subject upside down. An attempted answer fails. The composer spends two units preparing another try and later saves two units by shortening the link to the bass. The bass takes the inversion at unit 110.

```sh
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --third-exposition --midi third.mid
```

The [third exposition](third_exposition.py) is reserved for the four-unit subject in these runs. With a longer subject the controller skips straight ahead without spending a random draw. A delay adds two units to the passage only when the middle voice leads.

| Route | Units added | Offline | With player startup |
|---|---:|---:|---:|
| Longer subject | 0 | 2,559 | 2,559 |
| Upper voice, immediate answer and variations | 16 | 526 | 539 |
| Upper voice, delayed answer and link | 16 | 218 | 233 |
| Middle voice, immediate answer and exchange | 16 | 552 | 530 |
| Middle voice, delayed answer and exchange | 18 | 241 | 235 |

**One semitone can change the search.** In playback seed **973** the inverted theme drops 17 semitones. The original applies a scale adjustment to the borrowed line even though both keys are minor. Omitting the adjustment left the same bass notes in one trial but changed how many random numbers the search consumed. The [regression tests](../tests/test_third_exposition.py) check the state at that trial and at the end of the exposition.

The [offline](third-exposition-validation.json) and [startup](third-exposition-playback-validation.json) runs match the original through this decision for all 4,096 seeds in each setting, including **64,024 trial melodies** and **12,384 interrupted searches**. The [live Strings frame](opera-third-expositions.json) at unit 114 agrees with the independent score, local C translation and original ARM worker across **1,372 pitch positions**. This time the frame and worker also agree on the random state without advancing the stream.

### Six more units for the strings

The last attack of the third exposition is also the beginning of the next passage. In the Opera performance of seed **52127**, six more units bring the music to unit **120**. All four lines agree across the [live frame](opera-third-episodes.json), the original ARM routines, the translated C and the independent Python composer. Each line has 360 ticks and the attack at the next boundary. The frame's random state is eleven steps beyond the worker's state. We can count those steps without knowing which player actions consumed them.

```sh
python3 -S -m research.opening 52127 --home 3 --scoring strings --playback --third-episode --midi episode.mid
```

The [episode](third_exposition.py) uses the same set of musical procedures as earlier episodes. In seed **11** a chain of repeated figures ends in a cadence initially written at twice its final length. Seed **229** follows a different path. A discarded draft leaves four units of harmony to recover, and the middle voice supplies missing chords. The [tests](../tests/test_third_episode.py) also cover a relay between voices and an exchange.

Of the 4,096 seeds in each run, 1,537 reach this episode. Longer subjects skip both the third exposition and its episode. The [offline](third-episode-validation.json) and [player startup](third-episode-playback-validation.json) comparisons include **36,941 trial melodies**, including **3,246 interrupted searches**. An interrupted search is a normal event in the original. The model has to reproduce what the composer keeps when a trial fails.

### Which seed is playing?

Save a state in RetroArch during a performance and run `python3 -S -m research.now_playing path/to/game.state`. This [read-only tool](now_playing.py) reads the US program's records from Opera memory. It works locally with raw Opera states and RetroArch states, including RZIP compression. Keep the states private.

The composer works ahead. The record at `0x54890` may already describe the next piece. The handoff copies seven words into the player's record at `0x548ac`. In one snapshot, seed **41979** was playing while the composer held **26209**. The distinction matters even if all you want is the seed. Identifying a piece by ear or from a recording alone remains a different problem.

### How the opening rhythm arrives

A small [pattern generator](rhythm.py) makes repetition audible across a phrase. Imagine eight labels, 0 through 7. At `0x40184` the program draws a bit at each of seven internal nodes of a binary tree, redrawing the group until exactly three bits are set. Working from the bottom upward, each marked node copies one half of its block over the other. A coin flip chooses the direction. It rejects the result unless between two and six labels are odd. The same construction works with four or sixteen leaves, with half the leaf count minus one marked nodes and an allowed odd count between one quarter and three quarters of the leaves.

When called from `0x276d0`, an extra pass at `0x3ffc8` shifts the fourth consecutive identical index by one modulo eight. If all six comparisons two positions apart agree, it shifts the final pair by two. In triple meter it expands the pattern by repeating every second entry. The index selects a rhythm row. Other callers can use the raw copy pattern.

From the first key plan to the opening melody, the observed route consumes **211 more draws**. One chooses the entering voice. The first pattern takes 38 draws, a fresh rhythm bank takes 137, the next pattern takes 27, and the harmonic preferences take eight. The resulting random state is 4,242,312,996. The two index sequences are `4 5 4 5 4 5 4 5` and `2 3 2 3 5 5 7 7`. The first pattern comes from a different caller that skips the extra pass.

The second sequence picks row 2 with mask 15. For a long subject, `0x27ea0` changes 15 to 14, clearing the first subdivision. The pitch search at `0x27de0` tries the register center, one below, one above, two below and so on. Here the center is 40 and the required chord root is G, so the search lands on 43. The controller temporarily uses mask 5 for the following unit during this trial. Different forms and seeds can take different routes through these helpers.

### Choosing the next harmony

The harmonic search can keep several futures available until the melody needs them. In the opening window it reaches 14 endings in 104 visits. Grouping them by the first move gives five choices. C scores 16, D scores −24, E minor scores 20, A minor scores 0 and holding G scores −16. G belongs to C, E minor and G major. The largest of their scores, 20, becomes G's starting grade for the coming boundary. The eventual score can realize a different chord as the remaining voices are written.

1. **Build weights.** At `0x20f24`, draw eight values from 0, 8 and 16. Flag 256 replaces entries 4 and 5 with −999 and −16. Internal type 3 sets entry 2 to zero. The overwritten draws still advance the stream. For row `i` and column `j`, `0x211a0` starts at `i × (p[0] − 4) − trunc(j × (p[1] − 8) / 2)`. Add entry 4 for chord bit 16 and entry 5 for bit 64. With flag 256, a seventh other than relative code 71 gets −999. With flag 128 subtract 16 times a chord distance.
2. **Measure distance.** For each pitch class in only one of the two chords, look up and down one to five semitones for the nearest member of the other chord. Sum the first successful distances. The downward lookup can read the zero padding below the pitch-class table. Even for a minor destination table the source argument at `0x2138c` comes from the major row.
3. **Expand.** Express the preceding harmony relative to its local key, locate its row in the major or minor vocabulary and try up to eight successors in order. The program can also hold the previous chord before the last unit, charging `4 × (p[2] − 4)`. A metrical mask controls when change is permitted. Other gates include fixed notes, the availability of diminished and seventh chords, and whether the local tonic has been established. A closed cadence requires a dominant root followed by the tonic row in the home key.
4. **Score.** Skip weights below −900. Returning to the chord from two units ago costs 128. From the third step onward, compare three successive root motions, mapped to scale degrees in the current key. Matching the first motion adds `6 × p[7]`. Matching the immediately preceding motion adds `2 × p[6]`. The table lookup here also collapses observed negative differences to zero.
5. **Try other keys.** After the continuation in the current key, an established branch can test five potential destinations. The chord must have an allowed role as a pivot in that key. The changed-key path adds `4 × (p[3] − 4)` and clears the establishment flag. A pivot coded as zero deducts 100 from the running value used for subsequent destination attempts. Near the end the search restricts distance from home and requires the final key to match.
6. **Keep or prune.** A strictly better complete path replaces the incumbent, saving chords, keys and edge identifiers. It raises each running lower bound to at least the recorded prefix grade minus 32. Ordinary branches below that bound can stop early. A voicing callback bypasses this pruning, as do the first qualifying fixed-note searches of at most eight units while the completion count is at most 100. When a particular decision is in focus, the search also keeps the best grade and local key for each of the eight moves and the hold.

The [executable model](progression.py) makes the order of the tests explicit. The vocabulary rows, destination offsets and pivot lists remain inputs from the local pressing. In the first window the winning harmonic path is G–E minor–A minor. The opening move to E minor costs 8. The following move earns 28. Its net grade of 20 is the contribution used in the melody example above.

### Voicing and register

The voicing search considers how to realize a harmony in the individual parts. The same pitch class can be placed in several octaves, and the appropriate register depends on the voice and earlier material. The routine tries pitches in context, then scores the resulting local texture.

The [voicing model](voicing.py) advances a whole harmonic unit at a time. The first unit keeps prepared material. Later units use the preceding chord and local key to select the movement scale. A missing target chord ends that branch.

* **Directed motion.** For an instruction with absolute value below 98, start from the last positive pitch, move by the specified number of scale degrees and find the nearest chord tone. Search downward first on a tie. Each semitone of correction costs four times the distance weight. Each pitch-class doubling against an earlier sounding part costs four times the doubling weight. A second instruction can add another attack one tick later.
* **Free choice.** Code −99 permits a search when the slot is open or the entry descriptor permits replacement. Enumerate pitch classes 1 through 12, ending with C. Exclude pitch classes already present in the other parts, with an exception for the opening root. Code 99 clears a later attack unless preservation is enabled.
* **Register.** Subtract the part's offset from its register center. If the group matches the one two units back, add half the earlier deviation from the center, truncating toward zero. Raise a candidate by octaves until it is at least 12 and either reaches the target or exceeds 48. Sibling attempts reuse the working rows. If no free choice produces a branch, the search advances once with the prepared material.
* **Selection.** At a complete path add the weighted contour score if enabled. There are **three slots** at `0x541d0`, followed by the index of the weakest. Replace only on strict improvement. Recompute the weakest index by taking the first minimum. The retained alternatives can differ from the final working rows.

**Why a tie can count as C.** At `0x237f8` a rest (zero) bypasses the doubling test. A tie (−1) passes it. The program uses that signed value as a pitch-class index, reading a zero immediately before the lookup table. Consequently a prepared tie can incur a doubling penalty against C. Treating −1 modulo 12 as B instead missed 89 grades in the return to the tonic. In seed 99, C incurs 32 points of cost and the grade is −96. In seed 290, B is exempt and the grade is −224. The pitches agreed even before this correction, which is why comparing the internal grades matters.

For the first voicing call of fugue 42, take D–G–D in G major. Voice 1 starts at F♯ (42). A zero step leaves F♯, which moves one semitone to G (43) to fit G major. Moving down four scale degrees gives C (36). The nearest tone of D major is D (38). Corrections total three semitones at a weight of eight, so the starting grade of −17 becomes **−17 − 4 × 8 × 3 = −113**. The contour weight is zero here. The first slot wins and the second becomes the next replacement target.

### What counts as a good melodic contour, reconstructed

The contour scorer recognizes patterns of melodic motion rather than exact repetitions of pitches. It rewards certain repeated intervals and penalizes repeated degrees. During generation of the seed-42 fugue, the program called this scorer at `0x243a4` **25,668 times**.

To compare contours, it reads four lanes at unit boundaries from the starting index through the inclusive end. For a positive pitch, `0x24660` computes `octave, pc = divmod(pitch − keyRoot + 12, 12)` and returns `7 × octave + [0,0,1,2,2,3,3,4,5,5,6,6][pc]`. Other entries become zero. Only the root matters in this conversion, even in minor.

The scorer can track several melodic groups independently and gives voice zero twice the weight of the others. To specify the observations belonging to each group, the setup around `0x227bc–0x2286c` writes triples of voice, local unit offset and group into `0x54154`. A voice byte of −1 ends the list. There can be up to eight independent group histories.

1. Remember the first degree per group. Thereafter compute the difference from the last degree in that group. Every zero change loses three times the voice weight.
2. If there is no pending interval, store this change. Otherwise a mismatch or zero clears the pending interval. The mismatch itself is not kept as the start of another pair.
3. A matching nonzero interval of magnitude one or two earns `weight × (3 − magnitude)` unless bit zero of `0x524b4` requires ascending motion and the change is downward. A matching change remains pending, allowing a longer sequence to keep earning points.

For voice zero in C major, C–D–E–F has steps +1, +1, +1 in one group and earns 8 before weighting. C–C–C–C has three zero changes and loses 18. A chromatic shift within one mapped degree can also count as zero. See [contour](harmony.py) for a direct implementation.

### Note-level search

The [melody model](melody.py) follows one part from the first subdivision after a unit boundary through the next boundary, inclusive. An attack mask controls which ticks can sound. A held pitch can move the clock forward without a draw. A scored trial receives a random term even if it is later pruned. Reordering candidates would give those draws to different notes.

* Start with the previous attack and the elapsed time since it sounded. Enumerate semitones from low to high. The usual radius is an octave or the distance down three, four or five scale steps, depending on phase, rhythm and preferences. A fixed note can widen the range. The outer pitch limits are 6 and 66, normally tightened to 12 and 60.
* Test scale membership, chord role, the next boundary table, any required pitch and prescribed motion. Check the previous step and the time to the next attack. Repeated notes require permission from a separate set of gates. A short non-chord note can pass where a leap to a long one would fail.
* Penalize excessive register distance, leaps without contrary recovery, tritones and unresolved sevenths. A repeated motion can earn a bonus for matching the preceding step, the one two ticks earlier or the one a unit earlier. The reference passage can reward similar pitch and motion independently. These musical labels describe the effects of the arithmetic.
* Compare simultaneous voices. Track three masks for unisons, fifths and related intervals. Conflicts with the stored masks can cost 128 or 256 depending on phase. At a complete endpoint add the upcoming chord and register terms. Keep the winning pitches, signed steps and history together.

To prepare the search, the caller saves a window of the grid at `0x5462c`, prepares context via `0x28f0c` and calls `0x2b938` to grade the upcoming harmony. The entry at `0x286a0` calls `0x293e0`, which can recursively call itself at `0x297ec`, `0x29a70` and `0x2b5e8`. The loop below summarizes the main scoring path.

```text
build the local scratch window and next-chord scores
for each permitted continuation
    put the trial note into scratch and the score
    evaluate interval relationships and melodic conditions
    charge for undesirable crossings and equal pitches
    add a phase-dependent preference and a small random term
    if a complete option exists, prune sufficiently poor partial paths
    continue to the next tick or add endpoint and harmonic scores
    keep a strict improvement and copy the winning continuation
```

Keeping voices in their expected register order is a particularly strong preference in this search. The trial path around `0x2b0d0` ran 44,053 times for the worked fugue. A comparison loop at `0x2b340` considers the other voices: if register targets differ by more than four and trial pitches contradict the expected ordering, `0x2b494` subtracts 128. The equal-pitch check at `0x2b4c8` subtracts 16. Alongside these penalties, the code at `0x2b4d8–0x2b514` adds a phase-dependent and randomized term:

```text
draw(4) + 8 × (phaseWeight[phase] − 4 + word[0x54618]
               − 2 × otherCount × word[0x54620])
```

The small draw can change near ties, while the much larger crossing cost strongly discourages register inversion. The search also has a way to abandon unpromising partial continuations: at a nonzero phase, when the completion flag at `0x546a8` is set, it can prune a score **at least 200** below the phase best at `0x54684`. A better score updates the phase entry.

When a path reaches a leaf, the search adds the result of `0x2bcdc`. A conditional term at `0x2b760` subtracts four times preference 11. The branch at `0x2b76c` retains the incumbent on a tie.

The executable also contains a mechanism for ranking eight note-level alternatives. This separate note-ranking path is gated by `0x54574`. At `0x2c440` it initializes eight records of 40 bytes at `0x6925c` with two score words of −9,999 each. The insertion routine at `0x2c4a4` compares the sum of those words with the candidate sum and can insert ahead of a lower total. The synthetic comparison confirms that **equal totals keep their arrival order**. Once eight slots are filled, a higher-scoring arrival displaces the lowest. At `0x2c628` the display copy places the eight candidates two units apart starting at unit 32. None of the 2,176 movements in the reference corpus entered this path. It would be misleading to use these eight slots to explain how ordinary melody generation picks its winner.

### What the melodic preferences control

These are zero-based indices into the live 32-word array at `0x54584`. They differ from the eight harmonic weights at `0x5320c`. The formulas describe the relevant branches. They do not imply that each term fires for every note. Let *d* be the absolute step in scale degrees.

| Index | Effect in the reconstructed searches |
|---|---|
| 0, 1 | Charge `p[0] × d` for a close attack or `floor(p[1] × d / 2)` when more time has elapsed or motion starts from the unit's opening attack. |
| 2 | A leap of more than one degree across a unit boundary costs twice this weight. |
| 4, 5, 6 | Reward a signed step matching the preceding step, the one two ticks ago if the pitch differs, or the one a unit ago. These bonuses can accumulate. |
| 7 | A leap exactly undoing the preceding motion costs twice this weight if either adjacent duration is one tick. |
| 8 | Compare a reference passage. Matching the attack mask at that phase earns twice the weight and disagreement costs twice the weight. Closeness of pitch and motion also contributes. |
| 9 | For a longer note add half the product of this weight and the local scale-degree preference, truncated toward zero. |
| 10, 12 | Favor chord members inside the unit. Longer attacks use index 10, short ones use the square of index 12. Flags for sevenths and diminished chords alter the factors. A high index 12 can widen the search. |
| 11 | If a seventh fails to descend a step, charge four times this weight, or sixteen times across a change of movement key. An unresolved target at an endpoint can cost four times the weight. |
| 13 | Continuing in the same direction with a leap after a single step can cost twice this weight. A very close attack can be rejected outright. |
| 14 | Cleared by the next-harmony helper. Its broader musical purpose is unresolved. |
| 16, 17 | Reward matching a reference chord role and penalize doubling an occupied pitch class at the next boundary. |
| 29 | Penalize deviations from explicit motion instructions. For a prescribed leap, scale the error in degrees by eight times this weight. |
| 30 | On even phases, multiply the vertical interval grade by this weight. Double the charge when the phase is divisible by four. |

The isolated models do not assign definitive meanings to positions 3, 15, 18–28 or 31. A zero in a trace can also reflect a later override.

### Intervals between voices, reconstructed

When several voices sound together, the composer needs information about the intervals between them. The recovered helper summarizes those relationships in two ways: a single grade and separate masks identifying specific neighbors. This retains information about which voices form particular intervals even when they receive the same overall grade.

The routine at `0x2c204` reads up to eight scratch lines with stride 9 at `0x546b8`. For each sounding neighbor the usual calculation is `d = (trial − neighbor) mod 12`. The actual table index is `48 + trial − neighbor`. For trial 9 against 59 this reaches the zero-filled bytes before the table and sets the same-class bit. The model reproduces that observed edge case. It returns a grade and writes three masks at `0x55720`, `0x55724` and `0x55728`, with each bit identifying a voice. The first mask records matching pitch classes; the other two distinguish intervals of seven and five semitones by pitch order. A tritone sets both bits.

| d | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Grade at `0x55714` | 2 | 39 | 39 | 0 | 0 | 3 | 4 | 3 | 0 | 0 | 39 | 39 |

Grade 39 dominates. Otherwise take the minimum over neighbors. No sounding neighbors gives zero. For trial 60 against 48, 53, 54 and 57 the masks are 1, 6 and 4, and the grade is zero. The grade alone loses information that survives in the masks. Treating the table as a sum of pairwise penalties would give a different result.

### Next harmony, reconstructed

The note search can evaluate a continuation against the next chord as well as the current texture. In particular, the role played by the bass in the upcoming harmony affects its score. The table-building routine at `0x2b938` looks one harmonic unit ahead at `0x6010c`; an unresolved −1 can lead to `0x20ad0` for alternatives. It builds a 12-entry table at `0x54700`. Within that computation, `0x2c04c` evaluates the following individual contribution.

* Nonmembership returns −9,999. A member in a voice other than number 3 returns zero here. Voice 3 is treated as the bass.
* For a root subtract 48 if the chord equals the current key and the elapsed unit count differs from the span. Add 128 if bit 128 of the chord is set.
* For role 2 subtract 96 when the chord relative to the key encodes 36 or 3. For role 3 subtract 64 when the harmony changes from the preceding unit.
* For a root near the end, if the low four bits of `0x5460c` are zero, elapsed ≥ span − 1 and `0x525dc` is enabled, add 128 when the earlier entry equals 1 or elapsed equals span. Otherwise add 64 under that same gate.

One condition in this calculation illustrates why matching the original's arithmetic is not enough unless the memory accesses also match. The earlier-entry read at `0x2c1c4–0x2c1c8` uses `0x60aa0 + 16 × voice + 4 × (unit − 1)`, whereas initialization normally indexes this storage with the two dimensions reversed. Testing the conventional order produced a mismatch, 64 versus 128. The machine's actual addressing resolves it. Whether this was intended is unknown.

For a known harmony the builder grades all 12 pitch classes. A nonzero role matching the reference role receives preference 16. For an unresolved harmony the builder starts with the best available grade for each class, keeping the first winner on a tie. Calls to the individual contribution routine clear preference 14. If the boundary is fixed, its pitch class is set to 99 before applying the following deductions.

For each other part with a positive attack at that tick subtract twice preference 17 from its class. Subtract another 99 when the raw pitch-class lookup indexed by class minus movement key returns 11. Negative indices here read zero in the observed runs. `0x2bcdc` combines the resulting contribution, doubled for bass, with the terminal evaluation. [The table comparison](verify_tables.py) checks all 12 grades before the melody search uses them.

### Segment endpoints, reconstructed

As a passage approaches its endpoint, the program places increasing weight on some register and target-pitch deviations. The recovered terminal evaluator combines these terms with preferences about repeated notes and the ordering of voices. For the routine at `0x2bd78`, let `age = now − start` in ticks, `T = span × width`, `R[v]` the register target, and `p` the trial pitch. Division below is integer division for the tested nonnegative operands. Start at zero.

1. Apply a register term for bass, or when the restriction at `0x54610` is clear, or bit 3 of `0x54580` is set. Bass center is `R[3] + ((keyRoot + 7) mod 12) − floor(8 age / T)`. Other centers are `R[v] + span − floor(abs(age − 2 span)/2)`. Subtract `abs(p − center) × floor(4 age / T)`. Register distance matters more as the segment progresses.
2. When the pitch one unit earlier equals the trial, add 16 if the direction at `0x54568` is negative, else subtract 16.
3. For each other sounding part among the four main voices let `gap = R[other] − R[v]`. If `abs(gap) > 4` and `gap × (otherPitch − p) ≤ 0`, subtract 128. This includes equality.
4. If the explicit target at `0x524a8` is not −1, subtract `floor(32 × abs(p − target) / (T − age + 4))`. Far from the endpoint this allows more freedom. At the endpoint being one semitone away costs eight points.

For example, halfway through a span of four units at width four, a non-bass voice with register 40 has center 44. Pitch 42 loses four points. With target 45 it loses another eight. A repeat with negative direction restores 16. With no crossing the result is +4. One crossing changes it to −124. [harmony.py](harmony.py) implements these terms independently.

## 7. Completion and playback

All measured paths reached `0x129c0` via `0xfc00`. Finalization can reinforce the tonic, sustain an ending for additional ticks and clear subsequent material. The playback loop around `0x40e5c` treats a positive signed byte as an attack, −1 as continuation and zero as release. The ending check at `0x40f38` uses `(length + 2) × width`. In a voice lane the address for tick `t` is `0x5c2bc + 1840 × voice + t`. Ignore scratch entries beyond the playback window. Each attack lasts its initial tick plus the run of following −1 bytes.

The measured seed-42 fugue has 192 harmonic units, width 4, 22 section records, 55,991 draws since reset and 1,078 attacks. SHA-256 of all eight raw lanes including unused cells is `ab09b7023d65ddceb79d0a8f904a778447c24b622b030320aaa9cfb6c64e3da0`. This fingerprint supports exact regression comparisons of the raw grid, including cells outside the playback window. The published MIDI represents the active musical events after Partita's conversion; it does not preserve the complete internal grid.

Partita maps each harmonic unit to a quarter note at 24 pulses per quarter, adds 24 semitones to internal pitches, accents onsets at unit boundaries, reduces velocity by voice index, groups four units per displayed bar and rounds the ending up to a full bar. These are modern rendering choices. The labels in the roll are simplified readings of the key and chord lanes. The historical games have their own meters. SoundFont instrument programs, stereo audio, playback rate and visuals are local replacements. The original's live instrument scheduling, ornaments and display commentary have not been reconstructed.

## 8. Reproduction and limits

For the worked example and regression tests, run `python3 -m research.opening` and `python3 -m unittest tests.test_searches tests.test_subject` from the repository root. They require no disc or ARM emulator.

After the [local setup](../README.md), run from the repository root with `DISC` pointing to the owned BIN or ZIP. The following comparisons use the recognized pressing. They never write back to it.

```sh
.venv/bin/python -m research.inspect_arm "$DISC" 0x4adf0 0x48
.venv/bin/python -m research.check "$DISC" --seeds 2048
.venv/bin/python -m research.verify_choices "$DISC"
.venv/bin/python -m research.verify_harmony "$DISC"
.venv/bin/python -m research.verify_forms
.venv/bin/python -m research.verify_rhythm
.venv/bin/python -m research.verify_opening
.venv/bin/python -m research.verify_subject --count 65536 --jobs 4
.venv/bin/python -m research.verify_review --count 4096 --jobs 4
.venv/bin/python -m research.verify_progression 2
.venv/bin/python -m research.verify_voicing 2
.venv/bin/python -m research.verify_melody 2
.venv/bin/python -m research.verify_tables 2
.venv/bin/python -m research.substitute --seed 42 --rebuild-weights 2
.venv/bin/python -m research.sweep --full --jobs 4
.venv/bin/python -m research.profile 2 --seed 42
.venv/bin/python -m research.original 42 2 > local/fugue42.json
```

The last command returns a rendered score plus the raw key and harmony sequences, section words, counters, lengths and grid fingerprint. Its optional third argument is an encoded tonic. `profile` counts visits without changing the grid fingerprint for the worked example. It adds tracing overhead. `inspect_arm` displays a requested range locally and can also display embedded data as instructions. Follow control flow before interpreting a literal pool.

| Test | Observed coverage | What it establishes |
|---|---|---|
| [check.py](check.py) | Seeds 0–2,047 | Type 7 width, length parameter, mask, 32 preferences, eight rhythm rows, four keys and state at `0xfce4`. Separate key walks with 4–9 slots and secondary stream draws. |
| [verify_choices.py](verify_choices.py) | 7 programs × 256 seeds | Selected form, instrument and home key. Includes previous-form rejection inputs and positions across the 48-piece counter. |
| [verify_harmony.py](verify_harmony.py) | 17,280 diatonic steps, 1,024 chord distances, 4,608 roles, 1,024 vertical comparisons, 1,024 terminal cases, 2,048 next-harmony cases, 1,024 contours | Local numerical agreement, including the masks. Contexts for the last four groups are synthetic and reproducible. |
| [verify_forms.py](verify_forms.py) | All 16 menu selections at seed 42 | Regression counts and the fugue fingerprint on the isolated executable. This is a consistency check of the worker, not independent verification against hardware. |
| [verify_rhythm.py](verify_rhythm.py) | 768 copy patterns, 256 meter adjustments, 768 banks, 176 entrance masks and 384 pitches | Pattern contents and stream position, with synthetic inputs. |
| [verify_opening.py](verify_opening.py) | Seed 42, first fugue window | Every trial and completed continuation in order, the 12 boundary grades, initial and final generator states and the returned score. |
| [verify_subject.py](verify_subject.py) | [All 65,536 seeds](subject-validation.json), explicit Fugue, default home | Predicted from seed before emulation. Across 223,008 windows the checked inputs, scores and outgoing random states matched. The 65,360 completed phrases matched in pitches, rhythms, chords and marks. The other 176 attempts matched on failure. |
| [verify_review.py](verify_review.py) | [Seeds 0–4,095](review-validation.json), explicit Fugue, default home | Generated all 45,811 attempts before their ARM comparisons. The stream state and retry decision matched on every attempt. All 4,096 accepted lines matched. Of the attempts, 20,312 were four units, 10,636 six and 14,863 eight. For the 215 failed final searches, the independent generator checks failure and stream state. The separate reviewer checks the penalty from the original buffers. |
| [verify_entries.py](verify_entries.py) | [Seeds 0–4,095](entry-validation.json), explicit Fugue | Both voices and the random stream matched through the first answer, including rejected imitations and interrupted fills. |
| [verify_transition.py](verify_transition.py) | [Seeds 0–4,095](transition-validation.json), explicit Fugue | All three routes back to the home key matched through the boundary before the bass entry. |
| [verify_bass.py](verify_bass.py) | [Seeds 0–4,095](bass-validation.json), explicit Fugue | Three-voice entry, intermediate variation, earlier pitch revisions and stream state matched. |
| [verify_sequence.py](verify_sequence.py) | [Seeds 0–4,095](sequence-validation.json), explicit Fugue | The first modulation, including the six-unit fallback, every trial line and the full opening grid matched. |
| [verify_restatement.py](verify_restatement.py) | [Seeds 0–4,095](restatement-validation.json), explicit Fugue | The subject in the new key, a fresh bass, the adapted middle voice and the full opening grid matched. |
| [verify_development.py](verify_development.py) | [Offline](development-validation.json) and [player startup](development-playback-validation.json), seeds 0–4,095 | All six routes matched through the episode after the transposed return, including changes to earlier bars. |
| [Connection](verify_development.py) | [Offline](connection-validation.json) and [player startup](connection-playback-validation.json), seeds 0–4,095 | Trial lines, rankings, completed grid and shared endpoint through the connection to the next entry. |
| [Middle entry](verify_development.py) | [Offline](middle-validation.json) and [player startup](middle-playback-validation.json), seeds 0–4,095 | Transferred subject, new bass, completed pitches and stream state through the second statement in the local key. |
| [Episode after the middle entry](verify_development.py) | [Offline](continuation-validation.json) and [player startup](continuation-playback-validation.json), seeds 0–4,095 | All six routes and the complete opening through `0xfefc` matched. Five more [frame comparisons](verify_timing.py) include a second timing test in D major. |
| [Cadence](verify_development.py) | [Offline](cadence-validation.json) and [player startup](cadence-playback-validation.json), seeds 0–4,095 | Score through `0xff5c`, local harmonies and outgoing random state. |
| [Second exposition](reprise.py) | [Offline](reprise-validation.json) and [player startup](reprise-playback-validation.json), seeds 0–4,095 | The first statement, including inversion, and the [start of the next answer in Opera](opera-reprises.json). |
| [Second answer](response.py) | [Offline](response-validation.json) and [player startup](response-playback-validation.json), seeds 0–4,095 | Direct imitation, rejected attempts, bridges and [two answers in Opera](opera-responses.json). |
| [Return to the local tonic](resolution.py) | [Offline](resolution-validation.json) and [player startup](resolution-playback-validation.json), seeds 0–4,095 | Three routes and [two matching Opera states](opera-resolutions.json) at unit 70. |
| [Bass in the second exposition](bass_return.py) | [Offline](bass-return-validation.json) and [player startup](bass-return-playback-validation.json), seeds 0–4,095 | 24,422 trials and the [Opera boundary at unit 74](opera-bass-returns.json) |
| [Episode after the second exposition](development.py) | [Offline](modulation-validation.json) and [player startup](modulation-playback-validation.json), seeds 0–4,095 | Six routes, including recovery from an empty search. [Opera at unit 84](opera-modulations.json) agrees through the shared attack. |
| [Connection to the next tonic](connection.py) | [Offline](arrival-validation.json) and [player startup](arrival-playback-validation.json), seeds 0–4,095 | Matched all four routes, including 3,398 immediate arrivals with no extra draws. |
| [Overlapping entries](stretto.py) | [Offline](stretto-validation.json) and [player startup](stretto-playback-validation.json), seeds 0–4,095 | Matched all 111,869 melody trials. The [Strings performance](opera-strettos.json) also agrees through unit 90. |
| [Exchange after the stretto](after_stretto.py) | [Offline](closing-exchange-validation.json) and [player startup](closing-exchange-playback-validation.json), seeds 0–4,095 | Matched all six routes and the [Strings frame](opera-closing-exchanges.json) through unit 98. |
| [Third exposition](third_exposition.py) | [Offline](third-exposition-validation.json) and [player startup](third-exposition-playback-validation.json), seeds 0–4,095 | Matched the four additional routes, the skipped passage and the [live Strings score](opera-third-expositions.json) through unit 114. |
| [Episode after the third exposition](third_exposition.py) | [Offline](third-episode-validation.json) and [player startup](third-episode-playback-validation.json), seeds 0–4,095 | Matched seven paths and the skipped episode. The [live Strings score](opera-third-episodes.json) agrees through unit 120. |
| [Instrument comparison](verify_audition.py) | [Four seeds × twelve settings](scoring-validation.json) and [two Opera performances](opera-cadences.json) | The upper line depends on the instrument. The live examples match through unit 58. |
| [Playback timing](verify_timing.py) | [Six Opera performances](opera-openings.json) | Four agree with the idle clock. Two require an early stop. The next ARM call accounts for the shared note in all six. |
| [Player startup](performance.py) | [4,096 seeds](playback-validation.json) with the ARM draw loop and [six concert openings](opera-openings.json) in Opera | All seventeen choices and the four pitch rows matched through the first transposed return. |
| [verify_progression.py](verify_progression.py) | All 16 selections at seeds 1 and 42, first movements | Chords, keys, grades, bounds, winning paths and the order of handoffs to voicing. |
| [verify_tables.py](verify_tables.py) | Seed-42 fugue | 305 sets of harmonic preferences, 28,365 transition weights, 103 reductions to pitch classes and 737 boundary tables. |
| [verify_voicing.py](verify_voicing.py) | 21,018 calls in fugues 42, 99 and 290 | The working rows, three scores, replacement index and stored rows for improved slots. |
| [verify_melody.py](verify_melody.py) | 1,310 calls in the seed-42 fugue | Returned scores, generator state, phase maxima and successful pitch, step and history outputs. |

### Who directs the searches?

**The new Python [movement controller](controller.py) can direct an entire fugue.** For seed 42, the test blocks the original director at `0xfc74`, its coda at `0x10794` and the route planner at `0x159dc`. Python chooses the keys, requests the musical passages, constructs section records, schedules the voices and performs the three recursive searches. The resulting score agrees with an unmodified run through all 192 units, 1,078 attacks and 55,991 draws.

The [verification backend](verify_controller.py) still calls original passage routines. They supply musical details such as the material for an episode and the voices in the final stretto. This experiment lets us check a complete movement while progressively replacing those routines. The independent [standalone composer](performance.py) runs without the backend and currently ends earlier.

| Seed 42 at unit | Decision | Result |
|---:|---|---|
| 132 | Draw 0 of 2 | Write the shorter exchange and add a separate cadence. |
| 142 | The subject lasts eight units | Skip the optional third exposition and return to the home key. |
| 150 | Raise the upper register temporarily | Overlap the entries for eight units and restore the register. |
| 158 | Draw 0 of 3 | Write two short sections. The other two outcomes use a dominant pedal. |
| 172 | Draw 5 of 6 | Use the extended coda. At unit 192 the piece ends. |

A concrete error surfaced at unit 182. The program halves one scoring weight, restores its scale after the first two-unit phrase, then doubles it again. Missing the first doubling preserved the section boundaries but left the search using 2 instead of 4. The first reconstruction consumed 97 extra random draws. The [regression test](../tests/test_controller.py) checks the weight at each phrase.

**Who writes first?** The [section scheduler](section.py) has four passes. First it places themes. Then it brings back lines from earlier sections and handles voices carrying the extra lead flag. Finally it fills the remaining parts in descending voice order. For example, the second section after unit 158 contains instruction −1040 for the middle voice. Its magnitude is `0x410`. The low digit selects voice 0, the next digit reaches back one section and the remaining flag requests the borrowing operation. Instruction −1 leaves a voice alone.

The [combined test](controller_sweep.py) matched **36 of 36 comparisons**, covering 627 constructed sections and 33,629 attacks. It runs all 16 selections at seed 42 and standalone fugues at seeds 0–19. Fugue direction is replaced for the standalone selection and the fugue in the paired selection. The section scheduler and searches are replaced wherever reached. The standalone Prelude and Chorale at seed 42 bypass this scheduler. See the [per-selection counts and score fingerprint](controller-validation.json).

```sh
.venv/bin/python -m research.substitute --controller --sections --rebuild-weights --seed 42 2
.venv/bin/python -m research.controller_sweep --jobs 4
```

### Replacing the searches during composition

Replaying one call at a time can hide a mistake if the next call starts with the original answer. [The substitution experiment](substitute.py) instead feeds the Python decisions back to the original controller. It intercepts all three entry calls and raises an error if the original recursive routines execute. It also replaces the reduction of harmonic candidates to 12 pitch classes and the scoring of the upcoming boundary.

A second run uses the ordinary isolated ARM worker. We compare the complete decoded scores and the trace records, including chord and key sequences, section descriptors, random draw counts and a SHA-256 digest over all 14,720 bytes of the eight voice lanes. This includes workspace outside the audible passage. The comparison covers musical data before audio synthesis.

**2,048 of 2,048 comparisons matched.** [The full sweep](sweep.py) ran all 16 menu selections at each of 128 seeds (0–126 and 65,535). The paired selection generates two movements, for a total of 2,176 movement runs per side. Some menu choices share material, and some forms skip one or more searches. The [machine-readable results](validation.json) record coverage and an aggregate fingerprint. Each count represents a seed and menu selection. Two selections can produce the same music.

| Search | Comparisons reaching it | Visits, including recursion | Completed candidates |
|---|---:|---:|---:|
| Chord progression | 2,048 | 77,776,170 | 6,732,403 |
| Voicing | 1,883 | 130,104,541 | 29,672,664 |
| Melody | 1,901 | 33,514,212 | 24,740,299 |

The combined fingerprint covers a line for each comparison, in ascending seed and menu order. Each line contains the seed, menu number and one grid digest per movement, separated by spaces and terminated by a newline. The script computes the fingerprint only after each comparison succeeds. A failed run cannot produce a successful summary.

A further experiment with `--rebuild-weights` also replaced the draws of harmonic preferences and computation of the transition weights. It matched all 16 selections for seeds 0, 42, 93 and 65,535. This test exposed an unexpected dependency. In the seed-0 Allegro, the ARM instruction at `0x28840` reads a stack word that contains `0x4ad94`, the return address from a much earlier random draw. The next instructions write it into the rhythm workspace at `0x60da0`. Replacing those draws without preserving the stack contents changed the score. Reproducing the two call frames restored the original 806 attacks and grid digest. This is an observation in the isolated worker. A console run with different stack contents could behave differently.

### What remains to be reconstructed

**The native C translation generates full scores in the tested offline setting.** It retains the original controller logic and initialized tables. The [Python director](#who-directs-the-searches) also reaches the end using original passage routines. The standalone Python reconstruction covers the searches, the explicit fugue opening and its retry loop for four-, six- and eight-unit subjects. It continues through the first answering pair, the return to the home key, the third entry, the first modulation, the return of the subject in the new key, the following episode, the connection, the new entry in the middle voice, the following episode, its cadence, the second exposition, the stretto at the next tonic, the exchange that follows and the optional third exposition with its episode. The reduced harmonic vocabulary has only been tested in this opening context. The KDE and Android players retain their existing engines.

Next, trace the bridge and the return to the home key. For seed 42 the independent offline score has reached unit 142 of 192. Comparing those four lanes with the **finished** reference, [all 2,276 positions match](../tests/test_third_episode.py), including 797 of the piece’s 1,078 attacks. That leaves 281 attacks in this example. The remaining passages and final edits still need to be reconstructed. The six Opera openings also show why a faithful live performance needs a timing model. Outstanding questions include dance rejection, uncommon instruction codes and preference branches, what enables the eight-entry ranking path, multi-movement sequencing and composition during playback. Independent console or full-system measurements are still needed for timed events, instrument feedback and performance details. Agreement with this worker cannot establish equivalence across all seeds, settings or hardware.
