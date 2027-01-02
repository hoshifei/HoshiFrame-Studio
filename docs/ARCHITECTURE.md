# Architecture
Python and Qt (PySide6). FFmpeg through PyAV reads and writes media. OpenGL 3.3 draws. There is no server and no browser part.

```
 person ── Qt window (studio.py, timeline.py, *_ui.py) ─┐
                                                        ├─ Studio.commit ─ project value ─ undo, recovery
 agent ── agent.py ══ named pipe ══ bridge/live, desk ──┘         │
                                                       engine.media.Render ─ preview, playback, export
```

| Part | Files | Focused tests |
|---|---|---|
| Project format and edits | `engine/project.py`, `tools.py`, `batch.py`, `bulk.py`, `sequences.py` | foundation, edits, bulk, projects, reach |
| Timeline | `timeline.py`, `strips.py`, `volume_ui.py` | blade, interface, lanes, volume line |
| Window and workspaces | `studio.py`, `workspace.py`, `panels.py`, `inspector.py` | layout, panels, keys, workflow, professional |
| Picture | `engine/media.py`, `gpu.py`, `fx*.py`, `transitions.py`, `grading.py`, `visual.py` | rendering, rendering gpu, gpu, effects, old_effects |
| Playback | `playback.py`, `ahead.py`, `engine/proxy.py` | ahead, scrub, monitor |
| Sound | `engine/dsp.py`, `peaks.py`, `silence.py`, `volume.py`, `ducking.py`, `synth.py` | dsp, strip, volume, sound |
| Recording | `engine/recording.py`, `record_ui.py`, `record_bar.py`, `engine/script.py` | recording |
| 3D | `engine/scene_language.py`, `scene_shapes.py`, `scene_gl.py`, `scenes3d.py`, `coding_ui.py` | scenes3d, coding, rich3d |
| 2D | `engine/flat*.py`, `flat_ui.py` | flat, flat_ui |
| Shaders | `engine/shaders.py`, `shader_library.py`, `shader_ui.py` | shaders, shader_ui |
| Assets | `engine/library*.py`, `library_ui.py` | assets |
| Separate processes | `engine/worker.py`, `render_worker.py`, `engine/exporting.py`, `encoders.py`, `formats.py` | isolation, codecs |
| Agents | `agent.py`, `bridge/`, `cli.py` | connection (sessions, once, jobs), desk, agents, isolation, longform, codex_client |
| Saving | `engine/project.py`, `checkpoints.py`, `collect.py` | recovery, collect |
| Speech, optional | `speech_worker.py`, `voice_worker.py`, `engine/voices.py` | speech, voice |
| Packages | `tools/package.py`, `tools/release.py`, `packaging/` | package |

## Ideas that hold it together
- **A project is a value.** An edit returns a new one. That gives undo, comparison and safe background work.
- **One renderer.** Preview, playback and export use the same drawing code. Effects have a graphics card and a processor version.
- **Processes for risky work.** Exports, playback helpers and first runs of shaders are separate and are ended when they hang. [SECURITY.md](../SECURITY.md) names what still runs inside the editor.
- **Agents are guests.** `agent.py` is a small MCP server that a client starts. It finds the editor through a key file, encrypted by Windows for the account, and talks over a named pipe. The editor checks level, revision and limits for each request.
