<div align="center">

# ✦ HoshiFrame Studio

**Create freely. Edit intelligently.**

An open-source, local-first video editor for Windows with a timeline, native 2D, 3D and shader coding, voice-over recording, and optional AI editing through MCP.

**v0.2.1 · Early public alpha** · [Download](../../releases) · [Quick start](docs/QUICK_START.md) · [Changes](CHANGELOG.md) · [Report a problem](../../issues)

![The Professional workspace with the Noctelle project](media/app-professional.webp)

</div>

> [!WARNING]
> **This is alpha software.** It was tested on one Windows 11 laptop, mostly by automatic tests. The planned test in which a person edits a complete movie review has **not** been done. Keep copies of important projects. See [status](DEVELOPMENT_STATUS.md) and [test report](TEST_REPORT.md).

## Why it exists
Editing, motion graphics, shaders and 3D usually live in different programs. HoshiFrame Studio puts them on one timeline, as layers that stay editable. It works on your computer, without an account and without telemetry. AI agents can use the same operations as you, if you allow it. Nothing needs them.

## What it does
- **Edit.** Many tracks, blade, ripple, roll, slip and slide, source monitor, transitions, effects, color, scopes, captions, nested sequences, proxies, linked renders.
- **Speak.** [Record narration](docs/VOICE_OVER.md) on the timeline with a teleprompter, measured waveforms, a volume line in decibels, Strip Silence that makes separate clips, voice clean-up, and a movie that gets quieter under the voice.
- **Make with code.** [3D scenes](PROCEDURAL_3D.md), [vector graphics and charts](docs/2D_GRAPHICS.md) and [shaders](docs/SHADERS.md) from short texts, or by hand with handles and fields. The [language](CREATIVE_CODING_API.md) is interpreted by the editor and cannot reach files or the network.
- **Reuse.** 98 original [assets](docs/ASSET_LIBRARY.md), and your own.
- **Keep.** Recovery copies, checkpoints, portable projects. Exports run in a process of their own.
- **Export.** MP4 (H.264) for everything, AV1, WebM (VP9), lossless FFV1, WAV and FLAC, on the graphics card where possible. [All formats](docs/MEDIA.md)
- **Work with agents.** 56 [MCP tools](MCP_SETUP.md) for Codex, Claude and other clients, with access levels, visible work, pause and undo.

| Creative Coding | Essential |
|---|---|
| ![Creative Coding workspace with a planet, its code and its objects](media/app-creative-coding.webp) | ![Essential workspace with an animated chart](media/app-essential.webp) |

*Pictures of the real application, version 0.2.0.*

### Made with it
| Film | What it is | How it was made |
|---|---|---|
| [Creating a Universe with Code](media/universe.mp4) | 3D scene and code, 22 s | An AI agent (Codex) worked through MCP after a written brief |
| [Noctelle](media/noctelle.mp4) | Advertisement for an invented perfume, 12 s | A prepared script of MCP calls, written with Claude. Not a live AI session |
| [Shader studies](media/shader-studies.mp4) | Own effects and transitions, 12 s | A prepared script of MCP calls |
| [Sunlight](media/sunlight.mp4) | Animated chart, 9 s | A prepared script of MCP calls |

Everything in these films, also the sound, was generated inside HoshiFrame Studio.

## Install
**Windows x64.** Download from [Releases](../../releases):

- **Installer** `HoshiFrame-Studio-0.2.1-Windows-x64-Setup.exe`: no administrator rights, Start menu, opens `.hoshiproject` files, proper uninstaller.
- **Portable** `HoshiFrame-Studio-0.2.1-Windows-x64-Portable.zip`: unpack and start `HoshiFrame Studio.exe`.

Neither needs Python, Git, an account or, after the download, the internet. The files are **not signed**, so Windows SmartScreen may warn. Compare the SHA-256 with `SHA256SUMS.txt` first. [All details](INSTALLATION.md)

### System requirements
Windows 11 x64 (Windows 10 was not tested), 8 GB of memory (16 GB recommended), a graphics card with OpenGL 3.3 (without one a slow software renderer is used), 0.4 GB for the program. There are **no** Linux or macOS versions. [Tested hardware](docs/HARDWARE.md)

## AI agents
An agent can install HoshiFrame Studio and connect itself with documented commands:

```powershell
hoshiframe --version
hoshiframe --doctor
hoshiframe --open "C:\Videos\My film.hoshiproject"
hoshiframe mcp setup --client codex     # or: claude
hoshiframe mcp status
```

One registration is enough for all projects, copies and restarts. Access stays off until a **person** turns it on in the editor, and access to one project is enough to edit it. No tool can start a microphone. See [MCP setup](MCP_SETUP.md) and [editing with an agent](docs/AGENT_EDITING.md).

## Developers
```powershell
git clone https://github.com/hoshifei/HoshiFrame-Studio.git
cd HoshiFrame-Studio
powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1
powershell -ExecutionPolicy Bypass -File scripts\run-dev.ps1
```
Windows x64 and Python 3.14. [Build and tests](docs/BUILD.md) · [Architecture](docs/ARCHITECTURE.md) · [Extending](docs/EXTENDING.md) · [Contributing](CONTRIBUTING.md) · [For coding agents](AGENTS.md)

## Known limits
- No person has finished a long project with this version. Real microphones, Bluetooth and unplugging one were not verified by the automatic tests.
- Heavy 3D scenes drop pictures during playback on a laptop. Exports are not affected.
- Apple ProRes, DNxHD, E-AC-3 and DTS files cannot be imported, nor H.264 in 10 bit or 4:4:4. HEVC needs an extension of Windows. No HDR, multicam, VST or third-party code plugins.
- Local voices and speech recognition need a separate, manual [setup](INSTALLATION.md#optional-speech).
- The full list is in [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).

## Help
[Editing](docs/EDITING.md) · [Voice-over](docs/VOICE_OVER.md) · [Formats](docs/MEDIA.md) · [Keys](KEYBOARD_SHORTCUTS.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) · [Privacy](docs/PRIVACY.md) · [Security](SECURITY.md)

Found a problem? [Open an issue](../../issues/new/choose) with the text of *Check this computer.cmd*. Want to help? Reports from other computers are the most useful thing right now.

## License
Copyright © 2026 Hoshifei (Roberrydev) and contributors. HoshiFrame Studio is free software under [GPL-3.0-only](LICENSE). `agent.py` alone is also offered under Apache-2.0. Libraries keep [their own licenses](THIRD_PARTY_NOTICES.md). H.264 and AAC are done by Windows and are not part of the program. [Licenses and patents of formats](docs/MEDIA.md#licenses-and-patents). It comes without any warranty.
