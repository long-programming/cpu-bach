# How C.P.U. Bach composes

**An executable study of the US 3DO release** · Partita · December 2026

C.P.U. Bach makes several different kinds of decision. A concert is a weighted lottery over forms and orchestration. A composition starts with a seed, rhythmic parameters, preferences and a home key. A form-specific routine plans departures from home, writes material into a common score and calls helpers that can try many alternative pitches. A separate player interprets the result. Some forms skip expensive searches entirely.

For a concrete example, select **C.P.U. Bach · 3DO → Fugue → seed 42** with an explicit form. The first large-scale plan is G major → B minor → D major → G major. The first eight harmonic units already contain G, C, D and D7. The first unit in D major arrives *before* the planned B minor region. The four-key plan is a set of destinations. The intervening music has its own local keys, chords and voice assignments. The finished score has **1,078 note attacks**. During composition the program entered one recursive voicing routine **236,964 times**. A seed-42 plain chorale uses that routine **zero times**.

## How to read the evidence

* **Measured** means that a run of the supplied executable produced the value inside the isolated ARM harness. A count at an instruction is a visit count, including recursion and abandoned candidates.
* **Reconstructed** means there is independent Python code expressing the arithmetic and a comparison against the ARM result. See [planner.py](../partita/planner.py), [concert.py](../partita/concert.py), [harmony.py](harmony.py) and the tests below.
* **Interpreted** describes the musical function inferred from reads, writes and callers. Names like “unit”, “register target” and “phase” are ours. A word's musical meaning can depend on the caller.
* **Design context** comes from [Meier and Briggs, US5496962A](https://patents.google.com/patent/US5496962A/en). Their distinction between constraints and graded musical preferences helps explain why the binary has both membership tests and additive scores. We use the binary for all exact constants and experiments. See [historical sources and related work](sources.md).

This is a reproducible account of the observed paths. A complete independent port still needs every form-specific generator, all branch scoring terms, live scheduling and a transcription of the performance engine. The local 3DO mode runs those original composition routines directly. **Studio variations** uses the reconstructed planner with independently written arrangements.

## 1. Locating the program

Offsets are hexadecimal, relative to the start of `launchme` mapped at zero. Words are big-endian. The tested single-track MODE1/2352 image has 2,048 payload bytes beginning 16 bytes into each sector. The first copy of the root directory starts at logical block `0x12bfb`. [check.py](check.py) reads its block number at label byte 100. A directory record has byte length of file at +16, name at +32, last copy index at +64 and first block at +68. Advance by `72 + 4 × last_copy_index`. [3dt filesystem notes](https://github.com/trapexit/3dt/blob/master/docs/filesystem.md) describe the wider format.

| Object | Location | SHA-256 |
|---|---|---|
| Raw BIN, uncompressed | Whole track | `3595dfbe3dcfc5da2be0e36e5090b547612e17b91bb8fabde871d8f73e99bf16` |
| `launchme` | Block `0x1973d`, `0x6645c` bytes | `58234ff010c7793e93e09d7fde90ea1e2e19a97e1972f40c54f4cc1ecb621b6b` |
| `cpubach.dta` | Block `0x12bfa`, 1,517 bytes | `b8a71422a689897ddf04226033d98ad360efd1e250fcfc73a584fcba1527c895` |

The ARM image has `0x522f8` read-only bytes and `0x9ec4` initialized writable bytes. Copy their sum, `0x5c1bc`, into zero-initialized memory. Treating the remainder of the file as initial variables would corrupt the workspace. [original.py](original.py) checks the executable hash, maps 1 MiB, sets a private stack, initializes music at `0x26a54`, clears the workspace via `0x26aa8` and enters the visible form switch at `0x31828`. It stops at the composition entry `0xf54c`, supplies the chosen piece seed and optional home key, and runs through finalization to `0xfc14`. A timeout, unexpected stop, abort flag or invalid dimensions fails the probe.

The harness keeps playback idle and returns immediately from preferences `0x31c4c`, diagnostics `0x51738`, player start `0x40470`, instrument setup `0x32238`, audio services `0x3529c` and a dance title string operation `0x51d78`. All such changes occur in temporary memory. No OS calls or device interfaces are provided to the guest. This removes the live player's timing feedback, an important qualification for every measurement.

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

The independent [diatonic function](harmony.py) reaches the same answers using direct indexing. For a nonzero displacement, divide pitch minus root by 12 to get octave and pitch class. Map the pitch class through `[0,0,1,2,2,3,3,4,5,5,6,6]`. Add the signed step count, then use quotient and remainder on division by seven to compute the octave shift and the index in the selected scale. For instance C♯ in C major maps to degree zero. A step up yields D, a step down yields the B below, and a zero step keeps C♯. We checked 12 roots × 12 starting pitch classes × 15 displacements from −7 through +7 × four scales against the original.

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

## 6. Two recursive searches

A candidate can fit the current chord yet still make a poor melodic continuation. For example, the recovered contour scorer gives the voice-zero sequence C–D–E–F in C major a score of +8 before scaling, but assigns C–C–C–C a score of −18. The two recursive searches described below combine musical preferences with harmonic membership, register and other considerations; the contour score alone does not determine the winning notes.

### Voicing and register

The voicing search considers how to realize a harmony in the individual parts. The same pitch class can be placed in several octaves, and the appropriate register depends on the voice and earlier material. The routine tries pitches in context, then scores the resulting local texture.

The caller at `0x23460` enters `0x234fc` with a location, starting depth zero, a budget derived using integer division and an initial flag. The search reads harmony at `0x6010c` and the local key at `0x5fea4`. It can call the diatonic step and chord membership helpers, read other positions in a voice, and classify a candidate via `0x36e34`. When lifting a pitch class by octaves, the code at `0x23c40–0x23cb8` uses a register target and part of an earlier pitch deviation. It writes a trial byte into a voice lane at `0x23cd0`, then recurses with depth +1 at `0x23ce4`; a separate path can advance at `0x23d14`.

Harmonic membership and register constrain the texture, while the contour scorer adds a melodic preference. The evaluation path calls `0x243a4` and compares with a running value at `0x541d0`. The caller multiplies the contour score by the weight at `0x540d8` and adds it to the candidate score. A strict improvement at `0x235b8` leads to a save via `0x37ccc`.

### What counts as a good melodic contour, reconstructed

The contour scorer recognizes patterns of melodic motion rather than exact repetitions of pitches. It rewards certain repeated intervals and penalizes repeated degrees. During generation of the seed-42 fugue, the program called this scorer at `0x243a4` **25,668 times**.

To compare contours, it reads four lanes at unit boundaries from the starting index through the inclusive end. For a positive pitch, `0x24660` computes `octave, pc = divmod(pitch − keyRoot + 12, 12)` and returns `7 × octave + [0,0,1,2,2,3,3,4,5,5,6,6][pc]`. Other entries become zero. Only the root matters in this conversion, even in minor.

The scorer can track several melodic groups independently and gives voice zero twice the weight of the others. To specify the observations belonging to each group, the setup around `0x227bc–0x2286c` writes triples of voice, local unit offset and group into `0x54154`. A voice byte of −1 ends the list. There can be up to eight independent group histories.

1. Remember the first degree per group. Thereafter compute the difference from the last degree in that group. Every zero change loses three times the voice weight.
2. If there is no pending interval, store this change. Otherwise a mismatch or zero clears the pending interval. The mismatch itself is not kept as the start of another pair.
3. A matching nonzero interval of magnitude one or two earns `weight × (3 − magnitude)` unless bit zero of `0x524b4` requires ascending motion and the change is downward. A matching change remains pending, allowing a longer sequence to keep earning points.

In the opening example, C–D–E–F has steps +1, +1, +1 in one group, whereas C–C–C–C has three zero changes. A chromatic shift within one mapped degree can also count as zero. See [contour](harmony.py) for a direct implementation.

### Note-level search

The second search considers a note-level continuation in the context of the surrounding voices and upcoming harmony. It explores alternatives, evaluates partial paths and keeps an improved continuation. In contrast to a purely local chord-membership test, this procedure can take account of how the passage develops over time.

To prepare the search, the caller saves a window of the grid at `0x5462c`, prepares context via `0x28f0c` and calls `0x2b938` to grade the upcoming harmony. The entry at `0x286a0` calls `0x293e0`, which can recursively call itself at `0x297ec`, `0x29a70` and `0x2b5e8`. The following summarizes one scoring path; it omits other candidate construction and special-case branches.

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

The executable also contains a mechanism for retaining multiple ranked alternatives, rather than just a single incumbent. This path is gated by `0x54574`. At `0x2c440` it initializes eight records of 40 bytes at `0x6925c` with two score words of −9,999 each. The insertion routine at `0x2c4a4` compares the sum of those words with the candidate sum and can insert ahead of a lower total. **No measured seed-42 form entered the ranked insertion path.** The presence of this code does not establish that ordinary playback always uses a top-eight search.

### Intervals between voices, reconstructed

When several voices sound together, the composer needs information about the intervals between them. The recovered helper summarizes those relationships in two ways: a single grade and separate masks identifying specific neighbors. This retains information about which voices form particular intervals even when they receive the same overall grade.

The routine at `0x2c204` reads up to eight scratch lines with stride 9 at `0x546b8`. For each sounding neighbor compute `d = (trial − neighbor) mod 12`. It returns a grade and writes three masks at `0x55720`, `0x55724` and `0x55728`, with each bit identifying a voice. The first mask records matching pitch classes; the other two distinguish intervals of seven and five semitones by pitch order. A tritone sets both bits.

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

Other parts of the table builder account for occupied pitch classes, including a twice-weighted deduction around `0x2bc98`. `0x2bcdc` combines the table contribution, doubled for bass, with the terminal evaluation. The test of the individual contribution does not cover the entire table builder.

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

After the [local setup](../README.md), run from the repository root with `DISC` pointing to the owned BIN or ZIP. The following comparisons use the recognized pressing. They never write back to it.

```sh
.venv/bin/python -m research.inspect_arm "$DISC" 0x4adf0 0x48
.venv/bin/python -m research.check "$DISC" --seeds 2048
.venv/bin/python -m research.verify_choices "$DISC"
.venv/bin/python -m research.verify_harmony "$DISC"
.venv/bin/python -m research.verify_forms
.venv/bin/python -m research.profile 2 --seed 42
.venv/bin/python -m research.original 42 2 > local/fugue42.json
```

The last command returns a rendered score plus the raw key and harmony sequences, section words, counters, lengths and grid fingerprint. Its optional third argument is an encoded tonic. `profile` counts visits without changing the grid fingerprint for the worked example. It adds tracing overhead. `inspect_arm` displays a requested range locally and can also display embedded data as instructions. Follow control flow before interpreting a literal pool.

| Test | Observed coverage | What it establishes |
|---|---|---|
| [check.py](check.py) | Seeds 0–2,047 | Type 7 width, length parameter, mask, 32 preferences, eight rhythm rows, four keys and state at `0xfce4`. Separate key walks with 4–9 slots and secondary stream draws. |
| [verify_choices.py](verify_choices.py) | 7 programs × 256 seeds | Selected form, instrument and home key. Includes previous-form rejection inputs and positions across the 48-piece counter. |
| [verify_harmony.py](verify_harmony.py) | 8,640 diatonic steps, 4,608 roles, 1,024 vertical comparisons, 1,024 terminal cases, 2,048 next-harmony cases, 1,024 contours | Local numerical agreement, including the masks. Contexts for the last four groups are synthetic and reproducible. |
| [verify_forms.py](verify_forms.py) | All 16 menu selections at seed 42 | Regression counts and the fugue fingerprint on the isolated executable. This is a consistency check of the worker, not independent verification against hardware. |

**Still open.** Translate the remaining candidate enumerators and scoring branches, especially the generation of admissible pitch sets before contour scoring. Identify the remaining voice instruction codes, dance rejection conditions and all 32 preference meanings. Trace the original multi-movement controller beyond one generation call. Compare timed note events against the running console or a full-system emulator with the same saved parameters. Instrument-dependent composition, timing feedback and exceptional seeds are the main reasons an isolated run could differ. The present results support the specific reconstructions above and do not prove identical behavior for every piece.
