# HoshiFrame Studio v0.1.9.4 • voice-over update, local

Branch release/v0.1.9.4. 0.1.9.4: engine/volume.py and volume_ui.py hold the volume line and all decibel values, record_bar.py the recording row and View, which moves the timeline while recording. Projects keep the volume in percent, now up to 1585 (+24 dB). A project with a clip above +6 dB does not open in 0.1.9.3 or older. 0.1.9.3: engine/peaks.py measures the sound of a file once for the timeline and for Strip Silence (engine/silence.py detect and plan, sound_ui.Strip). Silence is found by level alone, so loud noise counts as speech. 0.1.9.2 corrects the hint of the microphone button and the messages of the recorder. Recovery: tags v0.1.9.3, v0.1.9.2, v0.1.9.1, v0.1.9 and checkpoint/pre-0191-e47f655. Nothing was published.

- engine/recording.py: devices, files, alignment and repair, without Qt. record_ui.py: recorder, teleprompter, voice sound. engine/script.py: sections and import. engine/ducking.py: the live rule used by media.mix. engine/dsp.py SETTINGS: exact controls.
- **No real microphone was used in any test.** The owner tests it. Input delay of real devices, Bluetooth and unplugging a real device are therefore not verified.
- Hearing yourself has the delay of the devices and was not tested with real ones.
- Recording runs inside the editor process. A crash ends it, and the file is repaired at the next start.
- Clips with changed speed count as speaking all the time for the lowering rule. Synth notes and nested sequences are not lowered.
- The input level is changed by the program after the microphone. Sound that is too loud in the microphone itself cannot be repaired.

# HoshiFrame Studio v0.1.9 • release candidate, local

Branch release/v0.1.9. Recovery: checkpoint/pre-019-48728a2 and tag v0.1.8. Nothing was published. Restart windows and agent clients that were open before the update once.

## Where new things are
- timeline.py, engine/tools.py: blade. engine/worker.py, render_worker.py: separate processes. ahead.py: playback helpers.
- engine/shaders.py, shader_library.py, shader_ui.py: Shader Studio. engine/flat.py, flat_draw.py, flat_shapes.py, flat_ui.py: 2D graphics.
- engine/library.py, library_items.py, library_ui.py: assets. docs/ASSET_PACKAGES.md: file format.
- bridge/scene_tools.py, creative_tools.py: agent tools. engine/collect.py: portable projects. firststeps.py: start page and guide.
- tools/package.py: portable package. tools/docs.py: function tables. selfcheck.py: check of a computer.

## Known limits in 0.1.9
- Parts that still run inside the editor are listed in SECURITY.md. A driver crash there can end the program. The recovery copy stays.
- Smooth playback of heavy scenes needs about 1.8 GB of free memory for two helpers. With less, one helper or none is used and pictures are dropped. Exports are not affected.
- Effects from old projects without settings run on the processor. A film with such effects plays at 6 to 12 pictures per second on battery. Helpers were tried and did not help.
- Glass bends the finished picture, so letters in front of it can leave a faint copy. There is one mirror plane, glass casts no real shadow, clouds are drawn over transparent objects. Focus is left out while motion blur is on.
- Animated GLB: up to 300,000 corners, no animated materials or cameras. No physics.
- An asset with fixed positions is cut off in a project of another shape.
- A shader approval belongs to the text, not to one graphics card.
- Windows decides which graphics card is used.
- Tested on one computer. Windows 10, Intel graphics and desktop Radeon cards were not tested. No clean computer was available. The package was tested in a moved folder with an empty environment.
- No person has tested this version, and no session was led by a model through Codex or Claude Desktop.

## Before a public release
1. Tests by people, on a second computer.
2. The four open licensing points in THIRD_PARTY_NOTICES.md.
3. A contact address in SECURITY.md.
4. A decision about signing.

# HoshiFrame Studio v0.1.8 • local Windows checkpoint

Branch release/v0.1.8. Recovery: checkpoint/pre-018b-b127056 (first part of 0.1.8), release/v0.1.7 and tag v0.1.7. Nothing was published. Restart windows and agent clients that were open before the update once.

