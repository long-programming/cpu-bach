"""Stage pinned audio dependencies for the two supported Android ABIs."""

from hashlib import sha256
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

CACHE = (
    Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle")) / "partita-audio"
)
CACHE.mkdir(parents=True, exist_ok=True)
MAVEN = "https://repo.maven.apache.org/maven2/"


def package(url, digest):
    path = CACHE / url.split("/")[-1]
    if not path.exists():
        if "--offline" in __import__("sys").argv:
            raise RuntimeError(f"Run Gradle online once to cache {path.name}")
        with TemporaryDirectory(dir=CACHE) as tmp:
            download = Path(tmp) / path.name
            subprocess.run(
                ["curl", "-fLsS", "--retry", "3", url, "-o", download], check=True
            )
            if sha256(download.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Unexpected download for {path.name}")
            download.replace(path)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Invalid cache entry {path}")
    return ZipFile(path)


fluid = package(
    "https://github.com/FluidSynth/fluidsynth/releases/download/v2.6.4/fluidsynth-v2.6.4-android24.zip",
    "cad75bcb19fc0d4f8cf3cf64401496e4486ae78730ae2bc48ce6e1115f1ed127",
)
cpp = package(
    MAVEN + "com/facebook/fbjni/fbjni/0.7.0/fbjni-0.7.0.aar",
    "7e319ae110ac5e5ef18904170aea5c3e753e915d196699d7fd39d36c8e1dfe36",
)
lame = package(
    MAVEN + "com/fpliu/ndk/pkg/prefab/android/21/lame/3.100/lame-3.100.aar",
    "92f07c23ab728f9dc5ec74a5ccc3ef4a06a325adccb5e7dc3d381e0b194abd46",
)

for abi, arch in (("arm64-v8a", "aarch64"), ("x86_64", "x86_64")):
    dest = Path("build/audio") / abi
    dest.mkdir(parents=True, exist_ok=True)
    for name in [
        "fluidsynth",
        "oboe",
        "sndfile",
        "vorbisenc",
        "vorbis",
        "ogg",
        "FLAC",
        "opus",
    ]:
        lib = f"lib{name}.so"
        (dest / lib).write_bytes(fluid.read(f"lib/{abi}/{lib}"))
    (dest / "libc++_shared.so").write_bytes(cpp.read(f"jni/{abi}/libc++_shared.so"))
    # The prefab shared object uses 4 KiB pages. Relink its PIC archive for 16 KiB.
    # Only SONAMEs of the Android system libraries are needed at link time.
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        archive = work / "libmp3lame.a"
        archive.write_bytes(
            lame.read(f"prefab/modules/libmp3lame.a/libs/android.{abi}/libmp3lame.a")
        )
        clang = [
            "clang",
            f"--target={arch}-linux-android26",
            "-fuse-ld=lld",
            "-nostdlib",
            "-shared",
        ]
        for lib in ("libm.so", "libc.so"):
            subprocess.run(
                clang
                + ["-x", "c", "/dev/null", "-Wl,-soname," + lib, "-o", work / lib],
                check=True,
            )
        subprocess.run(
            clang
            + [
                "-Wl,-soname,libmp3lame.so,-z,max-page-size=16384,-z,relro,-z,now",
                "-Wl,--whole-archive",
                archive,
                "-Wl,--no-whole-archive,--no-as-needed",
                "-L" + tmp,
                "-lm",
                "-lc",
                "-o",
                dest / "libmp3lame.so",
            ],
            check=True,
        )
    subprocess.run(["llvm-strip", "--strip-debug", *dest.glob("*.so")], check=True)
