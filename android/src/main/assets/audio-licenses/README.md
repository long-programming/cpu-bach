# Audio library notices and sources

Partita uses these libraries as separate shared objects. Their respective license texts are included here. Partita's license applies to its own code. The libraries may be replaced with compatible builds. Debugging changes to these libraries, including reverse engineering for that purpose, is permitted.

| Library | Source | License |
| --- | --- | --- |
| FluidSynth | [2.6.4](https://github.com/FluidSynth/fluidsynth/tree/v2.6.4) | [LGPL](FluidSynth.txt) |
| libsndfile | [1.2.2](https://github.com/libsndfile/libsndfile/tree/1.2.2) | [LGPL](libsndfile.txt) |
| LAME | [3.100](https://sourceforge.net/projects/lame/files/lame/3.100/lame-3.100.tar.gz/) | [GNU Library GPL](LAME.txt) |
| Oboe | [1.10.0](https://github.com/google/oboe/tree/1.10.0) | [Apache 2.0](Oboe.txt) |
| libFLAC | [1.5.0](https://github.com/xiph/flac/tree/1.5.0) | [Xiph](FLAC.txt) |
| libogg | [1.3.6](https://github.com/xiph/ogg/tree/v1.3.6) | [Xiph](Ogg.txt) |
| libopus | [1.6.1](https://github.com/xiph/opus/tree/v1.6.1) | [Opus](Opus.txt) |
| libvorbis and libvorbisenc | [1.3.7](https://github.com/xiph/vorbis/tree/v1.3.7) | [Xiph](Vorbis.txt) |
| libc++ | [Android LLVM](https://android.googlesource.com/toolchain/llvm-project/+/d8003a456d14a3deb8054cdaa529ffbf02d9b262/libcxx/) | [Apache 2.0 with LLVM exceptions](libcxx.txt) |

[FluidSynth's Android workflow](https://github.com/FluidSynth/fluidsynth/blob/v2.6.4/.github/workflows/android.yml) builds the synthesizer and its dependencies using [vcpkg](https://github.com/microsoft/vcpkg/tree/2026.10.16). Partita uses the Android release binaries, the C++ runtime from fbjni 0.7.0 and a separate libmp3lame.so linked from the 3.100 prefab archive. No changes were made to the library source code.

To rebuild with a modified library, follow the [Android build guide](../../../../README.md). In [sound-libs.py](../../../../sound-libs.py), copy your replacement shared object into each ABI directory after staging the originals and before stripping debug information. Rebuild and sign the APK with your own key.