## Where new things are
- engine/scene_language.py: the language, limits and descriptions. scene_shapes.py: geometry, text, models. scene_gl.py: the OpenGL renderer. scenes3d.py: layers, checked edits, revisions, stages. scene_pick.py: selection. scene_templates.py: nine examples.
- coding_ui.py: Creative Coding workspace. bridge/scene_tools.py: scene_3d for agents. engine/typing.py follow(): code animation from a scene.
- engine/fx_old.py: older effects on the graphics card. engine/fonts.py: imported fonts. playback.py Scrub: sound while scrubbing.
- work.py, bridge/session.py, agent.py: jobs, presence and reconnection.
- Decision about the 3D engine: PROCEDURAL_3D.md. Language: CREATIVE_CODING_API.md.

## Known limits in 0.1.8
- A heavy 3D film plays with about 16 of 30 pictures per second. Exports are not affected. Lower the preview quality, or use Preview quality in the 3D view.
- A new revision or a new scene needs up to 2.5 s for its first picture on this computer.
- At one time the 8 most important lights are used and one light casts shadows. Reflections come from the surroundings, not from other objects. No physics, bones or animation inside GLB files.
- The language runs inside the application with limits on steps, depth, amounts and time. It has no files, network, classes or imports. There is no separate process, because no foreign program code is ever run. A crash of the graphics driver can still end the application; the recovery copy stays.
- Custom GLSL shaders, SVG animation and user-made effects were not added. Audio-reactive scenes and templates are there.
- Imported fonts are kept on the computer and not inside the project. On another computer the standard font is used and Check project says so.
- Which graphics card is used is decided by Windows and the driver. The application asks for the fast one and shows the one that is really used.
- Retry keys are safe across restarts for batch_operations and scene_3d, not for other tools.
- Import of an ordinary file again adds a second library entry. Merge duplicates joins them. Linked renders are recognised.
- The Blender MCP server is separate software. HoshiFrame does not depend on it.
- No person has tested this version. All checks are automatic.

## Next
1. Tests by people: Creative Coding by hand, screen readers, small laptop screens, an own song.
2. Faster 3D preview: keep the picture on the graphics card up to the monitor instead of reading it back.
3. Several shadows, reflections between objects, animated GLB.
4. Fonts inside consolidated projects.
5. Checked custom shaders.

# HoshiFrame Studio v0.1.7 • local Windows checkpoint

Work is on branch release/v0.1.7. The previous version is tag v0.1.6, also kept on checkpoint/pre-017-30da053. No remote publication. Use HoshiFrame Studio.lnk or Launch.cmd.

## Where new things are
- build.py: one version in memory, update notice. monitor.py: zoom and overlays. panels.py, workspace.py: panels and layouts. lanes and heights: timeline.py. icons.py, keys: shortcuts.
- engine/bulk.py: changes of many clips. engine/fx_more.py: sixteen effects, names of their shaders start with "fx ". engine/transitions.py: TRAVEL, timed, passes.
- engine/scopes.py: scopes and measurements. sound_ui.py: narration, silence, levels. scenes_ui.py, engine/scenes.py: cuts. engine/lyrics.py: known text on heard times.
- engine/linked.py, integrations/blender_link.py: linked renders. The Blender file is started by the user in Blender, never by HoshiFrame.
- engine/production.py, director.py: plan, reviews and limits. The limit is enforced in Studio.commit for every agent edit. engine/session_video.py: video of a recording.
- engine/passthrough.py: export without encoding.

