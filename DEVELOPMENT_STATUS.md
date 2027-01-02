# Status of 0.2.1
**Early public alpha.** Useful for trying out and for short projects with copies. Files of 0.2.x may still change.

## Not done yet
- **The movie-review test.** A person was to edit one complete, long movie review with narration. It has not been completed. Long real projects are therefore unproven.
- Real microphones, Bluetooth headsets and unplugging a device. The automatic tests simulate the sound card.
- Any second computer, Windows 10, Intel graphics, desktop Radeon cards, ARM.
- A session led by an AI model through this version. The MCP tests use a program as client.
- An independent security review and a signature.

## State of the parts
| Part | State |
|---|---|
| Timeline editing, titles, color, transitions, saving, recovery, export | Works in tests, needs use by people |
| Voice-over, waveforms, volume line, Strip Silence | Works with simulated sound cards |
| Creative Coding: 3D, 2D, shaders | Works, some limits below |
| Agents through MCP | Works with a test client |
| Export formats, H.264 and AAC through Windows | Works in tests |
| Installer and portable package | Works in tests, update from 0.2.0 included |
| Reading recordings, file details | Works with imitated files of common recorders |
| One registration, project choice, working copies | New in 0.2.1 |
| Local voices and speech recognition | Optional, set up by hand, only from source |

## Known limits
- Smooth playback of heavy 3D needs about 1.8 GB of free memory. Otherwise pictures are dropped. Exports are not affected.
- Effects of very old projects without settings run on the processor and play slowly.
- Export: MP4, AV1, WebM, lossless FFV1, WAV and FLAC in 8 bit. No HDR, ProRes or HEVC export.
- Import: no ProRes, DNxHD, E-AC-3, DTS, TrueHD or Windows Media, and no H.264 in 10 bit, 4:2:2 or 4:4:4. HEVC only with the extension of Windows, which was not tested. [Formats](docs/MEDIA.md)
- Questions about patents of video formats are described, not settled. [Details](docs/MEDIA.md#licenses-and-patents)
- A clip plays the first sound track of a file. Further tracks become sounds of their own.
- Converting a copy needs an FFmpeg program of the user.
- The report of one user that a gameplay video came in as sound only was not confirmed with the original file. The fault that was found and fixed fits it.
- No multicam, VST, third-party code plugins or OAuth for external servers.
- 3D: one light casts shadows, one mirror plane, no physics, no animated materials in GLB files.
- Clips with changed speed count as speaking all the time for the lowering of music.
- Silence is found by level alone. Loud noise counts as speech.
- A crash of a graphics driver inside the editor can end it. The recovery copy stays. [What runs where](SECURITY.md)
- The interface is in English only.

Next steps: [ROADMAP.md](ROADMAP.md). Older notes: [docs/history](docs/history/README.md).
