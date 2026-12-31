**An early public alpha.** Please try it, keep copies of important projects, and tell us what breaks.

HoshiFrame Studio is an open-source, local-first video editor for Windows, with a timeline, native 2D, 3D and shader coding, voice-over recording and optional AI editing through MCP. No account and no telemetry.

## Download
| File | For |
|---|---|
| `HoshiFrame-Studio-0.2.0-Windows-x64-Setup.exe` | Installer, no administrator rights needed |
| `HoshiFrame-Studio-0.2.0-Windows-x64-Portable.zip` | Unpack and start |
| `HoshiFrame-Studio-0.2.0-Corresponding-Source.zip` | Source of the GPL and LGPL libraries. Not needed to use the program |
| `SHA256SUMS.txt` | Check sums |

The files are **not signed**. Windows SmartScreen may warn. Compare the SHA-256 first, and see [INSTALLATION.md](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/INSTALLATION.md).

## What is in it
- **Editing:** tracks, blade, ripple and roll, transitions, effects, color, scopes, captions, nested sequences, proxies, recovery
- **Voice-over:** recording on the timeline, teleprompter, waveforms, volume line in dB, Strip Silence, clean-up, lowering of other sound
- **Creative Coding:** 3D scenes, vector graphics, charts and checked shaders, with 98 original assets
- **Export:** MP4 (H.264 and AAC), AV1, WebM (VP9 and Opus), lossless FFV1, WAV and FLAC, on the graphics card where possible
- **Agents:** 54 MCP tools with access levels, pause and undo. Off until a person turns them on. No tool can start a microphone
- **New in 0.2.0:** installer, portable package, `hoshiframe` command line, documents for the public, and six export formats

## Connect an agent
```powershell
hoshiframe mcp setup --client codex
hoshiframe mcp setup --client claude
```
Then turn on access in Agent → Assistant Settings. [MCP setup](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/MCP_SETUP.md)

## Known issues
- The planned test in which a person edits a complete movie review has **not** been done.
- Recording was only tested with simulated sound cards. Please try a short recording first.
- Heavy 3D scenes drop pictures during playback on laptops. Exports are not affected.
- **Not readable:** Apple ProRes, DNxHD, E-AC-3, DTS, TrueHD and Windows Media files. HEVC (many iPhones) needs *HEVC Video Extensions* from the Microsoft Store. Windows N needs the free Media Feature Pack for MP4.
- Local voices and speech recognition need a manual setup from source.
- [All limits](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/DEVELOPMENT_STATUS.md)

**Tested on** one Windows 11 laptop with NVIDIA and AMD graphics. Not on Windows 10, Intel graphics or a clean second computer. There are no Linux or macOS versions. [Test report](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/TEST_REPORT.md)

## Formats and licenses
H.264 and AAC are encoded and decoded by your Windows. The packages contain no codec for them. Microsoft's notices for H.264 speak of personal and non-commercial use, so check your situation if you earn money with films. [Formats, licenses and open questions](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/docs/MEDIA.md)

## Help
Report problems under *Issues* with the text of *Check this computer.cmd*. Contributions are welcome, see [CONTRIBUTING.md](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.0/CONTRIBUTING.md). Security problems: *Security → Report a vulnerability*.

License: GPL-3.0-only. Made by Hoshifei (Roberrydev) and contributors.
