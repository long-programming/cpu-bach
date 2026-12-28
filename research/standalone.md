# Standalone C.P.U. Bach composition engine

The locally generated `composer.c` is a complete C11 translation unit for the offline composer. The [build instructions](../README.md#standalone-classic-edition) explain how to create it from a recognized US disc. Compile it directly. No disc, table file, Python interpreter, emulator or build generator is required to compile or run it.

```sh
cc -std=c11 -O2 composer.c -o compose
./compose 42 7 -1 > workspace.bin
```

The arguments are a decimal seed from 0 through 65535, a menu selection from 0 through 15, and a home key. Use `-1` for automatic selection. Major roots use 0 through 11 and minor roots use 32 through 43. The output is a 135,168-byte binary workspace with the same layout as the previous C edition. It starts at address `0x52000`. A word at address `a` begins at file offset `a - 0x52000` in big-endian order. The CLI returns one movement. Playback and sound generation are outside this program.

Run `python3 check_standalone.py --jobs 4` in the unpacked package to reproduce the 408-movement fingerprint with a local C compiler. The optional checker uses only the Python standard library. It copies just the C file into a new directory, builds it and runs the binary with no data files. It compares the resulting workspace digest to the recorded ARM substitution run. The checker does not run ARM again.

## How the tables work

The old loader copied a 40,644-byte initialized region into the shared workspace. The new initializer starts with zeroed memory and sets 745 nonzero bytes using arithmetic, named harmonic rules, small typed arrays and numeric defaults. It does not embed or decompress the original memory image. All 167 existing composition functions are unchanged.

| Builder | Recovered structure |
|---|---|
| `build_scale_tables` | Derives three minor scales from the major scale. Generates four membership masks, signed key signatures, interval grades, bit selectors and alternating pitch offsets. |
| `build_route_tables` | Encodes major/minor substitutions, proposals, pivots, chord vocabularies and mode-specific expansions. Repeated proposals change selection probabilities. |
| `build_harmonic_graphs` | Builds two ordered 17-row transition graphs. Each 40-byte row has a source, class and eight possible successor slots. A value of -1 terminates the list. Zero is a valid tonic. |
| `build_voice_tables` | Encodes five prelude patterns as three lanes of eight selectors, along with signed search biases and rhythmic weights. A selector of 15 requests a descending scale step. |
| `initialize_composition_defaults` | Establishes sentinels, width, period, search preferences and other defaults before the seed and menu settings are applied. |

The relative chord labels use C as a reading aid. The low nibble is a transposable root. Minor thirds, diminished fifths, sevenths and the fourth/sixth combination use independent flags. The ordering of candidate lists is significant to the search. The circle-of-fifths computation uses `(7 * root + 5) % 12 - 5`, which resolves the tritone to six sharps. The interval grades are symmetric under inversion. Some weights and discrete choices were recovered as empirical constants.

## Verification

* **Original ARM state** — The US executable ran with its original initialized data for 24 seeds and all 16 choices. All 408 movements matched on composition state. The extra movement per seed uses choice 2 with the home key carried from choice 0.
* **Reconstructed ARM state** — The same ARM code ran with the C initializer's data replacing the original writable region before initialization. The entire 134,408-byte comparison range matched C on the same 408 movements. This second pass has no byte exclusions.
* **Regression and access trace** — An instrumented build observed every load and store into the initialized region after startup. It agreed with the ordinary executable on 2,176 movements. The pitch-grid digest matched the archived ARM corpus. The previous native worker agreed under the original-state comparison below.

The original-state check fixes the differing byte positions from the two startup states before running any cases. At all other positions the compared workspaces must be identical. Each of the 20,913 omitted nonzero bytes must retain its original value on ARM and stay zero in C. Across the regression trace, the composer accessed 4,847 initialized bytes. It read 1,779 of them before their first write on at least one run. No omitted byte was ever read or written in that trace. Output consumers should use the composition fields, as discarded bytes in the old raw image no longer carry their original contents.

Both ARM passes use the existing offline service stubs and normalize the selected form field at the first movement boundary. The two passes cover the same inputs. Neither exhaustive behavior over all seeds nor live playback was tested. Keep the generated source private.

## Project reproducibility

Use the [disc setup](../README.md#enable-the-original-3do-composer) and the pinned Python environment in the development checkout. The assembly step takes the locally generated `local/clean/composer.c` from the [C11 edition](clean.md). The original disc remains a reference for rerunning the ARM tests or regenerating the earlier decompilation.

```sh
python3 -m research.decompile
python3 -m research.clean_c
python3 -m research.standalone
.venv/bin/python -m research.verify_standalone --jobs 4
.venv/bin/python -m research.verify_standalone --substitute --jobs 4
.venv/bin/python -m research.verify_access --jobs 4
python3 research/check_standalone.py local/standalone --jobs 4
python3 -m unittest tests.test_standalone
```

The earlier edition and its evidence stay in `local/clean`. The new source, executable and fresh reports go in `local/standalone`. The three JSON reports record source and result fingerprints. The archived tests in the repository can validate the table builder and reports without the disc.
