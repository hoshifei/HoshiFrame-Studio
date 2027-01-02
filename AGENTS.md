# Guide for coding agents
For work **on** the source. To install or operate the editor, see the last section.

## Commands
```powershell
scripts\setup-dev.ps1                                   # .venv with the pinned packages
.venv\Scripts\python.exe studio.py                      # start the editor
.venv\Scripts\python.exe -m tests.<name>                # one test, exit code 0 and PASS
scripts\test.ps1                                        # short set
.venv\Scripts\python.exe -m tools.suite --jobs 3        # the whole suite, in parallel
.venv\Scripts\python.exe -m tools.docs                  # after a change of scene functions
.venv\Scripts\python.exe -m tools.privacy               # before every commit
```
At most two or three tests at a time. They need memory and a graphics card.

## Never
- Open a microphone, except from a button or key that a person pressed. Only `Recorder.begin`, `resume` and `test` do it. Never add an agent tool for it. Tests inject a simulated one and set `HOSHI_TEST=1`.
- Use `eval`, `exec` or Python objects for scene texts. `scene_language.Machine` interprets them, and each function needs a limit.
- Start a download, a voice installation, an external server or a script of an imported file without the consent of a person.
- Give agents access, or weaken the checks in `bridge/access.py`.
- Touch real settings or projects of a user in a test. Set `LOCALAPPDATA` to a temporary folder and use a `QSettings` file.
- Commit media, models, keys, projects or paths of a computer.
- Invent measurements, waveforms or test results.
- Put a codec for H.264, HEVC or AAC, or x264 and x265, into a package. Windows does that work. Read [docs/MEDIA.md](docs/MEDIA.md) before you touch `packaging/ffmpeg`.

## Rules
- `engine/project.py` owns the format. Projects are values: change them only through `edit` and the operations, never in place. New fields are optional, so old projects keep their look.
- Preview and export share one renderer. Test both. An effect needs a graphics card version and a processor version with the same look.
- Every agent edit ends in `Studio.commit`. An agent tool is a function in `agent.py` with a handler in `bridge/desk.py` or `live.py`, and errors are `ToolError`. A tool that changes something belongs to the idempotency list in `bridge/live.py`. A new edit operation needs an entry in `engine/batch.py` and a case in `tests.reach`.
- Work that can crash or hang goes through `engine/worker.py`. Heavy work takes its turn through `engine.resources.heavy`. A shader is drawn only after `shaders.trial`.
- `engine/streams.py` chooses the streams of a file and its time zero. Every reader asks there, so picture, sound and waveform agree. A video whose picture cannot be read is an error with a reason, never a sound file. `timeline.landing` keeps the picture wherever a video is dropped.
- An agent works in one project (`Live.aim`) until it calls `select_project`. Never move it silently. A project made by an agent goes through `desk.adopt`. Errors an agent can act on are `bridge.problems.Problem`.
- A closed window is emptied by `tidy.release`. Do not use an editor after `close`, and never walk through all children of a window with `findChildren`: a part that Qt removed by itself then ends the program. Only `tidy.Collector` runs the garbage collector.
- All modules load at the start (`build.load`), so an update on disk cannot mix versions.
- Formats and encoders are listed only in `engine/formats.py`. Show a format only when it really works here. `tests.codecs` checks reading, writing and, for packages, the contents of FFmpeg. Tests make their clips with `tests/clips.py`.
- People see volume in dB, projects keep percent. Convert only with `engine/volume.py`. Waveforms come only from `engine/peaks.py`.
- Built-in assets are original and work in an empty project.
- Interface tests point before they click, and fail on every error inside a Qt event.
- Use UTF-8. Texts of the interface are short and in plain English.

## Map
[Architecture](docs/ARCHITECTURE.md) names the parts and the focused tests of each. [Status](DEVELOPMENT_STATUS.md) lists known limits. Older notes are in `docs/history`.

## Install and operate the editor
1. Download Setup and `SHA256SUMS.txt` from [Releases](https://github.com/hoshifei/HoshiFrame-Studio/releases), compare the SHA-256, and ask the person before you install.
2. Unattended installation: [INSTALLATION.md](INSTALLATION.md#installer).
3. `hoshiframe --doctor`, then `hoshiframe mcp setup --client codex` or `claude`. Once, not for each project.
4. Ask the person to turn on access: [MCP_SETUP.md](MCP_SETUP.md). You cannot do this step. Access to the open project is enough. Then read [docs/AGENT_EDITING.md](docs/AGENT_EDITING.md).
