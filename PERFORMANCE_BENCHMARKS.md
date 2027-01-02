# Performance • v0.2.1
Both packages in turns on the same laptop, 2027-01-02, two runs each. File: 1080p60 H.264 with a varying frame rate.

| | 0.2.0 | 0.2.1 |
|---|---|---|
| Read the facts of a file | 129, 131 ms | 135, 124 ms |
| Jump to a picture | 72, 72 ms | 77, 83 ms |
| Read 240 pictures in a row | 440, 481 ms | 438, 480 ms |
| Measure the waveform | 39, 38 ms | 37, 41 ms |
| Draw one picture on the processor | 10.9, 10.9 ms | 10.7, 11.4 ms |
| Memory after 8 changes of the project | grows with each one | stays the same |

A jump takes about 5 to 10 ms longer. The rest is equal within the normal spread. Exports use the same encoders as 0.2.0.

# Performance • v0.2.0
Same laptop, on mains, 2027-01-01. 1080p at 30 pictures per second, one export at a time, standard quality. Every export ran in a new process. The time includes the start of the program. 0.1.9.4 was measured on the same day, in turns with 0.2.0.

| Export | Pictures | 0.1.9.4, NVENC | 0.2.0, MP4 through Windows | 0.2.0, AV1 on NVIDIA |
|---|---|---|---|---|
| Universe | 660 | 22.8 s | 24.0 s | 24.7 s |
| Arcade | 1350 | 23.4 s | 24.4 s | 22.8 s |
| Noctelle | 360 | 14.7 s | 17.4 s | 15.7 s |

So an MP4 takes 4 to 18 % longer than before. AV1 on the graphics card takes between 3 % less and 8 % more time than the old MP4. Each value is one run. Runs differ by a few seconds: the same MP4 exports took 27.3, 27.5 and 18.6 s earlier that day, when another program had just used the graphics card.

| | 0.1.9.4, NVENC | MP4, Windows | AV1, NVIDIA |
|---|---|---|---|
| Pictures per second while exporting (Universe, Arcade, Noctelle) | 31, 62, 27 | 30, 59, 23 | 29, 64, 26 |
| File in MB | 34.9, 52.5, 19.3 | 34.8, 70.8, 19.1 | 21.8, 36.9, 12.2 |
| Processor cores used on average | 1.1 to 1.2 | 1.0 to 1.1 | 1.1 to 1.2 |
| Memory, highest | 503 to 531 MB | 265 to 295 MB | 556 to 577 MB |
| Graphics card, average | 20 to 37 % | 22 to 27 % | 21 to 33 % |
| Video memory of the whole computer, highest | 0.7 to 1.2 GB | 0.5 to 1.0 GB | 0.7 to 1.2 GB |

| Noctelle with the processor as encoder | Time | File | Cores | Memory |
|---|---|---|---|---|
| H.264, Windows | 16.0 s | 18.0 MB | 1.9 | 573 MB |
| VP9, libvpx | 17.9 s | 13.1 MB | 2.8 | 577 MB |
| AV1, SVT-AV1 | 19.1 s | 9.3 MB | 3.2 | 1068 MB |

**Checked in the files:** the number of pictures is right in all of them, and the sound starts at the same sample as in the old version. Compared with the old version in small gray pictures, the difference is above 51 dB (PSNR). In MP4 files the sound can end up to 21 ms after the picture, because AAC works in blocks.

**Quality of the encoders** against the uncompressed picture, 240 pictures of Noctelle, SSIM in dB, higher is better: x264 22.3, NVENC H.264 22.8 (both old), Windows on the graphics card 23.1, Windows on the processor 22.0, AV1 NVIDIA 22.8, SVT-AV1 21.9, VP9 21.8. The AV1 and VP9 files are 30 to 40 % smaller by design.

# Performance • v0.1.9
Same computer as below, **on battery at 50 %**, so the processor ran at about 70 % of its speed. All values are measured unless marked. 1080p at 30 pictures per second, NVENC, full quality.

