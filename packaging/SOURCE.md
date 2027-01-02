# Source code of HoshiFrame Studio 0.2.1 and its libraries

The Windows packages hold programs under the GPL and LGPL. Their source is offered at the same place as the packages, without charge:

- **HoshiFrame Studio**: [the repository](https://github.com/hoshifei/HoshiFrame-Studio) at the tag `v0.2.1`, also as *Source code* on the release page.
- **Libraries**: `HoshiFrame-Studio-0.2.1-Corresponding-Source.zip` on the release page. It holds the unchanged archives of this table.

FFmpeg 9.1 was built for HoshiFrame Studio with `packaging/ffmpeg/build.sh`, which is also in the archive as `sources/ffmpeg-build`, together with `windows-codecs.patch` and `mfdec.c`. These are all changes. FFmpeg is under the **LGPL-2.1-or-later** in this configuration. SVT-AV1, dav1d, libvpx, libopus and zlib are part of `avcodec-63.dll`. The build was made in [MSYS2](https://www.msys2.org) with its packages of these libraries, whose recipes are at [MINGW-packages](https://github.com/msys2/MINGW-packages). `BUILD.txt` beside the libraries names the configuration and every version.

It has no codec of its own for H.264, HEVC and AAC, see `docs/MEDIA.md`. Qt and PySide6 are unchanged files of The Qt Company. The compiler runtime (libgcc, libstdc++, winpthreads) is used under its runtime exception and the MIT license. All libraries are separate files in `runtime/Lib/site-packages` and can be replaced by your own builds.

| Part | License | SHA-256 | Origin |
|---|---|---|---|
| ffmpeg-9.1.tar.xz | LGPL-2.1-or-later | 1a4d394ae63d190a526cd052eb4415c156b5c5e2df37efab41a7de0b8fde2433 | https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz |
| opus-1.6.1.tar.gz | BSD-3-Clause | 6ffcb593207be92584df15b32466ed64bbec99109f007c82205f0194572411a1 | https://ftp.osuosl.org/pub/xiph/releases/opus/opus-1.6.1.tar.gz |
| dav1d-1.6.0.tar.bz2 | BSD-2-Clause | 5df52713ac44bb3465aa423ff6000974a783ff09d6b0bff4099488ea30bdc061 | https://code.videolan.org/videolan/dav1d/-/archive/1.6.0/dav1d-1.6.0.tar.bz2 |
| SVT-AV1-4.3.1.tar.gz | BSD-3-Clause-Clear | ad94f481cb74821af183f37f4533fc52324b76ffbd98ec7723e282bab0cf9fc4 | https://github.com/AOMediaCodec/SVT-AV1/archive/refs/tags/v4.3.1.tar.gz |
| vpx-1.17.0.tar.gz | BSD-3-Clause | 1020f184046187baa2985dbde38e0691f49c44088bca7a1842b0236c6081dc0a | https://github.com/webmproject/libvpx/archive/refs/tags/v1.17.0.tar.gz |
| zlib-1.4.tar.gz | Zlib | 4331355048e286908260fdbeaa0b8cf75ceaf2907c75855a093a6487c7032aaa | https://github.com/madler/zlib/archive/refs/tags/v1.4.tar.gz |
| nv-codec-headers-n13.0.19.0.tar.gz | MIT | 86d15d1a7c0ac73a0eafdfc57bebfeba7da8264595bf531cf4d8db1c22940116 | https://github.com/FFmpeg/nv-codec-headers/archive/refs/tags/n13.0.19.0.tar.gz |
| AMF-headers-v1.5.3.tar.gz | MIT | 0f521ad98041f8001147cded4a660127f18b1c27a801a5cd691bda1fa48381be | https://github.com/GPUOpen-LibrariesAndSDKs/AMF/releases/download/v1.5.3/AMF-headers-v1.5.3.tar.gz |
| PyAV-19.1.0.tar.gz | BSD-3-Clause | 3b49e08e73f85017131129a3919d7b8c0d4861ad272c58fb027b17d14dffdecb | https://github.com/PyAV-Org/PyAV/archive/refs/tags/v19.1.0.tar.gz |
| qtbase-everywhere-src-6.12.1.tar.xz | LGPL-3.0-only or GPL-2.0-only or GPL-3.0-only | cd837bb9fd631e20439a04eaa0c2f252f19ad92fdf5adf10229d0fbc2fab2d53 | https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtbase-everywhere-src-6.12.1.tar.xz |
| qtsvg-everywhere-src-6.12.1.tar.xz | LGPL-3.0-only or GPL-2.0-only or GPL-3.0-only | 6a7157a9a0556a129ae6582c7fbe57a0d6c0b83083cfcbd38d5d4a93b30c46e1 | https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtsvg-everywhere-src-6.12.1.tar.xz |
| qtmultimedia-everywhere-src-6.12.1.tar.xz | LGPL-3.0-only or GPL-2.0-only or GPL-3.0-only | 5a125bc2bede8c6512296e0f3204a9922741fd144fcae7d4a66b3c007bb125e3 | https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtmultimedia-everywhere-src-6.12.1.tar.xz |
| pyside-setup-everywhere-src-6.12.1.tar.xz | LGPL-3.0-only or GPL-2.0-only or GPL-3.0-only | 0aa1cc6fccad1a3d326c01a793597d2c7cc9c81a9da2c2dd37e5d0bab04f2300 | https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz |
