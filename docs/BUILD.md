# Build and test
Windows x64 and **Python 3.14** (64 bit, with the `py` launcher). About 1 GB for the packages. Tested on Windows 11.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1   # .venv with the pinned packages of requirements.txt
powershell -ExecutionPolicy Bypass -File scripts\run-dev.ps1     # start the editor
powershell -ExecutionPolicy Bypass -File scripts\test.ps1        # short set of tests
```

## Tests
One test is `python -m tests.<name>` with the Python of `.venv`. Some have parts, as in `tests.recording engine`. [Architecture](ARCHITECTURE.md) names the tests of each part. Run at most two or three at a time. No test opens a microphone or touches your projects. A few need a graphics card, a local speech model or Codex CLI, and say so.

GitHub runs the tests that need no graphics card. A green check there does not cover drawing, playback or recording.

## Release
Needs [Inno Setup 6](https://jrsoftware.org/isinfo.php) and a clean Git state.
```powershell
powershell -ExecutionPolicy Bypass -File scripts\build-release.ps1
```
`dist` then holds the installer, the portable folder and ZIP, the source archive of the libraries and `SHA256SUMS.txt`. Nothing is uploaded. `python -m tests.upgrade <old portable folder> <old version> <new portable folder>` checks an update under a test name, without touching your own installation.

- `tools/package.py` copies Python, the packages, only the used parts of Qt, and the files that Git tracks. `package.json` names the commit.
- `tools/ffmpeg.py` replaces the FFmpeg of the PyAV wheel with the own build in `build/ffmpeg`. Make it first, see below.
- `tools/sources.py` downloads about 126 MB of library sources once, checked by SHA-256.
- Builds are not identical bit for bit.

### FFmpeg for packages
Needed once, about 15 minutes. In the UCRT64 shell of [MSYS2](https://www.msys2.org), in the folder of the source:
```bash
pacman -S make diffutils patch mingw-w64-ucrt-x86_64-{gcc,nasm,pkgconf,svt-av1,dav1d,libvpx,opus,zlib,ffnvcodec-headers,amf-headers}
curl -LO https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz
bash packaging/ffmpeg/build.sh ffmpeg-9.1.tar.xz build/ffmpeg-work build/ffmpeg
```
Use a path without spaces for the work folder. MSYS2 installs its newest versions. If they differ from `packaging/sources.json`, renew that list, because the published sources must belong to the libraries. Then `python -m tools.sources fetch`, `texts` and `page`.

A development installation keeps the FFmpeg of the PyAV wheel, which contains x264 and x265. Never pass that on as a package. [Why](MEDIA.md)

Check a finished folder: `python -m tests.package <folder>`. After a change of functions or tools, run `python -m tools.docs`.
