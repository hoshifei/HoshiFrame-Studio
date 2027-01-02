# v0.2.1 • Imports and agent connections
**Fixed: recordings that arrived as sound only.** A video dropped on a sound track or below the tracks lost its picture without a word. It keeps it now, linked and in step. Alt while dropping takes only the sound.

**Fixed: registration of agents.** One registration works for all allowed projects, after restarts, for copies, Save As and renaming. Access to one project is enough. Agents stay with their project until they choose another one.

**Fixed: memory.** A closed project gives its memory back, and Python's garbage collector runs only on the interface thread.

**Fixed: smaller things.** Projects made from recordings with a varying frame rate get the nominal rate. The start of sound and picture inside a file is respected. Cover pictures are not videos. Long GIFs play.

**File details, clear refusals, conversion.** What a file contains, what can be read, why not, and ways on, with a report to share. A copy can be converted with your own FFmpeg.

**Sound tracks.** Further tracks of a recording can be added in step with the clip.

**Setup.** An update also works while Codex or Claude is open. It closes the small connection program of the old version first, and stops before any change when another program uses the files.

**Agents.** 56 tools: new are `duplicate_project` and `select_project`. Errors have a code, a kind and a next step. The status explains the access.

# v0.2.0 • Public alpha
The first version that is prepared for the public.

**Installer and portable package.** For Windows x64, without administrator rights and without Python. Start menu, `.hoshiproject` files, unattended installation, and an uninstaller that keeps projects and settings.

**Command line.** `hoshiframe --version`, `--doctor`, `--open` and `mcp setup` for Codex and Claude.

**Agents.** A clearer message when access is only given for the open project. The connection program of the package needs no development folder.

**About.** Help → About shows version, license and the license texts.

**Export formats.** MP4, AV1, WebM, lossless FFV1, WAV and FLAC with a short explanation of each. The list shows what this computer can really do, and a missing format says what helps. Old settings and calls with `libx264` or `h264_nvenc` still work and make an MP4.

**H.264 and AAC through Windows.** The program no longer contains codecs for H.264, HEVC and AAC. It uses those of Windows, also on the graphics card. See docs/MEDIA.md.

**No longer readable.** Apple ProRes, DNxHD, E-AC-3, DTS, TrueHD and Windows Media. HEVC needs an extension of Windows. A clear message names the codec. AAC sound of exports ends at 192 kbit/s instead of 320.

**Fixed.** Renaming a project failed when another program held its cover picture.

**Changed.** The package has its own, smaller FFmpeg under the LGPL. Unused parts of Qt are no longer installed.

**Documents.** Rewritten for the public. Older plans and reports are in `docs/history`.

**Not done.** The complete movie-review test by a person. See DEVELOPMENT_STATUS.md.

# v0.1.9.4 • Volume line, recording bar and calm timeline
**Volume line.** Drag the line on a sound clip, from −60 to +24 dB and silence. Shift for fine steps, Alt+click for keyframes, several clips together, reset and exact values in dB. A red edge and a message warn when a clip would distort.

**Recording bar.** One row above the tracks with microphone, level, gain, warning, record, pause and time. The large workspace is no longer needed for narration. Changing the microphone during a recording asks first.

**View while recording.** Fit entire timeline, Follow playhead or Fixed view. Your own zoom and scrolling always win, and the view stays when you stop.

# v0.1.9.3 • Waveforms and Strip Silence
**Fixed.** Quiet recordings looked like a flat line, because the waveform had a linear height. It is in decibels now. In a wide view it also skipped most of the sound of long files. Now every sample counts.

**Waveforms.** Measured once for each file, in the background, and kept on this computer. Left and right on tall tracks. A file that cannot be read says so.

**Strip Silence.** Replaces Remove silence. Several clips, red marks on the waveform, automatic level, presets, close gaps or original timing. Every part of the speech is its own clip.

# v0.1.9.2 • Microphone button fix
**Fixed.** Pointing at the microphone button of an audio track showed "Something went wrong ('record')". The hint of the new button was missing.

**Clearer.** Messages of the recorder also appear in the status bar when the Voice-over panel is hidden. A fault during a recording turns the microphone off, keeps what was said and tells what to do. Faults no longer show a single word from the source.

# v0.1.9.1 • Voice-over recording
**Record on the timeline.** A microphone button on every audio track, countdown, live waveform, level with warning, pause, retake, cancel and own keys. Replaces the small recording window. Recordings go straight to the drive, up to three hours, and survive a crash.

**In time.** The voice is placed by the time the sound card reports, and long recordings are kept in step with the playback.

**Script.** Teleprompter with sections, Sinhala and other scripts, speed, size and import.

**Voice sound.** Exact controls for noise reduction, gate, equalizer, compressor, de-esser, voice level and limiter, with presets that listen to the room. Other sound can get quieter while the voice speaks, as a live rule.

**Fixed.** Noise reduction delayed a clip by 25 ms, also in older projects. Finding silence failed on audio tracks added later and was limited to two minutes. It now takes an hour.

