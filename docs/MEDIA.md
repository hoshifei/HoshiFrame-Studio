# Video and sound formats
What HoshiFrame Studio reads and writes, who does the work, and what is known about licenses and patents.

## Export
| In the export window | File | Video | Sound | Who encodes |
|---|---|---|---|---|
| **MP4 — Maximum Compatibility** | `.mp4` | H.264 | AAC, up to 192 kbit/s | Windows, on the graphics card or the processor |
| **AV1 — High Quality** | `.mp4` `.mkv` `.webm` | AV1 | Opus | NVIDIA (RTX 40 or newer), AMD (RX 7000 or newer), otherwise SVT-AV1 on the processor |
| **WebM — Web Video** | `.webm` `.mkv` | VP9 | Opus | libvpx on the processor |
| **Lossless — Professional Intermediate** | `.mkv` | FFV1, 8 bit 4:2:0 | FLAC | Processor |
| **WAV — Uncompressed Audio** | `.wav` | none | PCM, 24 bit, 48 kHz | Processor |
| **FLAC — Lossless Audio** | `.flac` | none | FLAC, 24 bit, 48 kHz | Processor |

Choose **MP4** for YouTube, phones and for giving a film to other people. The list shows a format only when this computer can make it. A graphics card is used only after it really encoded a test, and the export report names the encoder that ran. If the card fails, the processor does the work.

AMD cards write AV1 in some sizes with wrong borders, for example 1920×1080. HoshiFrame then uses SVT-AV1.

## Import
| | |
|---|---|
| Read by Windows | H.264, AAC (LC). HEVC (H.265) when *HEVC Video Extensions* from the Microsoft Store is installed |
| Read by HoshiFrame | AV1, VP8, VP9, FFV1, Huffyuv, Ut Video, Motion JPEG, QuickTime Animation, v210, Theora, MPEG-1, MPEG-2, MPEG-4 Part 2, H.263, Cinepak. Opus, Vorbis, FLAC, ALAC, WavPack, MP3, MP2, AC-3, PCM |
| Files | MP4, MOV, MKV, WebM, AVI, MPEG-TS, MPEG-PS, MXF, OGG, WAV, FLAC, MP3, M4A, AIFF |
| **Not read** | Apple ProRes, DNxHD and DNxHR, E-AC-3, DTS, TrueHD, VC-1 and Windows Media. Development versions before 0.2.0 could read them |

A file with another codec gives a message with its name and a way out. Nothing on your drive is changed. Convert it once with a program of your choice, for example to H.264, AV1 or FFV1.

**Windows N** needs the free *Media Feature Pack* (Settings → System → Optional features) for H.264 and AAC. Everything else works without it.

## How it is built
```
file ─ PyAV ─ FFmpeg 9.1, own build ─┬─ containers, filters, open codecs (SVT-AV1, dav1d, libvpx, libopus …)
                                     ├─ h264_mf, hevc_mf, aac_mf ─ Windows Media Foundation ─ codecs of Windows
                                     └─ av1_nvenc, av1_amf ─ driver of the graphics card
```
[packaging/ffmpeg](../packaging/ffmpeg) holds the recipe (`build.sh`), one patch and `mfdec.c`, the decoder side for Media Foundation. Everything is off first and only named parts are turned on. The result is seven libraries under the LGPL-2.1-or-later, without x264, x265, LAME or other GPL parts.

**There is no encoder and no decoder for H.264, HEVC or AAC in the packages.** What remains are parts that read headers and packet borders, so that a file can be handed to Windows, and a few small arithmetic routines that VP8 and older MPEG decoders share with H.264. `python -m tests.codecs build` asks the finished libraries, and `python -m tests.package` does the same with a finished package.

Qt Multimedia only plays sound here and uses the Windows plugin. Its FFmpeg plugin is not in the packages. Pillow reads pictures and contains codecs for JPEG, JPEG 2000, WebP and AVIF (still pictures, with AV1).

A development installation with `pip` contains the complete FFmpeg of the PyAV project instead, with x264 and x265. HoshiFrame uses the same encoders there. Such a folder must not be passed on as a package.

## Licenses and patents
This is a summary of what was found, not legal advice, and not a statement that any format is free of patents.

| Part | What is known | What stays open |
|---|---|---|
| H.264 and AAC through Windows | HoshiFrame does not ship these codecs, it calls those of Windows. Firefox [plays video the same way](https://support.mozilla.org/en-US/kb/audio-and-video-firefox). Patent pools license the [maker of the product that contains the codec](https://www.via-la.com/licensing-2/avc-h-264/) | Calling a Windows function does not settle patents by itself, and Microsoft gives no promise about it to HoshiFrame. Notices of Microsoft for H.264, for example in the [Windows App](https://learn.microsoft.com/en-us/legal/windows-app/windows-app-license-terms), cover **personal and non-commercial use**. If you earn money with films, check your situation |
| HEVC through Windows | Needs an extension that you get from Microsoft. Reading only | As above |
| AV1 | [Royalty-free patent license](https://aomedia.org/license/) of the Alliance for Open Media | Sisvel runs a [patent pool](https://sisvel.com/licensing-programmes/audio-and-video-coding-decoding/video-coding-platform-av1) and asks makers of consumer devices for fees. The Alliance disagrees. It is not fully clear how the pool sees free software alone |
| VP9 | Patent grant of Google with libvpx | Sisvel has a similar pool for devices |
| Opus | [Royalty-free licenses](https://opus-codec.org/license/) of its makers | Others have claimed patents |
| FFV1, FLAC, PCM, Vorbis | Open formats, no claims known to us | Nobody can rule out claims |
| MPEG-4 Part 2 (reading only) | The last patent of the pool [is reported as expired](https://meta.wikimedia.org/wiki/Have_the_patents_for_MPEG-4_Visual_expired_yet%3F) in July 2026 | A pool need not hold every patent |
| MPEG-1, MPEG-2, MP3, AC-3, H.263 (reading only) | Formats from the 1990s | Not checked country by country |
| NVIDIA and AMD encoders | Only open headers (MIT) are used. The encoder is in the card and its driver | |

No patent license was bought, and none is passed on to you. Whoever passes HoshiFrame on or uses it commercially should check the rules of their country.
