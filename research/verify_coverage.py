"""Count function coverage on the reference corpus with a temporary C build.

Use only files just generated from the recognized image, in the ignored
local directory. Compare the score digest again with counters enabled.
"""

import argparse
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .native import LOCAL
from .score import assemble, decode


def instrument(directory, functions):
    source = (LOCAL / "composer.c").read_text()
    for i, key in enumerate(functions):
        header = f"static void {key}(void) {{"
        if source.count(header) != 1:
            raise ValueError(key)
        source = source.replace(header, header + f"\n    covered[{i}] = 1;")
    source = f"static unsigned char covered[{len(functions)}];\n" + source
    (directory / "composer.c").write_text(source)
    (directory / "tables.dat").write_bytes((LOCAL / "tables.dat").read_bytes())
    subprocess.run(
        ["clang", "-DMEASURE", "-std=c11", "-O2", "composer.c", "-o", "measure"],
        check=True,
        cwd=directory,
    )


def check(jobs):
    functions = list(json.loads((LOCAL / "calls.json").read_text()))
    reference = json.loads(Path(__file__).with_name("validation.json").read_text())
    pairs = [(s, f) for s in reference["seeds"] for f in reference["forms"]]
    digest = sha256()
    totals = [0] * len(functions)
    with TemporaryDirectory(dir=LOCAL) as tmp:
        path = Path(tmp)
        instrument(path, functions)

        def movement(counts, seed, form, home=None):
            result = subprocess.run(
                [path / "measure", str(seed), str(form), str(home if home is not None else -1)],
                capture_output=True,
                check=True,
                cwd=path,
                timeout=30,
            )
            if len(result.stderr) != len(functions) or len(result.stdout) != 0x21000:
                raise ValueError("Unexpected measurement size")
            for i, value in enumerate(result.stderr):
                counts[i] += value

            def read(a, n):
                return result.stdout[a - 0x52000 : a - 0x52000 + n]

            return decode(read, seed, int.from_bytes(read(0x52474, 4), "big"))

        def run(pair):
            counts = [0] * len(functions)
            doc = assemble(movement, counts, *pair)
            return counts, [x["grid_sha256"] for x in doc["trace"]]

        with ThreadPoolExecutor(jobs) as pool:
            for (s, f), (counts, hashes) in zip(pairs, pool.map(run, pairs)):
                digest.update(f"{s} {f} {' '.join(hashes)}\n".encode("ascii"))
                for i, n in enumerate(counts):
                    totals[i] += n
    if digest.hexdigest() != reference["grid_digest"]:
        raise AssertionError("Instrumented build differs")
    return dict(
        grid_digest=digest.hexdigest(),
        functions=len(functions),
        entered=sum(n > 0 for n in totals),
        movement_counts=dict(zip(functions, totals)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    print(json.dumps(check(args.jobs), indent=2))
