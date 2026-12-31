# Test report for 0.2.0
2027-01-01, one laptop: Windows 11 Home, Ryzen 7 7445HS, RTX 4050 Laptop, Radeon 740M, 16 GB. All tests are automatic unless named otherwise.

> **Not tested**
> - The complete movie review, edited by a person from start to end. This planned test has **not** been completed.
> - A clean second computer. The packages ran in new folders with an empty environment on the computer that built them.
> - A real microphone. Every recording test uses a simulated sound card.
> - Import of HEVC (H.265). This computer does not have the extension of Windows. Only the message for that case was checked.
> - Windows N, and export through Intel graphics.
> - Windows 10, Intel graphics, desktop Radeon cards, installation for all users, SmartScreen after a real download.
> - A live session of an AI model with this version, and the clients Claude Code, Claude Desktop, VS Code, Cursor and Antigravity. Registration with Claude was tested with a stand-in program.

## Installer
`python -m tests.installer`, unattended, into a new folder with a space and an umlaut.

| Check | Result |
|---|---|
| Install, Start menu entry, file type, command in PATH | pass, 28 s |
| Open a project with the command of the file type | pass |
| Setup while the editor runs | refuses, the editor stays open |
| Install again over it | pass, 34 s. Old program files go, a note of the user stays. An update from an older public version is not possible yet |
| Remove | pass, 10 s. Shortcut, file type and PATH as before. Project and note unchanged |

## Portable package
`python -m tests.package`: no name or path of the computer inside, only its own Python and libraries used, start page appears, every `hoshiframe` command, and the MCP server with 54 tools.

These tests ran with the program, Python and libraries **unpacked from the ZIP**: codecs (read, write, build), workflow, blade, recovery, collect, rendering on the processor and on the graphics card, isolation, strip cut and peaks, volume line, interface edit, layout and home, recording engine, bar, voice and follow, coding, shader_ui, flat, flat_ui, scenes3d engine, assets, agents, connection sessions, desk, reach, session_video, scene_tool, voice panel, motion, and codex_client. All pass. They use real Qt events for new projects, import, cutting, trimming, waveforms, Strip Silence, saving, reopening and export.

Two needed a second run. `voice panel` stops with a message when less than 1.5 GB of memory is free. `interface home` found a fault: renaming a project failed while another program held its cover picture. That is corrected and has a test of its own.

| Self-check of the package | Graphics card |
|---|---|
| Export with 3D, title and sound | pass |
| Shader, one Full HD picture | 4.8 ms |
| Encoders that really ran | H.264 through Windows on the card and on the processor, AV1 on NVIDIA and AMD, SVT-AV1, VP9, FFV1 |

## Formats
`python -m tests.codecs`, by the package itself. Every export is read again and each picture and the position of a click in the sound are compared.

| Check | Result |
|---|---|
| MP4, AV1 (`.mp4`, `.mkv`, `.webm`), WebM, lossless, WAV, FLAC | pass, with and without the graphics card where both exist |
| Cancel, wrong endings, old names, missing codecs of Windows | pass |
| H.264 in MP4, MKV, MOV and MPEG-TS, read through Windows | The same pixels as an independent FFmpeg 9.0.2, 120 of 120 pictures. 12 random jumps were right, except in MPEG-TS, where FFmpeg itself is not exact |
| AAC read through Windows | The same position, no gap |
| ProRes, E-AC-3, HEVC | refused with a message that names the codec |
| Contents of the FFmpeg libraries | No encoder or decoder for H.264, HEVC and AAC besides those of Windows, no x264, x265, OpenH264 or LAME |

Times and quality of real projects: [PERFORMANCE_BENCHMARKS.md](PERFORMANCE_BENCHMARKS.md).

## Agents
Programs, not AI models, made these calls. `workflow`, `agents`, `desk`, `reach` and `connection sessions` cover import, edits, coding, effects, saving, export, the recording of agent sessions and taking access away. The installed **Codex CLI 0.154.0** connected to the package, found all 54 tools and made one read-only call, without an AI model.

## Source
`scripts\setup-dev.ps1` in a new folder: 78 s. `scripts\test.ps1`: all passed, 86 s.

Also passed with the new codecs, from source: foundation, projects, timing, dsp, catalog, interface, scrub, media, resources, scenes, linked (engine, editor, gpu), strip, volume, recording engine, sync, voice, follow and bar, shaders, professional, production, connection jobs, desk, failures, session_video, external, reach, old_effects, panels, keys, lanes, bulk, scopes, update, ahead, monitor, fonts, controls and creative_tools. `scripts\setup-dev.ps1` and `scripts\test.ps1` were measured one day earlier.

`tests.rendering` failed once while other programs used the computer, because three pictures did not arrive within its time limit. It passed in every later run.

Older reports: [docs/history](docs/history/TEST_REPORT_0.1.md).
