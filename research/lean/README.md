# Equivalence of the primary random draw

[Stream.lean](Stream.lean) uses Lean 4.36.0 and its standard library. From the repository root with Elan on the path, run the following checks.

```sh
(cd research/lean && lean Stream.lean)
python3 -S -m research.verify_stream
```

The first command checks the theorem. The second checks the theorem together with two additional equations generated from the arithmetic in [Stream.draw](../../partita/planner.py). Both run without a disc, extracted data, a C translation or a network connection once the pinned toolchain is installed.

## Statement

For an arbitrary 32-bit state, a 32-bit counter and a nonnegative Python count congruent to that counter modulo 2³², give both models the same finite list of positive bounds up to 65,535. The output lists and final states agree. The counter agrees with the low 32 bits of the final Python count. The proof covers the empty list and any number of draws by induction. A reset between draws starts a new application of the theorem.

The checked dependencies reported by Lean are `propext`, `Classical.choice` and `Quot.sound`. There is no native decision procedure or admitted proof. The source bridge handles the arithmetic of the current straight-line Python method on its supported domain. It assumes ordinary integer attributes, standard Python semantics and the correctness of the small expression translator.

## Cross-check against running code

After setting up the [local reference worker](../algorithm.md#reproduce-the-native-result) and Unicorn, run the following command.

```sh
.venv/bin/python -m research.verify_stream --references
```

The [checker](../verify_stream.py) calls the original US routine at `0x4ad6c`, the locally compiled C translation and the installed source tree’s Python implementation. It chooses inputs by inverting the odd multiplier modulo 2³² so the **next** state reaches the desired boundaries.

| Dimension | Values |
|---|---|
| Next state, high 16 bits | 0, 1, 16383, 16384, 32766, 32767, 32768, 32769, 65534, 65535 |
| Next state, low 16 bits | 0, 65535 |
| Initial counter | 0, 2147483647, 4294967295 |
| Bound | 1, 2, 3, 5, 7, 8, 12, 16, 32767, 32768, 65534, 65535 |

All 720 combinations matched on the returned value, next state and low 32 bits of the counter. This is empirical evidence for the correspondence between the executable routines and the arithmetic models. The proof does not establish instruction decoding, compiler correctness, program control flow, stream selection or equivalence of the complete music generators.
