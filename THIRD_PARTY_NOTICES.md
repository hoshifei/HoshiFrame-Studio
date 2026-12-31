# Third-party software
HoshiFrame Studio is GPL-3.0-only. `agent.py` alone is also offered under Apache-2.0. The Windows packages hold the complete list with versions in `licenses/INVENTORY.md`, all license texts beside it, and `licenses/SOURCE.md` about the source code.

| Part | License | Note |
|---|---|---|
| Python 3.14 | PSF-2.0 | |
| Qt 6.12.1 and PySide6 | LGPL-3.0 or GPL-3.0 | Unchanged, separate files that can be replaced |
| PyAV 19.1.0 | BSD-3-Clause | |
| FFmpeg 9.1, own build | LGPL-2.1-or-later | `packaging/ffmpeg` has the recipe, the patch and the added file. No x264, x265 or LAME, and no codec for H.264, HEVC and AAC |
| SVT-AV1 4.3.1 | BSD-3-Clause-Clear with the patent license of AOMedia | Inside `avcodec-63.dll`, like the next four |
| dav1d 1.6.0, libvpx 1.17.0, Opus 1.6.1, zlib 1.4 | BSD-2-Clause, BSD-3-Clause, BSD-3-Clause, Zlib | |
| Headers for NVIDIA and AMD encoders | MIT | The encoders belong to the driver |
| GCC runtime, winpthreads | GPL-3.0 with runtime exception, MIT | Parts inside the FFmpeg libraries |
| NumPy with OpenBLAS, Pillow, cryptography | BSD, MIT-CMU, Apache-2.0 | |
| MCP SDK and its packages | MIT, BSD, Apache-2.0 | |
| sounddevice with PortAudio | MIT | |
| pywin32 | PSF-2.0 | |
| Mesa (`opengl32sw.dll`, from Qt) | MIT | Software drawing |
| Starter programs from distlib | PSF-2.0 | |

## Source code
The release page offers `HoshiFrame-Studio-0.2.0-Corresponding-Source.zip`, free and beside the programs. It holds the unchanged source archives of the GPL and LGPL libraries. [packaging/SOURCE.md](packaging/SOURCE.md) lists each file with SHA-256 and origin.

## Pictures, sounds and fonts
Icons, templates, shaders, sample projects, library assets and the films in `media` were made for this project and share its license. Fonts of Windows are used on your computer and never included. No voice, speech or language model is included. Optional ones: [SPEECH_DEPENDENCIES.md](SPEECH_DEPENDENCIES.md).

## Codecs and patents
H.264, HEVC and AAC are read and written by Windows Media Foundation. It belongs to Windows, and nothing of it is included here. AV1, VP9, Opus, FFV1 and FLAC come from open libraries.

Software licenses do not settle patents. No patent license was bought, and none is passed on. **Known open points:** Microsoft's notices for H.264 speak of personal and non-commercial use, and Sisvel asks device makers for fees for AV1 and VP9. What was found, with sources: [docs/MEDIA.md](docs/MEDIA.md#licenses-and-patents).

## Names
HoshiFrame Studio is not connected with the makers of the software named here. Their names belong to them. A short internet search found no other video editor of this name. That is not a legal trademark search.

This page was made with care, but it is not legal advice.
