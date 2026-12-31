# Verification • v0.1.9.4
python -m tests.volume numbers, line and python -m tests.recording bar, follow. Mouse and keyboard events of Qt, a simulated microphone, no real one.

| Check | Result |
|---|---|
| Volume in decibels in the mix | −60 to +24 dB within 0.05 dB. Clips with 100 % are unchanged |
| Volume line by mouse | drag, fine drag, both ends, several clips, keyframes, moving a clip sideways, locked track, undo, redo |
| Export | a clip lowered by 9 dB is 9 dB quieter in the MP4 within 0.15 dB |
| Recording bar | choose a microphone, gain measured in the file, warning, pause, change with keep, go on or stop, a microphone that refuses, reopened settings |
| Windows of 911 to 1366 pixels, 100 and 150 % scaling | record, pause, time, level and options always reachable |
| View while recording | fixed: no movement. Follow: zoom kept, playhead visible. Fit: up to two hours in fast motion, only zooming out |
| Constant zooming and scrolling during a recording | the voice stays within 0.2 ms |

# Verification • v0.1.9.3
python -m tests.strip peaks, long, draw, cut. Files with synthetic speech, quiet words, breaths, clicks and room noise. One real recording of the owner was measured read-only and drawn from a copy. No microphone was opened.

| Check | Result |
|---|---|
| Measured peaks of WAV | equal to the samples. MP3, AAC and the sound of a film start at the same time |
| Drawn waveform, read from the picture | fits the samples at 7 zoom levels and 3 heights, in stereo, after move, trim, split, volume and reopening |
| Quiet real recording, peak −22.6 dB | 60 % of the height, was 7 % |
| Detection with noise from none to −46 dB | no speech cut. At −46 dB up to 60 ms of a fading quiet word below the noise |
| 30 minutes | read in 4 s with 6 MB, 300 clips |
| Strip Silence by menu, mouse and keys | both modes, two clips, source places, effects, keys, undo, redo, ripple, locked tracks, export |

# Verification • v0.1.9.2
The error of 0.1.9.1 was missed because the test clicked without pointing first, and because an error inside a Qt event did not fail a test. tests.recording now fails on every such error. Its parts mouse_empty and mouse_full point at the whole timeline, then click the microphone button of A1, A2 and A3 and press all recording keys, in Essential, Professional, AI Director and Voice-over. They failed before the correction with the message of the report. The sound card is simulated.

# Verification • v0.1.9.1
**Simulated sound card, no real microphone and no person.** The simulated microphone hears what the simulated speaker plays, so the file must fit the timeline. python -m tests.recording engine, sync, controls, script, voice.

| Check | Result |
|---|---|
| Recorded voice against the timeline | less than 1 ms, also after pause and resume and with a known late device |
| 31 minutes with clocks 90 ppm apart | worst error 6.8 ms, 26 MB more memory. Simulated faster than real time |
| Exported narration | starts within 40 ms of its frame |
| Lowering of the movie | exactly 14 dB as set, none outside, the same from any starting point, 0.6 ms of work per 21 ms of sound |
| Delay of the voice effects | 0 ms, was 25 ms |
| Real clicks and keys in Qt | track buttons, countdown, waveform on the picture, pause, retake, cancel, test, sections, undo and redo |
| Problems | permission denied, silence, too loud, unplugged, lost blocks, full drive, killed process, error in the program, closing while recording |
| Layout | 1366×700 and 1280×650 with script, picture and timeline |

**Regression.** The targeted runs of editing, playback, mixing, export, layout, agents and older effects pass. Two layout runs failed first, because the new panel was too tall for small windows. That is corrected.

# Verification • v0.1.9
Automatic, on the release computer, 2026-12-31. **No person has tested this version.**

**Full regression.** 72 runs. 71 passed at once. rendering gpu failed because the test had no text for the new shader transition. It has one now and passes. Also passed: isolation, failures, recovery, connection, package, professional.

| Acceptance | Result |
|---|---|
| A Blade | tests.blade, 360 of 360 cuts at the shown frame |
| B Shaders | "Shader studies", 12 s: a background, an effect, two transitions and an adjustment layer |
| C 2D | "Sunlight", 9 s. Saved as an asset and used with other words in a second project |
| D Advertisement | "Noctelle", 12 s, 1920×1080, with project, source, film and a video of the recorded edits |
| E Universe | Exported and played from the read-only original. Its checksums are unchanged |
| F Editing | tests.professional: every seventh picture shows the promised source frame. Music is 10.5 dB lower under the voice, fades and narration are measured in the file |
| G Stability | isolation, failures, recovery, connection |
| H Performance | PERFORMANCE_BENCHMARKS.md |
| I Clients | Scripted: the installed Codex app server with an empty profile. **Not done: a session led by a model** |
| J Package | tests.package: moved folder with spaces and umlauts, empty environment, export, starter. **Not a clean computer** |

