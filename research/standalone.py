"""Assemble one self-contained C11 translation unit from the private C edition."""

import argparse
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parent / "local"
OUT = LOCAL / "standalone"
BASE_SHA256 = "b1541bc95f63a9b3bdbe71521d03b8d970694a16cd26cbe75941132685456815"


def assemble(source):
    if sha256(source.encode()).hexdigest() != BASE_SHA256:
        raise ValueError("Expected the verified C edition from cb77e65")
    before, driver = source.split("int main(int argc", 1)
    before = before.replace("disc-specific", "self-contained")
    start = driver.index("    FILE *tables")
    end = driver.index("    store(PLAYER_POSITION", start)
    driver = driver[:start] + "    initialize_composition_defaults();\n" + driver[end:]
    tables = (HERE / "initial_state.h").read_text()
    result = before + tables + "\nint main(int argc" + driver
    if any(token in result for token in ("tables.dat", "fopen(", "fread(", "fclose(")):
        raise ValueError("Unresolved data dependency")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, nargs="?", default=LOCAL / "clean/composer.c")
    args = cli.parse_args()
    OUT.mkdir(exist_ok=True, parents=True, mode=0o700)
    (OUT / "composer.c").write_text(assemble(args.source.read_text()))
