# Feature roadmap • updated for v0.1.7
Done in v0.1.7: exact preview, flexible panels, bulk changes, sixteen effects, all transitions on the graphics card, linked renders with transparency, AI Director plan, session videos, scene detection. Next: see DEVELOPMENT_STATUS.md.

Done in v0.1.6: graphics card export, complete MCP workflow, lasting access, sound analysis, synchronized typing, following cameras, adjustment layers. Next: see DEVELOPMENT_STATUS.md.

Done in v0.1.5: GPU compositing, effect parameters, Motion Studio foundation, beat tools, external MCP servers, live agent view, Voice Studio. Next: see the end of DEVELOPMENT_STATUS.md.

# Earlier roadmap • v0.1.3, updated for v0.1.4
Next after v0.1.4: move compositing to the GPU behind the shared renderer, validate only what an edit changed, typed effect controls, titles as timeline tracks, then the AI Director planning layer on the existing edit engine.

Use STUDIO_FEATURE_GAP_ANALYSIS.md for the 141 scoped rows and acceptance checks. FEATURE_GAP_ANALYSIS.md is the historical 92-entry baseline.

1. **A • Reliability and editorial.** Run the new frame-progress clock harness through uninterrupted two-hour playback on a dedicated host. Recheck device sleep and output changes. Add on-disk proxy quotas and eviction with ownership records, cancellation for probing, mixed-rate migration, independent audio/video vertical scroll, general grouping, source stream mapping, adjustment tracks, multicam and speed ramps. Add range editing fixtures across multiple linked tracks, transitions, compound layers and nested clips.
2. **B • Effects.** See EFFECTS_CATALOG.md, TRANSITIONS_CATALOG.md and AUDIO_EFFECTS_CATALOG.md. Expand the single-amount schema to typed controls, versioned preset migration, searchable presets and preview tiles. Add motion sampling, tracked masks and cut handles on retimed material. Extend deterministic tests to multiple resolutions, alpha, extreme values and long audio.
3. **C • Finishing.** Use COLOR_ROADMAP.md and SOUND_ROADMAP.md. Prioritize linear-light processing, uninterrupted audio state, calibration, mixer routing and reproducible scans.
4. **D • Canvas and Motion.** See CANVAS_ROADMAP.md. Expand the supported glTF subset, camera controls, skeletal editing, layered drawing and path tools.
5. **E • VFX, Lab and agents.** See MOTION_VFX_ROADMAP.md. Prioritize robust track correction, script isolation, consent for connector traffic, local provider verification, persistent media indexing and an SDK with a small typed surface. Cloud provider inference, external asset libraries and unrestricted plug-ins are not enabled.
6. **F • Release.** Audit shipped native libraries and assets, test a clean Windows install and removal, crash recovery, keyboard accessibility and high-DPI mixed displays. Current package remains a developer source build.