## Known limits in 0.1.7
- The reference reel exports as fast as in 0.1.6. Its time goes into Python and drawing letters on one processor core. Keeping more graphics surfaces was tried and did not help.
- Effects saved without their own settings keep the old look and run on the processor. Add the effect again to use the graphics card.
- Playback of a heavy vertical layer project at Full drops pictures. Auto does not. There is no audio scrubbing.
- Copying without encoding works for one untouched 8-bit H.264 clip that starts and ends at independent pictures. Mixed timelines are always encoded.
- Scene detection finds hard cuts, not dissolves. Lyrics need recognised words. Whisper Base is weak on songs, and unconfirmed lines are marked as estimated.
- Linked renders are copied when you refresh. HoshiFrame does not start Blender. Alembic, FBX and USD are not read. GLB, glTF and OBJ models below 8 MiB work as before, without their textures and materials.
- Show only this layer affects the monitor. It is not a solo switch per layer in the project.
- Not built: audio-reactive effects beyond layers that react to sound, particle variation, radial gradients, separation of voice and music, more cinematic camera moves than the Camera layer has.

## Next
1. Manual pass on a real screen, and an editing session with a real Codex or Claude conversation.
2. Draw letters and code windows on a second core for faster layer projects.
3. Copying without encoding for unchanged parts of a longer timeline.

# HoshiFrame Studio v0.1.6 • local Windows checkpoint

Work is on branch release/v0.1.6. The previous version is tag v0.1.5, also kept on checkpoint/pre-016-11d71d4. No remote publication. Use HoshiFrame Studio.lnk or Launch.cmd.

## Where new things are
- engine/exporting.py, encoders.py, gpu.py: export pipeline, encoder choice and fallback, graphics card frames.
- engine/format.py: sizes, shapes, frame rates and how layers adapt. bridge/desk.py: agent handlers. bridge/access.py: remembered levels and folders. engine/batch.py: operations, references and errors.
- engine/listen.py: sound analysis and words. engine/review.py: measured problems and previews. engine/typing.py, aim.py: synchronized typing and following cameras. listen_ui.py, motion_extra.py: their controls.
- work.py, services.py: background jobs shared by the interface and agents.

## Known limits in 0.1.6
- Wipes, irises, zooms, spin and other special transitions, and older effects with one amount, still run on the processor.
- Trims are always encoded again. Copying unchanged video without encoding is not implemented. Exports are H.264.
- Tempo is estimated and can be wrong by a factor of two. Words in songs are unreliable. There is no voice and music separation, speaker recognition or chord detection.
- A recorded agent session can be replayed, but not exported as a video.
- Not built: radial gradients, depth atmosphere, particle variation, layer solo or isolate, timeline minimap for layers.
- tests.studio13 failed once in 13 runs for this version, and its message was not kept. It could not be repeated.

## Next
1. Manual pass on a real screen and with a real Codex or Claude conversation.
2. Remaining transitions and older effects on the graphics card.
3. Export of a recorded agent session as a video.

# Earlier status • v0.1.5

Work is on branch release/v0.1.5. The previous version is tag v0.1.4 (afe4fd5) on release/v0.1.4. No remote publication. Use HoshiFrame Studio.lnk or Launch.cmd.

## Where new things are
- engine/gpu.py, engine/fx.py: OpenGL compositor and effects with GPU and CPU forms. engine/resources.py: limits, the shared gate for heavy work, memory checks. performance.py: dialog.
- engine/motion.py, mockup.py, templates.py, art.py: declarative layers, code pictures, templates. motion_ui.py, fields.py: panel. engine/beats.py: beat tracking.
- engine/captions.py: caption styles. browser_fx.py: effect parameters.
- bridge/external.py, external_ui.py: connections to other MCP servers. engine/activity.py, agents.py: differences between states, recordings, cursors and replay.
- engine/voices.json, voices.py, narration.py, voice_worker.py, voice_ui.py: catalog, model files, sentences, worker and window. A new speech engine needs a class in voice_worker.py and a catalog entry.
- Each request that agent.py sends must also be listed in bridge/live.py. tests.external checks this.

