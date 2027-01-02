# Troubleshooting

| What you see | What helps |
|---|---|
| Windows warns before the first start | The program is not signed. Compare the SHA-256 of the ZIP with the published one. If it differs, do not start it |
| The program does not start | *Start-with-messages.cmd* shows the reason. *Check this computer.cmd* tests every part |
| Playback stutters | Set the monitor to Auto or Half, close other programs, plug in the laptop. Exports are not affected |
| Playback of an old project is slow | Effects from old versions run on the processor. Remove such an effect and add it again |
| "The render process ended" | The export stopped, the editor did not. Export again. If it repeats, turn off the graphics card in the export window |
| A picture is black | Render → Check project names empty ranges and missing files |
| Only the sound of a video arrived | Version 0.2.0 did this when the video was dropped on or below the sound tracks. Update, or drop it on a V track. In 0.2.1 only Alt while dropping leaves the picture out |
| A video is refused | The window says why. *Details…* shows codecs and decoding, *Convert a copy…* uses an FFmpeg you have. Please do not install codec packs, they do not help here |
| "H.264, High 10" or "High 4:4:4" | Windows cannot decode it. In OBS choose the color format NV12 (Settings → Advanced), or record AV1 |
| "This recording was not finished" | The recorder stopped before it wrote the index. OBS: File → Remux Recordings. Recording to MKV avoids it |
| The microphone of a recording is missing | It is on a second sound track. Right-click the file → *Other sound tracks* |
| "This video is HEVC" or another codec that is not included | The message says what helps. See [Formats](MEDIA.md) |
| MP4 is not in the export window | Windows N needs the free Media Feature Pack. AV1 and WebM work without it |
| Missing media | Media panel → *Find missing files in a folder* |
| Text looks different on another computer | Import the font there, or use Collect project |
| An agent says HoshiFrame does not answer | Start it. The connection comes back by itself, no new registration is needed. After an update restart both programs once |
| An agent says `project_not_allowed` | Open Agent → Assistant Settings and turn on the server for this project. *Always for this project* is enough |
| An agent says `other_project` | Another project is open than the one it works in. Let it call `select_project` |
| An agent says `access_off` | Turn on the MCP server in Agent → Assistant Settings |
| The program closed unexpectedly | Start it again. It offers the recovery copy. The log folder is linked on the start page |

When you report a problem, please add the text of *Check this computer.cmd*. Logs can hold names of folders, so read them before sending.