**Compatibility.** Projects that use the script, exact sound controls or lowering should not be opened in 0.1.9 or older. They would be refused or sound different.

# v0.1.9 • Creative expansion and release candidate
**Cutting.** The blade cuts exactly where its line is, at every zoom and next to snapping points, on all unlocked tracks with Shift and one side of a pair with Alt. Ctrl+Shift+K cuts everything at the playhead.

**Safer.** Exports, playback of heavy scenes and trials of new shaders run in processes of their own. When one of them fails, the editor stays open.

**Smoother.** Heavy 3D projects play with several processes. A 3D film that showed 16 of 30 pictures per second shows about 29 with enough free memory.

**2D graphics.** Vector shapes, letters, charts, counters, morphing, motion paths and safe SVG import from a short text or by hand.

**Shader Studio.** Effects, backgrounds, transitions and 3D materials of your own, with controls and keyframes, checked before they run.

**3D.** Glass, mirrors, soft shadows from three lights, land, clouds, haze, particle forces, animated GLB models, smooth camera changes, rounder and cleaner depth of field.

**Assets.** A library of 97 original assets with search, favorites, values to change, your own assets and checked packages. Effects also go onto adjustment layers.

**Projects.** Collect a project with its files and fonts into one folder that works on another computer. First steps for new users.

**Agents.** 54 tools, layouts for code windows, measured playback, session videos with a title. Fewer questions about folders.

**Package.** A portable folder with starter, license texts and a check of the computer.

**Compatibility.** Projects of earlier versions open unchanged. Blurred parts of 3D scenes with focus look a little smoother. Projects with new layers should not be opened in older versions.

# v0.1.8 • 3D from code
**3D scenes.** A new layer, 3D Scene, is written in a short safe language and drawn on the graphics card at the full size of the export, with transparency. Boxes to real 3D letters, curves, extrusions, GLB, glTF and OBJ with textures, metal, glass and glow, lights with shadows, several cameras, motion blur, depth of field, fireworks and up to one million particles. It stays an editable layer. The older Procedural 3D layers keep working and no longer stop at 1280 pixels.

**Creative Coding workspace.** Code editor, 3D view, objects, properties, keyframes, console and revisions. Works fully by hand.

**Code and animation together.** Each scene keeps its revisions. A Code layer can type the scene in time with it, or show how it was made while the picture grows with the text.

**Agents.** New tool scene_3d: guide, check, create, read, objects, edit, listen, file. 51 tools. Full Editing Access is the initial choice. Session videos show the changed lines of code.

**Reliability.** One registration survives restarts, new keys and project changes. Exports always report their end. Closing during an export leaves no half file and keeps a recovery copy. Refused links leave no copies. A linked render of 600 pictures takes 15.8 s, before 40.6 s.

**Speed.** 35 older effects moved to the graphics card with the same look. Glow, vignette and grain at 1080p take 13.7 ms, before 212.9 ms.

**More.** Import TTF and OTF fonts for 2D and 3D text. Hear the sound while scrubbing (Sound menu).

# v0.1.7 • Professional editing and creative experience
**Fixed.** The STUDIO import error. A window that stayed open during an update loaded new parts of the program into the old one. All parts now load at the start, and an open window tells you when a new version is on disk. Restart windows that were open before this version once. Also: leftover panel tabs over the monitor, cut-off text on small screens, and a clip meter light that went out too soon.

**Preview.** A paused picture is drawn at the exact pixels of the monitor. Zoom from 5 to 800 percent, playback in full, half, quarter or eighth resolution, safe margins, full screen and playback information. None of it changes an export.

**Window and timeline.** Panels can be moved, floated, collapsed, maximized and saved as layouts. Keyframe lanes, track heights, zoom to the selection, fade handles, icons with their names on request, and an editor for keyboard shortcuts.

**Many clips at once.** Add, change, remove or toggle effects, copy and paste attributes, transitions at every cut, speed, color and sound for a whole selection, in one undo step.

**Effects.** Sixteen effects with their own controls, all on the graphics card with an equal processor version. All 26 transitions run on the graphics card and have direction, speed curve, soft edge, motion blur and a choice for short sources. Accurate scopes in their own panel.

**Media and sound.** Source range slider, narration recording, silence removal, level matching, find missing files, merge duplicates.

**Links and transparency.** Renders from Blender or other programs stay linked: numbered copies, refresh, earlier versions, event markers and real transparency. HoshiFrame never runs a script of an imported file.

**Agents.** AI Director shows the plan, reviews with time and item, and your limits for preview size, revisions and minutes. A recorded session can become a video, drawn from the edits and never from your screen. 50 MCP tools.

**More.** Scene detection, lyrics matched to recognised words, LRC files, export of an unchanged clip without encoding, one layer shown alone.

**Compatibility.** Projects from 0.1.5 and 0.1.6 open unchanged and look the same. Projects with new effects, transition options, linked renders or transparent video should not be opened in older versions.

