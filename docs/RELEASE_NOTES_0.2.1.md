**An update for imports and agent connections.** Still an early public alpha. Please keep copies of important projects.

## Fixed
- **A recording arrived as sound only.** Dropping a video on a sound track, or on the empty area below the tracks, placed only its sound and said nothing. Now the picture always comes along, linked and in step. Hold **Alt** while dropping if you want only the sound.
- **Agents had to be registered again and again.** One registration now works for every project you allow, after restarts, for copies, Save As and new names. Older registrations keep working.
- **"Always for all projects" is no longer needed.** Access to the open project is enough for all normal editing.
- **Edits cannot land in the wrong project.** If you open another project during a task, the agent is stopped until it chooses a project itself.
- **Memory was never returned when a project closed.** Now it is. The cleanup also stays on the interface thread, because on another thread it can damage memory.
- Recordings with a varying frame rate (ShadowPlay) no longer give a new project an odd rate such as 43.
- Sound that starts earlier or later than the picture inside a file is placed exactly.
- Music files with a cover picture are imported as sound.

## New
- **File details and decoding** in the media menu: codecs, frame rate, pixel format, what can be read and why not, with a report to share that holds no names or folders. For agents: `manage_media diagnose`.
- A file that cannot be read says why, and offers ways on. H.264 in 10 bit or 4:4:4 is no longer called damaged.
- **Convert a copy** with an FFmpeg of your own, if you have one. Nothing is downloaded, and you agree each time.
- A second sound track, such as the microphone in OBS or ShadowPlay, can be added in step.
- GIFs, MPEG-TS and some more file types can be imported.
- `duplicate_project` and `select_project` for agents, and errors that say what to do. [Editing with an agent](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.1/docs/AGENT_EDITING.md)

## Download
| File | For |
|---|---|
| `HoshiFrame-Studio-0.2.1-Windows-x64-Setup.exe` | Installer, no administrator rights needed |
| `HoshiFrame-Studio-0.2.1-Windows-x64-Portable.zip` | Unpack and start |
| `HoshiFrame-Studio-0.2.1-Corresponding-Source.zip` | Source of the GPL and LGPL libraries. Not needed to use the program |
| `SHA256SUMS.txt` | Check sums |

**Upgrade from 0.2.0:** save, close HoshiFrame Studio and start the new Setup. Projects and settings stay. Then restart Codex or Claude once. If you turned access off and on for each project before, choose *Always for this project* once.

The files are **not signed**, so Windows SmartScreen may warn. Compare the SHA-256 first, and see [INSTALLATION.md](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.1/INSTALLATION.md).

## Please tell us
A user reported that a gameplay video came in as sound only. We found and fixed the fault above, which fits that report, but we do not have the file. **If it still happens:** right-click the file in the media list → *File details and decoding* → *Copy report*, and put the text in an [issue](https://github.com/hoshifei/HoshiFrame-Studio/issues).

## Known issues
- **Not readable:** Apple ProRes, DNxHD, E-AC-3, DTS, TrueHD and Windows Media. H.264 in 10 bit, 4:2:2 or 4:4:4. HEVC needs *HEVC Video Extensions* from the Microsoft Store.
- A clip plays the first sound track of a file. Others are added as sounds of their own.
- No person has finished a long project with this version. The test with a 16-minute recording was done by a program.
- Tested on one Windows 11 laptop with NVIDIA and AMD graphics. Not on Windows 10, Intel graphics or a clean second computer. [Test report](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.1/TEST_REPORT.md) · [All limits](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.1/DEVELOPMENT_STATUS.md)

H.264 and AAC are done by your Windows, as in 0.2.0. The packages contain no codec for them. [Formats and licenses](https://github.com/hoshifei/HoshiFrame-Studio/blob/v0.2.1/docs/MEDIA.md)

License: GPL-3.0-only. Made by Hoshifei (Roberrydev) and contributors.