| Export | Pictures | Time | Baseline |
|---|---|---|---|
| Universe | 660 | 18.7 and 21.5 s | 21.1 s |
| Arcade reference | 1350 | 20.9 and 21.6 s | 19.2 s (without start of the program) |
| New Year 2027, native 3D, 1080×1920 | 540 | 22.3 s | 21.0 to 23.9 s |
| Earlier New Year film with old effects | 600 | 30.8 to 33.7 s | 29.9 s. v0.1.8 on the same battery: 34.7 s |
| Noctelle, glass and three soft shadows | 360 | 12.7 and 13.7 s | new |
| Two minutes of 640×360 footage, 25 shots, four sounds | 3570 | 18.8 s | new |

| Playback, 960 wide, full quality | Shown per second | Dropped |
|---|---|---|
| Universe | 28.7 | 0 of 259 |
| Noctelle | 29.2 | 0 of 264 |
| New Year 2027, one helper because 1.9 GB were free | 17.7 | 99 of 259 |
| New Year 2027 earlier on mains, two helpers | 29.6 | 0 |

| Other | Value |
|---|---|
| Text of the perfume scene to objects | 33 ms |
| Check of a shader with trial in its process | 50 to 65 ms, the first one 2.3 s |
| Video memory during playback | up to 0.6 GB in use on the card |
| Portable package | 324 MB, build 30 to 40 s |
| Processor and memory per export process | not measured in this run |

# Performance • v0.1.8
Ryzen 7 7445HS, RTX 4050 Laptop 6 GB, 16 GB. One export at a time, NVENC, full quality.

| Export | Pictures | Time | Rate | Memory | Video memory |
|---|---|---|---|---|---|
| Arcade reference | 1350 | 19.2 s without start of the program (21.4 to 21.7 s with it in 0.1.7) | 70 | 513 MB | 1.1 GB |
| New Year 2027, native 3D, 1080×1920 | 540 | 21.0 to 23.9 s | 23 to 26 | 521 MB | 0.8 GB |
| Sakura, native 3D, 1920×1080 | 240 | 14.1 s | 17 | not measured | not measured |
| Orbit, older 3D layer | 240 | 21.3 s | 11 | 474 MB | 0.4 GB |
| Earlier New Year film from Blender pictures | 600 | 29.9 s | 20 | 522 MB | 0.5 GB |

The New Year film took 34.5 s before unchanged objects were reused. The pictures are the same. One processor core is the limit, the graphics card is used 22 to 28 %.

Previews at 1920: plain 7.1 ms, two layers 11.7 ms, glow with vignette and grain 13.7 ms (212.9 ms before). Playback of the New Year film without the automatic quality: about 16 of 30 pictures per second at 540 and at 1080 wide.

3D engines compared with one picture of 1080×1920 with transparency, delivered to Python: own OpenGL 22.8 ms, page with WebGL 189.6 ms and 842 MB. The first picture of the own renderer needs 2.5 s.

# Performance • v0.1.7
Same computer as below. All values are measured, one export at a time.

Reference reel, 1350 frames, alternating runs on the same day: v0.1.6 21.7, 22.1 and 21.7 s, v0.1.7 21.7 and 21.4 s. No difference. The 20.3 s below were measured on another day. Processor 1.2 cores, graphics card 22 to 28% on average, video memory up to 1.2 GB, file 52.5 MB.

1080p footage, frames per second, including start-up:

| Scene | v0.1.6 | v0.1.7 |
|---|---|---|
| Nothing changed (100 to 150 frames) | 106 to 113 | 126 to 132 |
| Smooth Zoom | 2.7 | 59 |
| Whip Pan | 7.4 | 57 |
| Push | 59 | 56 to 58 |
| Glitch, Iris Round, Liquid Distortion | not measured | 56 to 58 |
| Sharpen, Pixelate, Vignette with settings | not measured | 97 to 108 |
| Liquid Glass, Light rays | new | 87, 104 |
| Sharpen, Pixelate, Vignette without settings (old look, processor) | not measured | 6, 29, 17 |