# v0.1.6 • Performance and autonomous editing
**Faster.** Exports composite, convert color and encode on the graphics card, with reading, drawing, sound and encoding in parallel. The 45-second reference reel takes about 20 seconds instead of 18 and a half minutes. Ordinary footage uses hardware decoding. Dissolves, dips, Flash, Push and Slide are blended on the graphics card.

**Agents.** 48 MCP tools: projects, size and frame rate, media, sound analysis, transcription, previews, project check, playback, panels, live recording, saving, checkpoints and export. Access levels are Read Only, Edit with Review and Full Editing Access. They can be remembered for a project or for all projects. Changing the level or restarting HoshiFrame no longer breaks a running agent. Errors now reach the agent with their explanation.

**Added.** Size, shape and frame rate button above the preview. Folder import and drop, audio-only import, Exports panel, Analyze audio, Transcribe, Check project. Typing synchronized to sound, camera that follows code lines or the cursor, code looks, adjustment layers, layers that react to sound.

**Fixed.** The speech model no longer repeats words over loud music. Agents can undo a new sequence. Label and overlap errors say what is allowed.

**Compatibility.** Projects from 0.1.5 open unchanged. Projects that use camera targets, code looks or adjustment layers should not be opened in 0.1.5.

# v0.1.5 • Performance and creative tools
**Faster.** Rotation, scaling, layered clips and new effects are composited on the graphics card, with an automatic processor fallback. Editing long timelines validates only what changed. Performance modes limit preview size, caches, threads and background work. Exports, proxies, speech and analysis take turns.

**Added.** Motion Studio with eight templates, typing scripts, groups, camera, easing curves and saved compositions. Beat detection, beat snapping and pulses. Eleven effects with their own parameters and keys, Smooth Zoom transition and seven caption styles. Title editing on the timeline, magnetic editing, range clearing and custom tool keys. External MCP server manager. Live agent cursors, tasks, history, session recording and replay. Voice Studio with sentence cache, persistent worker and model manager. MCP has 29 tools.

**Fixed.** Layers can be split at the playhead. Failed graphics card work falls back without losing the frame. Agent requests that the editor did not know are now covered by a test.

**Compatibility.** Projects from 0.1.4 open unchanged. Older effects with one amount keep their look until you choose Use separate controls. Projects that use new layer types should not be opened in 0.1.4.

# v0.1.4 • Foundation and interface
**Fixed.** Exports default to H.264 (libx264) and move to the next working encoder when the chosen one cannot start. Color conversion uses the matrix and range that the file declares, and exports carry BT.709 or BT.601 tags. Splitting keeps only the outer fades and gives each half its own keys. Phone video rotation and photo EXIF orientation are applied in preview, proxies, thumbnails and export. Linked audio and video stay aligned on any track. New edits cannot cover another clip on the same track. One bad file no longer stops an import. Clip decoders close with their renderer. Agent batches are rejected when their revision is stale. Effect favorites no longer overwrite the recent project list on Windows. Tabbed panels no longer hide the timeline after a workspace change. Stills can be stretched past their nominal length.

**Added.** Position, separate width and height scale, anchor, crop on each side, fit/fill/original framing, keys for all of them with fractional interpolation, and on-screen handles. Live clip moves and trims, snapping, marquee and modifier selection, clipboard, clip labels and menus, per-track heights, persistent scrollbars, zoom and overview. Essential, Professional and AI Director workspaces, with specialized workspaces under Advanced. Real project covers, project management on Home, media browser, title presets, effect previews and favorites. Error log and readable notifications. transform_clip brings MCP to 22 tools.

**Compatibility.** Projects from 0.1.3 open unchanged. Their clips keep the earlier rotate-before-effects order until a new transform property is edited. Animated scale is now fractional, so those frames differ slightly from 0.1.3.

# v0.1.3 • Development
Added source range edits, nested sequences, proxy creation, pitch lock, fractional rates, callback-clock playback and timeline overview grips. Introduced the shared filter catalog, serial grading, mixer automation, animated glass and mesh layers, point tracking, synth events and bounded Lab recipes. Expanded MCP to 21 tools. Added demo generation, launcher project selection and recovery verification. See TEST_REPORT.md for coverage.

# v0.1.2 • Development
One-step creation, first-video match, rendered covers, updated docks and toolbar, virtual timeline, linked edits, media tiles, live scrub fix, GPU preview, export ranges, additional effects, shortcut presets, editable captions, optional local speech and 18 MCP tools. See TEST_REPORT.md.

# v0.1.1 • Development
Protected track edits, additional trim modes, gain automation, bounded preview reuse, audio timing, ordered FX, four scopes, tested encoder selection, project-specific MCP setup, review mode, sampled context, skills and reversible silence cutting.

# v0.1.0 • Development
Initial local project model, native dashboard and editing shell, multitrack CPU playback and rendering, clip controls, limited keyframes, grade presets, live opt-in MCP bridge and generated-media integration suite.
