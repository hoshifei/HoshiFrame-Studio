# Troubleshooting

| What you see | What helps |
|---|---|
| Windows warns before the first start | The program is not signed. Compare the SHA-256 of the ZIP with the published one. If it differs, do not start it |
| The program does not start | *Start-with-messages.cmd* shows the reason. *Check this computer.cmd* tests every part |
| Playback stutters | Set the monitor to Auto or Half, close other programs, plug in the laptop. Exports are not affected |
| Playback of an old project is slow | Effects from old versions run on the processor. Remove such an effect and add it again |
| "The render process ended" | The export stopped, the editor did not. Export again. If it repeats, turn off the graphics card in the export window |
| A picture is black | Render → Check project names empty ranges and missing files |
| "This video is HEVC" or another codec that is not included | The message says what helps. See [Formats](MEDIA.md) |
| MP4 is not in the export window | Windows N needs the free Media Feature Pack. AV1 and WebM work without it |
| Missing media | Media panel → *Find missing files in a folder* |
| Text looks different on another computer | Import the font there, or use Collect project |
| An agent says HoshiFrame does not answer | Open the project, look at Agent → Assistant Settings. After an update restart both programs once |
| The program closed unexpectedly | Start it again. It offers the recovery copy. The log folder is linked on the start page |

When you report a problem, please add the text of *Check this computer.cmd*. Logs can hold names of folders, so read them before sending.
