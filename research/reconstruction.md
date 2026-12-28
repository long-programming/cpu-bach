# C.P.U. Bach offline composition engine

> For the current register-free C edition and direct checks, see [the C11 guide](clean.md). This document describes the earlier build.

The US worker contains 167 translated entries. Each now has a descriptive name, a control-flow summary, a confidence assessment and a direct comparison with the original ARM executable. All 16 menu selections work in the reconstructed native C build.

The implementation combines **39 handwritten routines** with **128 structured translations**. The latter keep the original register convention, checked big-endian memory accesses and jumps where control flow crosses a block boundary. The generator recovers loops, folds temporary expressions, factors out shared stack operations and associates each routine with its original address. The generated file has 843 jumps, down from 4,335. The C worker runs without an emulator. It still needs 40,644 bytes of initialized tables from the owner's US disc.

## Read the engine

Open `local/reconstruction/index.html` after building. The guide searches all 167 entries by name, address and text. Each entry links its callers and callees and includes its C body, test origin, stop point and fingerprints. The 113 high-confidence and 54 medium-confidence labels express confidence in the interpretation of the code. A successful machine comparison alone cannot establish the intended musical meaning of a flag.

| Stage | Entry | What to follow |
|---|---|---|
| Initialize | `26a54`, `26aa8` | Construct chord membership and pitch-class tables, then reset score state. |
| Select | `31828`, `0f54c` | Convert a menu choice to internal types. Choose meter, rhythm, preferences and key, then dispatch the movement. |
| Plan a fugue | `0fc74`, `159dc`, `10794` | Select the route, order entries and episodes, then select a coda. |
| Write a section | `12d94`, `143d0` | Schedule voices, review the subject and retry rejected drafts. |
| Choose harmony | `214d4`, `234fc`, `233e4` | Search chord paths, distribute parts and grade candidates. |
| Fill voices | `27688`, `27f24`, `293e0` | Build each phrase, preserve constrained notes, and search successive windows. |
| Score a boundary | `2b938`, `2bcdc`, `2bd78` | Combine grades for upcoming harmony, register, target and simultaneous parts. |
| Finalize | `129c0` | Resolve and extend the ending and clear the unused tail. |

The main stream lives at `0x57ae0` and its counter at `0x57adc`. The home key at `0x52e10` persists while the local key at `0x52470` changes. The eight signed-byte pitch lanes start at `0x5c2bc`, each with 1,840 ticks. Key bytes at `0x5fea4` and chord words at `0x6010c` use harmonic units. The section table at `0x66a30` uses 52 bytes per record.

## Evidence

| Check | Result | What was compared |
|---|---|---|
| Direct entry replay | 167 / 167 | One input per entry. 155 came from offline calls and 12 from controlled helper cases. |
| Second replay pass | 167 / 167 | Starting with seed 15731 supplied 141 additional distinct entry states. The remaining 26 inputs repeated earlier cases, for 308 distinct entry and input pairs in total. |
| Controlled helper sequences | 48 / 48 | The two workers separately matched the ARM helper tests, including the eight-slot ranking and player-state paths. These tests overlap the 12 synthetic entries. |
| Reference corpus | 2,176 / 2,176 movements | Raw worker output matched the earlier C worker across 128 seeds and all 16 choices. The ordered pitch-grid digest also matched the archived ARM reference. |
| New ARM comparisons | 85 / 85 movements | All 16 selections at seeds 173, 7481, 31013, 48641 and 62171. Compared all 134,408 writable workspace bytes per movement after recording the selected form in both outputs. |

For individual calls the original low-level worker supplies an entry state. The verifier starts a fresh ARM machine and a separate C process from that same state. It compares the return register, registers 4 through 11, stack pointer, active caller stack and the workspace from `0x522f8` through `0x72fff`. It discards temporary captures. The input and result digests in `engine-calls.json` and `engine-repeat.json` identify the exact comparisons. The whole-movement test starts independently on each side and bypasses the shared score decoder.

**A regression caught by comparing memory.** An initial simplification of the random routines affected six entry comparisons. A saved return address, `0x4ad94`, appeared in rhythm workspace after a call. The simplified version omitted the nested stack frames and left different values for later reads. Preserving the stack writes, return address and scratch register effects restored agreement in all six cases. This is a reason to test scratch state alongside audible events.

## Reproduce locally

From the repository root, use the configured US disc and pinned Python environment described in the project README. The generated C, runtime tables and source guide stay in the ignored local directory. Classic uses the later [standalone edition](standalone.md).

```sh
python3 -m research.decompile
(cd local/composition && clang -std=c11 -O2 composer.c -o compose)
python3 -m research.reconstruct
python3 -m research.engine_guide
python3 -m unittest tests.test_reconstruction
.venv/bin/python -m research.verify_routines local/reconstruction --jobs 4
.venv/bin/python -m research.verify_routines local/reconstruction --seed 15731 --jobs 4
python3 -m research.verify_reconstruction --jobs 4
.venv/bin/python -m research.verify_workspace --jobs 4
```

The guide checks the generated C fingerprint against all three recorded evidence files. Rebuilding after a code change requires fresh evidence before the guide will display a verified result. The direct-call harness uses a little-endian host for its temporary register snapshots.

## Scope

The selector stops at `0x0f54c`. The main composer, concerto, sonata and dance-suite checks stop at `0x0fc14`, the first completed movement. The paired Prelude and Fugue choice makes two isolated calls with the same home key. Later wrapper branches appear in the listing but their continuous execution has yet to be checked. Six external calls are stubbed for preferences, diagnostics, player startup, instrument configuration, audio services and dance-title copying. The harmony callback is restricted to the observed target.

The tests establish agreement on the recorded inputs. Branch coverage, rare instruction meanings, live timing and continuous multi-movement state remain open. The [standalone edition](standalone.md) reconstructs the tables in C. Keep the generated source, guide and extracted data private.
