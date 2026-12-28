# C.P.U. Bach offline engine in C11

> See [the standalone edition](standalone.md) for the current build without a disc or table file. This page documents its predecessor.

All 128 remaining entries now use ordinary C parameters, calls, loops and conditionals. The same interface covers the 39 previously rewritten helpers. The build contains 167 named, annotated functions. Open `index.html` to search the C, follow callers, filter the 128 rewrites and inspect the two direct ARM comparisons for each function. The generated files live in `local/clean/` in a project checkout.

## Reading the code

Start at `select_form_settings` and `dispatch_piece_composition`. Follow a form to `realize_section_record`, then look for `search_harmonic_paths` and `inflect_minor_line`. Each leading comment gives the original entry address and the inferred role. Names, parameter meanings and musical interpretations are reconstructions. Some local names are generic where the evidence supports several interpretations.

| C convention | Meaning |
|---|---|
| `u32` | Arithmetic wraps at 32 bits. Explicit signed casts distinguish comparisons and arithmetic shifts. |
| `load`, `store` | Checked big-endian words at byte offsets. The byte helpers access individual cells. |
| `work` | Offset for temporary arrays and caller-visible scratch. Some discarded words can affect later searches. |
| `HOME_KEY`, `LOCAL_KEY` | The piece key persists while the working key changes. They occupy distinct fields at `0x52e10` and `0x52470`. |
| `PITCH_GRID` | Eight signed-byte lanes, each 1,840 ticks long. Keys and chords use harmonic units. |
| Return value | The word observable at the original return or stop point. Procedure callers often ignore it. |

The generator decodes the local executable, tracks live inputs through the call graph and converts independent definitions into local variables. Word slots become C locals when their addresses stay private and their initial values are known. Shared tails use structured conditions. A small number of boolean flags record which clauses apply. The generator and test adapter understand the original calling convention. The C engine runs on its own without register variables, jump labels, a program counter or an emulator.

### Three details that affected results

* At `0x19b88` the phrase variation routine reads back an outgoing argument. Using the unrelated scratch word at the same offset changed a key byte.
* In `draw_bounded_random`, a later voice search can read five words left by the nested random update. In particular the word at `work - 16` carries `work + 28`. Keeping only the random sequence lost a memory effect that matters after an unsuccessful fill.
* In `inflect_minor_line`, a repeated chord can inherit the caller's vote when the first units in a span are major. Initializing the vote to zero in intermediate callers passed the first direct samples after the local fix but still changed 13 form-7 movements. Passing the inherited value through the call chain cleared all 13. The expanded ARM run includes those 13 seeds.

The image-specific assumptions matter. The material capture before `0x252a8` leaves a positive table address and the optional draw preserves the upper bound. The following clamp result is used only as a nonzero flag. The reconstruction folds that branch. The checked callback accepts only the known scoring routine.

## Evidence and scope

| Check | Result | Comparison |
|---|---:|---|
| Rewritten functions | 128 / 128 | 256 calls, with 239 distinct function and input pairs. Each matched both passes. |
| Complete inventory | 334 / 334 calls | 167 entries per pass, 308 distinct entry and input pairs. Each pass has 155 captured calls and 12 synthetic entries. |
| Controlled helper sequences | 48 / 48 calls | Return, workspace and the set of nested helper visits. Includes ranking, seed and player-state cases. |
| Direct movement checks | 306 / 306 movements | All 16 choices at 18 seeds. Menu choice zero adds a second movement with the carried home key. |
| Earlier worker regression | 2,176 / 2,176 movements | Full binary workspace output at 128 seeds and all choices, plus the archived ARM grid digest. |

Of the 128 rewrites, 124 had ordinary call captures. Four needed synthetic cases because the regression corpus never reached them. These are `adjust_chord_tone_entrance` at `0x18f28`, `insert_ranked_alternative` at `0x2c4a4`, `display_ranked_alternatives` at `0x2c628` and `record_random_piece_seed` at `0x32e84`.

For each direct call a probe captures inputs in the earlier native worker. A fresh Unicorn instance executes the original US ARM code and a separate process executes the C function on the same input. They must agree on the result word, all 134,408 workspace bytes from `0x522f8` through `0x72fff`, and the live caller memory. The verifier discards raw snapshots and records hashes. The test adapter alone decodes the original call layout. Register preservation is outside the C interface.

For whole movements, both implementations initialize independently. They report the selected menu type in the same field, even when the internal type changes. Checks overlap and must not be added together as independent tests. They establish agreement on the sampled states. They do not prove correctness on every input, branch or alternative disc.

The offline entry at `0x31828` stops at composition entry. The dispatcher and three multi-movement wrappers stop at the first movement boundary `0xfc14`. External preferences, diagnostics, playback, instrument setup, audio services and dance-title copying are stubbed. Live playback, timing and uninterrupted multi-movement transitions are outside these results.

## Rebuild and verify

Use a little-endian host with Clang, Python 3.11 or later and the project's virtual environment from `research/requirements.txt`. The project reads the local US disc location from `local/disc-path`. Keep the generated C and guide private. The package excludes disc data, temporary call states and compiled programs.

From the project root, generate the original probe worker and initialized tables if necessary, then build and check the new edition.

```sh
python3 -m research.decompile
(cd local/composition && clang -std=c11 -O2 composer.c -o compose)
python3 -m research.clean_c
.venv/bin/python -m research.verify_clean --jobs 4
python3 -m research.clean_guide
python3 -m unittest tests.test_clean
```

The verifier also accepts `--only calls`, `--only arm` or `--only corpus`. It writes fresh `clean-*.json` files beside the C. The guide refuses stale or incomplete evidence. The project keeps the verified fingerprints under `research/` for disc-free tests. The older register-based edition stays available separately for comparison.

To compile the supplied C alone, run `clang -std=c11 -Wall -Wextra -Werror -O2 composer.c -o compose`. The program expects `tables.dat` in its working directory, containing 40,644 initialized bytes from the local disc. It takes a decimal seed from 0 through 65535, a menu selection from 0 through 15 and a home key from 0 through 43 or -1 for automatic selection. Standard output is a binary workspace of 135,168 bytes. Redirect it to a file or a test consumer.
