# Test report for 0.2.1
2027-01-02, one laptop: Windows 11 Home, Ryzen 7 7445HS, RTX 4050 Laptop, Radeon 740M, 16 GB, in normal use by other programs. All tests are automatic. The results for [0.2.0](#test-report-for-020) are below.

> **Not tested, in addition to the list of 0.2.0 below**
> - The original file of the user who reported a gameplay video that came in as sound only. The fault that was found fits the report, but it is **not confirmed** as the cause.
> - Recordings made by the programs named in [Formats](docs/MEDIA.md#recorders). The files are imitations of theirs, made with FFmpeg.
> - HEVC with the extension of Windows.
> - A session led by an AI model. Codex itself was tested as a client, with fixed calls. Claude Code and Claude Desktop were not.

## Reported problems
| Problem | In 0.2.0 | In 0.2.1 |
|---|---|---|
| A video dropped on or below the sound tracks loses its picture | reproduced, 28 places | 0 places. `tests.importing drop` |
| Registration stops working after another project, a copy, Save As or a restart | reproduced | pass. `tests.connection once` and `sessions` |
| A copy made by an agent cannot be edited by it | reproduced | pass. `tests.connection once`, `tests.desk` |
| Closed projects stay in memory | reproduced, 8 of 8 | pass, 0 of 6. `tests.tidy` |
| A crash on 1 January while a project was changed | not reproduced | The suspected cause is removed. Whether it was the cause is not known |

## Codex
`python -m tests.codex_client`: the installed **Codex CLI 0.154.0** with one registration and one session found all 56 tools, edited, made a working copy and edited it, was refused while a project was open that nobody had allowed, returned to its copy, and continued after HoshiFrame was closed and started again. No account and no AI model was used.

## Recordings
`tests.media_files`, with the FFmpeg of the packages: 15 kinds of recordings import with picture and sound at the right rate, and sound, waveform and picture start at the same place. Eight kinds of files that cannot be read are refused with codec and reason. Conversion was tested with an FFmpeg 9.0.2 of another program on this computer: H.264 High 10 and ProRes to FFV1, H.264 4:4:4 and HEVC to H.264. The originals stayed the same.

`tests.longform`, by the package: a program edits, through the agent connection, a 16-minute 1080p60 recording with two sound tracks.

| Step | Result |
|---|---|
| Import | 2.6 s, second sound track 13.4 s |
| Timeline | 192 clips, 48 captions and layers, pictures, music that gets quieter |
| Answer of `project_context` | 14 ms (middle value) |
| Answer of `batch_operations` | 52 ms (middle value), 645 ms at most |
| Open again | 1.5 s |
| Export of 300 pictures, drawn on the processor | 33.7 s |
| Memory | 520 MB at the start, about 1.1 GB at the end |
| The same 25 searches, previews and edits, 12 times | 921 to 982 MB, 20 MB of it in the second half |

## Setup
`tests.upgrade` installs the published 0.2.0 under a test name, connects two agent programs and updates it: every program file is new, notes and projects stay. When another program uses the files, Setup stops before it changes anything. Removing works with connected agents too.

## Package
With the program, Python and FFmpeg **unpacked from the ZIP**, 20 of 20 passed: codecs (build, write), media_files (recordings, agent), importing (drop, refuse), connection (sessions, once, jobs), desk, tidy, sound, workflow, rendering on the graphics card, recovery, isolation, volume line, recording sync, interface edit and longform. `tests.package` passed too.

## Whole suite
`python -m tools.suite` from source, three tests at a time: **101 of 104 passed**. The other three:

| Test | What happened |
|---|---|
| `rendering gpu` | Ends with a crash in a development installation, in 0.2.0 too. The FFmpeg of PyAV cannot open the encoder of Windows on the main thread and then damages it. With the FFmpeg of the packages it passes |
| `voice` | The first two parts pass. The third needs the optional speech runtime, which is not installed in the folder of the test |
| `external` | All checks pass. Windows reported a fault while the test ended itself. The same fault appears in every run of 0.2.0 |

The suite found two faults of this update before its release, a crash when a project closes and three agent tools that no longer worked. Both are corrected.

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
