"""Check every load and store against both startup states over the score corpus."""

import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .verify_reconstruction import snapshot
from .verify_standalone import END, FLAGS, HERE, OUT, START, compare, defaults, excluded

# Bit 0 records a read before the first write. Bit 1 records any write.
# Reset the flags after the new initializer, before applying the menu inputs.
TRACE = """
#include <string.h>
static unsigned char access_log[0x5c1bc];
static void mark_access(u32 address, u32 width, unsigned writing) {
    if (address >= 0x5c1bc || address + width <= 0x522f8) return;
    for (u32 i = address; i < address + width && i < 0x5c1bc; ++i) {
        if (writing) access_log[i] |= 2;
        else if (!(access_log[i] & 2)) access_log[i] |= 1;
    }
}
"""


def instrument(src):
    def insert(token, text):
        nonlocal src
        if src.count(token) != 1:
            raise ValueError(token)
        src = src.replace(token, token + "\n" + text)

    insert("static unsigned char mem[0x100000];", TRACE)
    for name, width, writing in (
        ("load8", 1, 0),
        ("load", 4, 0),
        ("store8", 1, 1),
        ("store", 4, 1),
    ):
        token = next(
            s
            for s in src.splitlines()
            if s.startswith(("static u32 " + name + "(", "static void " + name + "("))
        )
        insert(token, f"    mark_access(address, {width}, {writing});")
    insert(
        "    initialize_composition_defaults();",
        "    memset(access_log, 0, sizeof access_log);",
    )
    insert(
        "    store(FORM_TYPE, type);",
        "    if (fwrite(access_log + 0x522f8, 1, 0x9ec4, stdout) != 0x9ec4) return 12;",
    )
    return src


def run_case(pair, directory):
    seed, form = pair
    home = -1
    mask = 0
    hashes = []
    state = sha256()
    for choice in [0, 2] if form == 0 else [form]:
        result = subprocess.check_output(
            [directory / "trace", str(seed), str(choice), str(home)],
            cwd=directory,
            timeout=120,
        )
        mask |= int.from_bytes(result[: END - START], "little")
        actual = result[END - START :]
        if actual != snapshot(OUT, seed, choice, home):
            raise AssertionError(("tracing affected output", pair))
        reference = snapshot(OUT.parent / "clean", seed, choice, home)
        compare(reference[START - 0x52000 :], actual[START - 0x52000 :])
        state.update(actual)
        hashes.append(sha256(actual[0xA2BC : 0xA2BC + 8 * 1840]).hexdigest())
        home = int.from_bytes(reference[0xE10:0xE14], "big")
    return mask, hashes, state.digest()


def verify(jobs):
    new, old = defaults()
    excluded()
    corpus = json.loads((HERE / "validation.json").read_text())
    tasks = [(s, f) for s in corpus["seeds"] for f in corpus["forms"]]
    source = (OUT / "composer.c").read_text()
    digest = sha256()
    state = sha256()
    mask = n = 0
    with TemporaryDirectory(dir=OUT) as tmp:
        directory = Path(tmp)
        (directory / "trace.c").write_text(instrument(source))
        subprocess.run([*FLAGS, "trace.c", "-o", "trace"], cwd=directory, check=True)
        with ThreadPoolExecutor(jobs) as pool:
            for i, ((s, f), (bits, grids, raw)) in enumerate(
                zip(
                    tasks,
                    pool.map(partial(run_case, directory=directory), tasks),
                    strict=True,
                ),
                1,
            ):
                mask |= bits
                digest.update(f"{s} {f} {' '.join(grids)}\n".encode())
                state.update(raw)
                n += len(grids)
                if not i % 256:
                    print(i, "selections matched", file=sys.stderr, flush=True)
    if digest.hexdigest() != corpus["grid_digest"]:
        raise AssertionError("Archived ARM grid digest changed")
    access = mask.to_bytes(END - START, "little")
    for i, (a, b, flags) in enumerate(zip(new, old, access, strict=True)):
        if a != b and flags:
            raise AssertionError(f"Omitted byte accessed at {i + START:#x}")
    return {
        "source_sha256": sha256(source.encode()).hexdigest(),
        "comparisons": len(tasks),
        "movements": n,
        "grid_digest": digest.hexdigest(),
        "state_digest": state.hexdigest(),
        "trace_sha256": sha256(access).hexdigest(),
        "read_before_written": access.count(1) + access.count(3),
        "only_written_first": access.count(2),
        "accessed_bytes": len(access) - access.count(0),
        "omitted_bytes_accessed": 0,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=4)
    report = verify(parser.parse_args().jobs)
    (OUT / "standalone-access.json").write_text(json.dumps(report, indent=2) + "\n")