## Known limits in 0.1.5
- Only Kokoro speaks. Piper, Qwen3-TTS, Chatterbox, CosyVoice and F5-TTS are listed as not supported. The .ai environment has processor-only PyTorch, so graphics card speech is untested, and there is no ONNX path. Speech runs at about 2.2 times real time, or about 14 minutes for 30 minutes of narration.
- Real model downloads were never run. The installer was tested with a stand-in.
- Older one-amount effects (glow, vignette, grain, chromatic aberration) still run on the processor.
- Caption word timing is estimated from word length.
- Camera zoom enlarges drawn pixels. Compositions cannot hold project images or sequences. Perspective is per layer. There is no 3D scene.
- External servers: no OAuth, resources, prompts, sampling or elicitation.
- Replay shows each recorded state. It does not export a timelapse video. A track that no longer exists is not drawn during replay.

## Next
1. Manual pass on real footage, then a restart-safe installer for the public alpha.
2. GPU speech or ONNX with user approval for the download, then a second speech engine.
3. AI Director planning on top of the existing validated tools.
4. Move the remaining one-amount effects to the graphics card.

# Earlier status • v0.1.4

Work is on branch release/v0.1.4. The previous version is preserved on checkpoint/pre-014-3dab68d. No remote publication. Use HoshiFrame Studio.lnk or Launch.cmd.

The editor keeps the v1 root model and adds optional fields. New in this version are x, y, scale_x, scale_y, uniform, anchor_x, anchor_y, crop_left, crop_right, crop_top, crop_bottom, fit, label and xform. Defaults come from engine/transform.py. xform marks clips that use the new transform order. Never round-trip v0.1.4 projects through an older editor.

## Where things are
- engine/transform.py: placement math shared by the renderer, preview handles and MCP. engine/log.py: error log. engine/encoders.py: encoder choice and fallback.
- timeline.py: timeline, overview and drag drafts. Every drag previews a validated engine edit and commits it as one undo step. stage.py: preview handles. inspector.py: properties.
- workspace.py: declarative layouts. arrange() builds splits first and tabs last, because Qt otherwise tabs the timeline behind another panel. media_ui.py, browser_fx.py, director.py and projects.py hold the browsers, the AI Director panel and project covers.
- studio.py runs exports and proxies, general tasks, and MCP analysis on three separate workers.

## Known limits in 0.1.4
- A single edit in a 600-clip sequence took about 70 to 150 ms. Whole-project validation runs more than once per edit.
- Playback of the layered Orbital demo at 960 × 540 skips frames on the test computer. The preview lowers its resolution to compensate. Compositing runs on the CPU. GPU use is limited to optional decoding and tested hardware encoders.
- Rotation and animated zoom cost more than plain playback. At 1920 × 1080 one rotated clip took about 120 ms per frame, and at the 800-pixel preview about 20 ms.
- Title layers move and resize with handles on the preview, but not on the timeline tracks themselves.
- Effects still use one amount each.

## Scope completed by v0.1.3
- Project tracks with stable IDs, synchronized source insert/overwrite, lift/extract, locks, fit and zoom grips, rate changes, freeze, fractional output, short-clip pitch preservation and proxy creation. Legacy combined video is still readable. Captions, graphical overlays and synth events are separate from range splices.
- Shared preview/export effect stacks, 25 two-clip transitions, windowed DSP, serial grading, stereo mixer and EBU metering. Read the catalogs for limits and counting rules.
- Editable normalized composition layers with shapes, title, strokes, image, glass, animated patterns, CPU-depth-rendered meshes, constrained skin support, basic translation tracking and editable keyframes. JSON Lab operations only. No arbitrary execution.
- 21 MCP tools and a verified read-only Codex app-server connection. Revision-checked writes verified through an independent Python client. Session invalidation on sequence switch is deliberate. Windows user-scoped key storage and explicit loopback metadata requests only.

## Known limits carried over from v0.1.3
No completed production installer, HDR management, arbitrary executable plugins, general shader SDK, multicam, advanced speed ramps, recording and ADR, complete VST3 hosting, IK, imported rig animation clips, full 3D material editor, general object or camera tracking, hosted model calls, stock downloads or persistent semantic index. A short source-handle transition must fit available original footage. Proxy mappings are session-only, source probing can block and disk eviction is not yet automatic. Stateful DSP can have block seams. Keep original files accessible. See the specialist roadmaps for exact next steps.
