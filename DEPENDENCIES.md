# Dependencies
`requirements.txt` pins every package, also the indirect ones. The Windows packages contain exactly these. Versions, licenses and origins of a finished package are in its `licenses/INVENTORY.md`.

| Needed directly | For |
|---|---|
| PySide6_Essentials, PySide6_Addons, shiboken6 | Window, playback device. WebEngine and PDF are not used |
| av | Access to FFmpeg |
| numpy, pillow | Pictures and sound |
| sounddevice | Sound output and microphone |
| mcp | Connection for agents |
| pywin32 | Named pipe and Windows encryption |

All others are needed by `mcp`. Build only: Inno Setup 6. Optional speech: [SPEECH_DEPENDENCIES.md](SPEECH_DEPENDENCIES.md).

The packages replace FFmpeg inside PyAV with the own build of `packaging/ffmpeg`, which has fewer codecs, see [Build](docs/BUILD.md) and [Formats](docs/MEDIA.md).
