"""Build from one C file, then check all 408 archived ARM results without a disc."""

import argparse
import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory


def case(directory, pair):
    seed, form = pair
    home = -1
    digest = sha256()
    for selection in [0, 2] if form == 0 else [form]:
        output = subprocess.check_output(
            [directory / "compose", str(seed), str(selection), str(home)],
            cwd=directory,
            stdin=subprocess.DEVNULL,
            timeout=120,
        )
        if len(output) != 0x21000:
            raise ValueError(f"Truncated result for {pair}")
        digest.update(output[0x522F8 - 0x52000 :])
        home = int.from_bytes(output[0xE10:0xE14], "big")
    return digest.digest()


def check(directory, compiler, jobs):
    report = json.loads((directory / "standalone-substitution.json").read_text())
    source = directory / "composer.c"
    if sha256(source.read_bytes()).hexdigest() != report["source_sha256"]:
        raise ValueError("The C file differs from the verified build")
    cases = [(s, f) for s in report["arm"]["seeds"] for f in range(16)]
    digest = sha256()
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copyfile(source, work / "composer.c")
        subprocess.run(
            [compiler, "-std=c11", "-O2", "composer.c", "-o", "compose"],
            cwd=work,
            check=True,
        )
        (work / "composer.c").unlink()
        with ThreadPoolExecutor(jobs) as pool:
            for result in pool.map(partial(case, work), cases):
                digest.update(result)
    if digest.hexdigest() != report["arm"]["state_digest"]:
        raise ValueError("Workspace digest differs from the ARM substitution run")
    print(f"{report['arm']['movements']} movements matched the archived ARM digest.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cc", default="cc")
    cli.add_argument("--jobs", default=4, type=int)
    cli.add_argument(
        "directory", type=Path, nargs="?", default=Path(__file__).resolve().parent
    )
    options = cli.parse_args()
    check(options.directory, options.cc, options.jobs)