**About the productions.** The scenes and edits were written by Claude and sent by a script through the real protocol. The names in the recordings come from that script. Stills were reviewed and the scenes changed between drafts.

**Found by these tests and fixed:** dotted blur around small lights, effect assets that refused adjustment layers, two misleading error texts, squashed cards on the start page.

# Verification • v0.1.8
Automatic, on the release computer, 2026-12-31. No person has tested this version.

**Unit and engine.** scenes3d engine and gpu (language, limits, edits, sharp edges at 1920×1080 and 1080×1920, equal pictures on repeat, software and graphics card agree), old_effects (35 effects, largest mean difference 0.65 of 255), fonts, failures (full disk, cancel, refused link, eight hostile scenes, a stranger's project), and the earlier suites: foundation, timing, format, motion, resources, rendering, rendering gpu, gpu, linked, catalog, layout, grade, rig, sequences, splice, codecs, procedural, scrub, automation, dsp, scenes, voice.
**Interface, driven by Qt events offscreen.** coding, workflow, interface (6 parts), panels (3 parts), keys, lanes, bulk, scopes, source, sound, media, monitor, controls, recovery, update, session_video, agents.
**Scripted agents over the real protocol.** desk, connection (sessions, jobs), scene_tool, reach.
**Installed Codex client.** codex_client and codex_scene use the installed app server with an empty profile, no account and no model. It lists 51 tools, builds and edits a 3D scene without a question, keeps working after HoshiFrame restarts with a new key, and gets the end of an export. The registration of the user was not read or changed, and it was not tested together with the windows that were open.
**Productions.** New Year 2027 (18 s, 1080×1920) and Sakura (8 s, 1920×1080) were written by Claude as a script of MCP calls, with stills reviewed and changed between drafts. This is not proof of autonomous creative work. New Year: 540 pictures decoded, none black, sound peak 0.73, reopened and exported again.
**Unchanged originals.** Arcade project and film have their earlier checksums.

Found and fixed on the way: a noise formula that failed while drawing, unchecked private layer fields, facets on large rings, dots of branches that had not grown, a voice test that expected the earlier access default.

# Release verification • v0.1.7
Automated on the release computer, 2026-12-30 and 31. Agent tests start agent.py as a separate process and speak the real protocol.

| Test | Result |
|---|---|
| tests.update | Pass. Repeats the STUDIO import error with the old way of loading, then shows that it cannot happen now. Clicks the real buttons, switches projects, changes access and reconnects |
| tests.production | Pass with a real song. One agent plans, builds, previews, reviews, revises, saves, exports, replays and writes a session video. 35 calls, 72 s, of which 48 s speech recognition |
| tests.reach | Pass. All 51 edit operations through MCP, each with undo and redo |
| tests.desk | Pass. Also plan, limits, time budget, cancel, linked renders, scenes, session video |
| tests.panels, layout, interface, keys, lanes, controls | Pass at laptop sizes, offscreen |
| tests.bulk, source, sound, media, scenes, linked, session_video | Pass. New in this version. No test opens a microphone |
| tests.scopes, effects, gpu, rendering gpu | Pass. 27 effects and 26 transitions agree on both renderers |
| tests.linked blender | Pass with the installed Blender 5.2 in a separate process with factory settings |
| Projects written by v0.1.5 and v0.1.6 | Same pixels in seven sampled frames, files unchanged |
| tests.showcase render | Pass. 192 frames, mean difference 1.82 of 255, limit 6 |
| tests.sustain | Pass. 50 seconds, 318 pictures, no skips, median offset 12 ms |
| tests.codex_client | Pass. The installed Codex program found 50 tools and read the project. It was not asked to edit |

Seen once and not explained: tests.desk ended with a memory error while closing, after one of its own checks had already failed. It has not happened again.

Not run: two-hour playback, a real microphone, an editing session led by a model, and anything that needs a person at the screen.

# Release verification • v0.1.6
Automated on the release computer, 2026-12-30. MCP tests start agent.py as a separate process and speak the real protocol.

| Test | Result |
|---|---|
| tests.production | Pass with a synthetic and a real song. One agent creates, edits, previews, corrects, saves and exports a vertical video, replays its session and reopens the project. 25 calls, 43 s |
| tests.reach | Pass. All 49 edit operations through MCP, each with undo and redo |
| tests.desk | Pass. Access levels, pause, new key, restart, folders, stale revisions, export, cancellation, revocation |
| tests.controls, tests.studio16 | Pass, offscreen. Size, import, sound, timeline, animation, save, export, new Motion Studio controls |
| tests.rendering, rendering gpu | Pass. Both renderers agree, fallback, cancel, nine transitions |
| tests.codex_client | Pass. The installed Codex program found 48 tools and read the project. It was not asked to edit |
| tests.speech, tests.voice | Pass with installed models |
| tests.sustain | Pass. 50 seconds, no skips, median offset 12 ms |
| tests.studio13 | Passed 12 of 13 runs. The one failure is unexplained |
| tests.showcase render | Pass. 192 frames, mean difference 1.82 of 255, limit 6. v0.1.5 measured 1.47 |
| Other focused tests | Pass |

Not run: two-hour playback, throughput, a model-driven Codex or Claude editing session, and anything that needs a person at the screen.

# Release verification • v0.1.5
Automated and offscreen, on the release computer, 2026-12-30.

| Test | Result |
|---|---|
| tests.motion engine, panel | Pass. Easing, styles, groups, camera, typing scripts, eight templates, saved compositions, beats |
| tests.interface (6 parts) | Pass. New parts tools and params cover timeline tools, effect parameters, caption styles and Smooth Zoom |
| tests.gpu, tests.resources | Pass. Graphics card and processor agree, fallback, limits, taking turns |
| tests.external | Pass. Real stdio and HTTP test servers on this computer: approval, secrets, permissions, shutdown, agent path |
| tests.agents | Pass. Events from real edits, exact recordings, damaged files, replay leaves the project alone |
| tests.voice engine, panel | Pass with a stand-in speech program and stand-in downloads |
| tests.voice kokoro, tests.speech | Pass with the installed Kokoro and Whisper models |
| tests.workflow | Pass. MCP, permissions, rollback, export |
| tests.codex_client | Pass. Installed Codex CLI in a temporary profile found 29 tools and read the project status |
| tests.studio13 | Pass at 100%, 125% and 150% scale |
| tests.showcase render | Pass. 192 frames, mean difference 1.47 of 255, the same as v0.1.4 |
| tests.sustain | Pass. 50 seconds, no skips |
| projects, layout, edits, splice, effects, catalog, dsp, grade, rig, sequences, automation, timing, providers, linked, recovery, codecs, scrub, foundation | Pass |

Not run: two-hour playback, throughput, real voice downloads, graphics card speech, third-party MCP servers, and anything that needs a person at the screen.

# Earlier • Release verification • v0.1.4
All runs used generated media, isolated settings and Qt offscreen rendering on one Windows computer. No personal project was opened.

| Test | Result |
|---|---|
| tests.foundation | Pass. Independent split halves, outer fades, linked moves across tracks, overlap rejection, transforms, handles geometry, smooth keys, old rotated clips, phone and photo orientation, H.264 output, fallback, BT.709 and BT.601 tags |
| tests.interface edit | Pass. Partial import failure, drop on a track, live move and trim, snapping, limits, Escape, marquee, clipboard, labels, locks, menus, undo |
| tests.interface layout | Pass, also at 150% scale. Every workspace at 1366 × 768, 1093 × 614, 1920 × 1040 and 1280 × 680, with timeline controls checked inside the window |
| tests.interface handles | Pass. Preview move, resize, rotate, inspector keys, crop, reset, titles |
| tests.interface home | Pass. Export dialog with a missing encoder, covers, recovery file, search, rename, duplicate, relink, pin, remove |
| tests.workflow | Pass. MCP with 22 tools, permissions, stale revisions, rollback, preview and export |
| tests.studio13 | Pass at 100%, 125% and 150% scale |
| tests.showcase render | Pass. 192 frames in 23.5 s, mean difference from the live compositor 1.47 of 255 |
| tests.speech | Pass. Local speech and transcription |
| tests.sustain | Pass for a 30-second run. Median clock offset 12 ms, no skips |
| projects, layout, edits, splice, effects, catalog, dsp, grade, rig, sequences, automation, timing, providers, linked, recovery, codecs, scrub | Pass |

A 0.1.3 project and the Orbital demo were rendered with both versions. Frames without animated scale were identical. Animated scale differed by up to about 1.5 levels of 255 on average, because it is no longer rounded to whole percents.

## Not run for this version
- tests.continuous and the two-hour real-time playback run
- tests.codex_client and tests.throughput
- Playback judged by eye and ear, physical audio devices, hardware encoders on other computers, mixed-DPI monitors and a clean Windows installation

# Historical • v0.1.3 development build

## Verified
The final 16-module regression batch passed on Windows. Run the following using .venv/Scripts/python.exe -m from this checkout. User projects and media were not used. Blank projects and generated media are isolated in temporary directories.

| Test | What was checked |
|---|---|
| tests.projects | One dialog, saved default location, name validation, duplicate rejection |
| tests.layout | v0.1.1 fixture open and resave, panel visibility after reopening, workspace switching. Requires earlier Git history |
| tests.edits | Slip, slide, roll, ripple, duplicate, snapping, gain keys, protection, configuration and cache expiry |
| tests.splice | Source insertion and overwrite, lift and extract, track lifecycle, linked and protected edits |
| tests.effects | Stack execution, wipe, scopes and sample export pixels |
| tests.catalog | 67 visual entries, 25 transitions and 17 audio entries. Every fixture changed. Maximum per-entry mean absolute error vs decoded RGB was 6.565 for visual stacks and 7.276 for transitions on an 8-bit scale. Audio maximum per-entry mean absolute error vs AAC was 0.01402 on normalized samples. Moving cross-dissolve, insufficient handles and three alignments checked |
| tests.dsp | 17 signal changes, limiter ceiling and gated quiet region |
| tests.grade | Normalized LUT import and export, node order, wheel adjustment, known −20 LUFS / −20 dBTP stereo reference |
| tests.rig | Generated glTF skin, two joints, inverse bind matrices, animated elbow and unchanged base vertices |
| tests.sequences | Shared nested video and audio, child edit propagation, cycle rejection and file round-trip |
| tests.automation | Level-triggered music automation, pan keyframes, equal-power envelopes |
| tests.timing | Fractional duration, retime, pitch lock, reverse, hold, split preservation |
| tests.providers | Disposable synthetic DPAPI encryption and decryption. Fixture metadata parsing only, no hosted provider or live endpoint |
| tests.linked | CUDA, forced fallback, proxy generation and switch, 36 tracked feature positions, aligned audio, track locks, 106-minute viewport fit, waveform and thumbnail generation, SRT/VTT and ranged output |
| tests.workflow | Media, keyboard edits, saving, recovery copies, cancellation and decoded 96-frame MP4 with AAC. SDK and Python MCP client, 21 tools, permissions, stale revision, transaction rollback and GUI follow-up |
| tests.codex_client | Installed Codex CLI app-server in an isolated temporary profile. Discovered 21 tools and called get_application_status, checking the project ID. No personal client configuration change, model turn or upload |

## Additional checks
- tests.studio13 on the generated Orbital project exercised seven workspace layouts at 1366 × 768 and Qt scale factors 1, 1.25 and 1.5. Verified SVG buttons, layer keyframes, undo, OBJ/GLB/embedded glTF geometry, eleven oscillators, mixer scan, sequence tabs and reopening. Qt offscreen checks do not replace physical per-monitor DPI or accessibility tests.
- tests.recovery ended the disposable editor child process after timer autosave and reopened the recovered project. Recovery prompt, saved content and original backup verified.
- tests.speech synthesized US English into A2 and transcribed the result into an editable cue with undo. No word alignment, GPU speech or diarization check.
- tests.showcase rendered 192 frames, 960 × 540, 24 fps, eight seconds. Frame 72 compared with the live compositor at 1.43 mean absolute error. Delivery took 20.55 seconds on this run. The integrated loudness scan measured −24.2 LUFS and −13.3 dBTP.
- tests.continuous passed a full unpaced two-hour sequence. A separate real-time run was interrupted after 58 minutes of continuous measurements. See PERFORMANCE_BENCHMARKS.md.

## Scope
The conservative catalog count is 56 visual families, 25 transitions and 16 audio families. The tests check deterministic changes, selected semantics and delivery tolerances. They do not verify every visual style or all parameter combinations. Some workflow decisions remain untested, including manual approval dialogs, third-party clients other than Codex, device changes mid-playback, GPU speech, distribution licenses and clean-machine installation. H.264, HEVC, AV1, vertical and 4K probes on CPU, CUDA and D3D11VA were previously exercised on 0.1.2. The current regression specifically repeated H.264 CUDA and forced CPU fallback. Intel QSV failed earlier on the NVIDIA/AMD laptop.