The first export after a start also creates the graphics context, about 1.3 s.

Playback for five seconds in a 1080p window: footage at Full had no dropped pictures at about one processor core. The reference reel at Auto had none at 0.41 cores, and at Full 19 of 132. Paused pictures are always at full detail.

Four scopes take 17 ms, before 41 ms. A change of 300 clips takes less than 3 s. A session video at 1280 × 720 is written at about 50 frames per second on the processor.

# Performance • v0.1.6
Ryzen 7 7445HS, RTX 4050 Laptop 6 GB, Radeon 740M, 16 GB memory. All values are measured.

Reference reel, 1350 frames, 1080 × 1920, 30 fps, with sound:

| | v0.1.5 | v0.1.6 |
|---|---|---|
| Export | 18 min 31 s (reported by the agent that made it) | 20.3 s |
| Speed | 1.22 fps | 66 fps |
| Encoder | libx264 | h264_nvenc |
| File | 90.8 MB | 53.0 MB |
| Match to the drawn frames (PSNR, 5 frames) | 41.3 to 44.0 dB | 41.9 to 44.8 dB |

Average GPU load 31%, encoder peak 76%, video memory peak 1.2 GB, about 1.3 processor cores. Stages overlap: drawing 19.4 s, sound 3.8 s, encoding 2.3 s. The sound is identical. Without a graphics card the reel runs at about 3.5 fps.

Ordinary 1080p footage, frames per second:

| Scene | v0.1.5 | v0.1.6 |
|---|---|---|
| Trim | 24.6 | 43 to 77 |
| Color and vignette | 13.9 | 38 to 56 |
| Two layers with color | 12.4 | 42 to 45 |
| Animated zoom and rotation | 15.8 | 72 to 74 |
| Title over video | 25.9 | 73 to 76 |
| Dissolve | 14.6 | 25 |
| Ten-minute timeline | 25.7 | 191 |

Short runs of 80 to 100 frames include start-up, so they vary. The ten-minute row measured 1800 frames now and 300 before. Transitions other than the nine on the graphics card were not made faster.

# Performance • v0.1.5
Test computer: Radeon 740M graphics, 16 GB memory. Milliseconds per frame at 640 / 960 / 1920 pixels. Reproduce with `-m tests.benchmark <demo folder>`, and add `--cpu` for the processor path.

| Scene | v0.1.4 | v0.1.5 |
|---|---|---|
| Plain clip | 2.4 / 3.8 / 8.5 | 2.0 / 3.3 / 7.2 |
| Rotated | 15.4 / 31.4 / 125.9 | 3.0 / 8.0 / 23.0 |
| Animated zoom | 9.9 / 16.5 / 50.2 | 4.7 / 10.4 / 25.3 |
| Two layers | 24.9 / 33.7 / 88.9 | 19.3 / 29.6 / 39.0 |
| Blur | 16.9 / 35.3 / 131.5 | 4.3 / 13.1 / 28.9 |
| Color | 13.1 / 29.6 / 111.5 | 3.6 / 15.4 / 27.7 |
| Orbital demo | 53.2 / 105.5 / 107.9 | 23.7 / 47.5 / 46.1 |
| Older glow, vignette and grain (processor) | 27.4 / 57.2 / 212.8 | 20.0 / 43.4 / 168.8 |

The last row uses unchanged code, so about 20% of each difference can come from the computer being less busy in the later run. Results of both paths differ by at most 0.74 of 255 on average.

One edit in a 600-clip project: 47.5 ms before, 12.3 ms now. Recording an agent edit there: under 2 ms.

Real-time playback, 320 × 180 at 6 fps for 50 seconds: 290 frames, no skips, median clock offset 12 ms.

Speech, Kokoro on the processor: 46.1 s of audio in 21.2 s (2.2 times real time). First start 14 to 19 s, one changed sentence about 1.2 s, everything cached 0.1 s. Two workers reached 2.9 times real time and need 1.3 GB more memory, so they run only in Performance mode with over 6 GB free.

# Earlier • Playback and rendering • v0.1.3

## Two-hour fixture
tests.duration generated a single moving H.264 source at 160 × 90, 6 fps, and silent stereo AAC at 48 kHz. It is not a short clip placed at the far end of an empty timeline. A demux and decode pass took 3.93 seconds and returned 43,200 video frames and 337,500 AAC frames with both streams ending at 7,200.0 seconds.

tests.continuous processed all 43,200 composite frames in sequence and checked the moving bar at every frame. It mixed and checked all 345,600,000 stereo sample frames. Elapsed time 256.47 seconds. This test runs unpaced, without a physical audio sink.

## Real-time test and interruption
The initial blocking-write run showed over one second of error relative to its original estimated audio anchor around minute 26. That estimator cannot distinguish an actual output delay from a stale anchor. Playback now uses the reported DAC presentation timestamp at each callback with a bounded producer queue. See [sounddevice stream timing](https://python-sounddevice.readthedocs.io/en/latest/api/streams.html).

The replacement Qt harness had a continuous interval of 3,485.01 seconds (58 min 5 s). It presented 20,902 frames with no reported skips, empty callbacks or output underflows. Median callback-to-frame clock offset was 12.13 ms, maximum 103.26 ms. Peak working set 172,158,976 bytes, accounted preview frame cache 50,284,800 bytes. Offsets compare image delivery with the scheduled audio timeline, not sound measured at a speaker or screen latency. This is a low-resolution fixture and not a performance guarantee for 4K.

The next log intervals jumped by approximately 908 and 2,947 seconds. The old wall-time stop condition expired before reaching the final frame. The cause of the interruptions is unconfirmed. Neither original nor revised real-time run proves uninterrupted two-hour playback. No percentage improvement or acoustic drift figure is defensible. Subsequent harness changes check frame progress and report scheduling gaps. A short retest passed. Repeat on a dedicated awake system before certifying.

## Decode and conversion
tests.throughput ran 900 conversions from 1920 × 1080 H.264 at 30000/1001, repeating 180 frames with seeks, to 800 × 450 RGB Pillow images. Includes decoder startup, CPU transfer and resize. Results are machine-specific. NVIDIA counters are device-wide sampled maxima, not process totals. Another low-resolution test was running.

|Path|Frames/s|Process CPU s|Samples|Peak GPU %|Peak decoder %|Peak GPU memory MiB|
|---|---:|---:|---:|---:|---:|---:|
|CPU|192.2|15.91|3|0|0|0|
|CUDA|112.2|13.28|17|14|23|110|
|D3D11VA|92.1|17.88|21|39|39|72|

CPU remains the default. Hardware acceleration is available for compatible sources but was slower for these conversions. tests.timing rendered 90 frames at 30000/1001 in 3.003 s of media time. A 440 Hz input measured 293 Hz after stretching at two-thirds speed and 440 Hz with pitch lock.

## Smart Context
On the final synthetic four-second mixed sequence, 12 samples took 66.88 ms cold and 0.60 ms on identical cached input. One unchanged revision summary was 189 bytes and three detailed calls returned 3,347 bytes of serialized content. These are different outputs. No model API was used or billed and no actual token savings were measured.

## Reproduction
Run from the checkout using .venv/Scripts/python.exe with -m tests.duration PATH_TO_NEW_MP4 7200, then -m tests.continuous PATH_TO_MP4 and -m tests.sustain PATH_TO_MP4 PATH_TO_NEW_JSONL 7200. Use only this synthetic fixture. The harness plays audio and assumes exactly 6 fps. Use tests.throughput separately for conversion measurements. The fixture can be regenerated and is excluded from the source ZIP.
