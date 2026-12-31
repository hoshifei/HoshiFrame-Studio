# Editing workflow audit • v0.1.2

92 scoped capabilities across 13 categories. Partial 37 · Complete 12 · Missing 39 · Unverified 3 · Not applicable 1.

Projects 6 · Media 8 · Monitors 8 · Timeline 12 · Editing 13 · Workspace 5 · Effects 8 · Color 5 · Audio 9 · Speech 5 · Delivery 5 · Automation 5 · Collaboration 3

Each status describes support for the specific operation in the row. Complete means tested for that scope, partial means narrower coverage, and unverified means further testing is needed. This is a prioritized workflow comparison, not exhaustive product parity. The reference column links to official material. HoshiFrame-specific assistant rows use the protocol reference, not a claim about Adobe. Effort estimates describe remaining engineering. Numbers refer to FEATURE_ROADMAP.md.

License codes indicate review gates for the suggested resource. Study means independently implement the behavior. GPL refers to Qt's GPL option. Codec requires inspecting the exact native builds, modules means verify each MLT component, and weights requires model and voice checks in addition to the runtime. See OPEN_SOURCE_RESEARCH.md.

|Category|Feature|Reference|Behavior|Support|Importance|Effort|Needs|Candidate|License gate|Phase|
|---|---|---|---|---|---|---|---|---|---|---|
|Projects|New project|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Create a named folder and file without a second prompt|Complete|High|Low|Qt / JSON|Qt|GPL|Regression|
|Projects|Sequence matching|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Match dimensions and integer cadence on first video|Partial|High|Medium|Qt / JSON|Qt|GPL|1|
|Projects|Project templates|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reuse a complete bin and sequence structure|Missing|High|Medium|Qt / JSON|Qt|GPL|1|
|Projects|Recent media|[Shotcut](https://shotcut.org/features/)|Search and sort saved projects with rendered covers|Partial|High|Medium|Qt / JSON|Qt|GPL|1|
|Projects|Autosave|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Protect changes using a recovery sidecar|Partial|High|Medium|Qt / JSON|Qt|GPL|1|
|Projects|Project consolidation|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Collect used assets and handles for transfer|Missing|High|Medium|Qt / JSON|Qt|GPL|1|
|Media|Project bins|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Group footage hierarchically|Missing|High|Medium|Media index / demux|PyAV|Codec|2|
|Media|File import|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Reference video, stills and sound without copying|Partial|High|Medium|Media index / demux|PyAV|Codec|2|
|Media|Relink|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reconnect moved media with bounds checks|Unverified|High|Test|Media index / demux|PyAV|Codec|1|
|Media|Camera ingest|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Verify and copy card structures|Missing|High|Medium|Media index / demux|PyAV|Codec|2|
|Media|Proxies|[Premiere](https://helpx.adobe.com/premiere/desktop/organize-media/ingest-proxy-workflow/create-proxies.html)|Substitute lightweight sources while preserving masters|Missing|High|High|Media index / demux|PyAV|Codec|2|
|Media|Image sequences|[Shotcut](https://shotcut.org/features/)|Interpret numbered stills as moving footage|Missing|High|Medium|Media index / demux|PyAV|Codec|2|
|Media|Metadata labels|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Attach searchable clip labels and ratings|Missing|Useful|Medium|Media index / demux|PyAV|Codec|2|
|Media|Source channel mapping|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Select source streams or channels before insert|Partial|High|High|Media index / demux|PyAV|Codec|2|
|Monitors|Source preview|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Inspect media independently from the sequence|Partial|High|Medium|PTS clock / Qt|PyAV|Codec|1|
|Monitors|Program preview|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Composite timeline clips and effects|Partial|High|Medium|PTS clock / Qt|PyAV|Codec|1|
|Monitors|Active scrub|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Present decoded frames while the cursor moves|Complete|High|Low|PTS clock / Qt|PyAV|Codec|Regression|
|Monitors|Match frame|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reveal source time for a selected edit|Unverified|High|Test|PTS clock / Qt|PyAV|Codec|1|
|Monitors|Frame step|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move one sequence frame with arrow keys|Complete|High|Low|PTS clock / Qt|PyAV|Codec|Regression|
|Monitors|Reverse shuttle|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Run backward using J and variable shuttle rates|Missing|High|High|PTS clock / Qt|PyAV|Codec|1|
|Monitors|Safe areas|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Overlay title and action bounds|Missing|Useful|Medium|PTS clock / Qt|PyAV|Codec|1|
|Monitors|Frame capture|[Shotcut](https://shotcut.org/features/)|Write a selected frame as an image|Missing|High|Medium|PTS clock / Qt|PyAV|Codec|1|
|Timeline|Fit sequence|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Fit 106 minutes into viewport without giant widgets|Complete|High|Low|Frame model / viewport|Kdenlive|Study|Regression|
|Timeline|Track zoom|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Scale timeline around pointer and adjust track height|Partial|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Audio peaks|[Shotcut](https://shotcut.org/features/)|Draw source PCM peaks across visible audio clips|Partial|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Video filmstrip|[Shotcut](https://shotcut.org/features/)|Draw representative imagery inside clip blocks|Partial|Useful|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|In and out|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Set program range for export|Partial|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Linked trim|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Move, trim and split synchronized components|Complete|High|Low|Frame model / viewport|Kdenlive|Study|Regression|
|Timeline|Track protection|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Block edits to locked clip content|Partial|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Sync locks|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Shift other tracks during ripple operations|Missing|High|High|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Add tracks|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Create and reorder video and audio tracks|Missing|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Markers|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Store and navigate sequence landmarks|Partial|High|Medium|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Nesting|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Use sequences inside other sequences|Missing|High|High|Frame model / viewport|Kdenlive|Study|2|
|Timeline|Multicam|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Switch synchronized angles during playback|Missing|High|High|Frame model / viewport|Kdenlive|Study|2|
|Editing|Razor|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Divide selected media without modifying source|Complete|High|Low|Transaction engine|MLT|Modules|Regression|
|Editing|Slip|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Change source window while keeping placement|Complete|High|Low|Transaction engine|MLT|Modules|Regression|
|Editing|Slide|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move an edit between two adjusted neighbors|Complete|High|Low|Transaction engine|MLT|Modules|Regression|
|Editing|Roll|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move a shared boundary without changing total length|Complete|High|Low|Transaction engine|MLT|Modules|Regression|
|Editing|Ripple trim|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Shorten an edit and move subsequent clips|Partial|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Ripple overwrite|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Replace a shot and shift following edits by duration difference|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Track select|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Select all following or preceding clips|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Rate stretch|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Change playback speed by dragging a clip edge|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Three point editing|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Use monitor marks to insert or overwrite|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Lift and extract|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Remove a marked region with optional gap closing|Partial|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Freeze|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Hold a selected frame for a new duration|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Editing|Speed ramps|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Animate clip playback rate|Missing|High|High|Transaction engine|MLT|Modules|2|
|Editing|Adjustment clips|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Grade multiple underlying clips with one layer|Missing|High|Medium|Transaction engine|MLT|Modules|2|
|Workspace|Panel layout|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Dock, hide, resize and restore Qt panel groups|Partial|Useful|Medium|QDockWidget / actions|Qt|GPL|1|
|Workspace|Saved layout|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Retain last panel visibility on reopening|Complete|Useful|Low|QDockWidget / actions|Qt|GPL|Regression|
|Workspace|Keyboard mapping|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/customize-keyboard-shortcuts.html)|Search menu commands and exchange binding presets|Partial|High|High|QKeySequence|Qt|GPL|1|
|Workspace|Accessibility|[Premiere](https://helpx.adobe.com/ca/premiere/desktop/get-started/set-up-accessibility-features/screen-reader-screen-magnifier-and-operating-system-accessibility-support.html)|Support assistive reading and operating system magnification|Unverified|High|Test|QDockWidget / actions|Qt|GPL|1|
|Workspace|High DPI|[Premiere](https://helpx.adobe.com/ca/premiere/desktop/get-started/set-up-accessibility-features/screen-reader-screen-magnifier-and-operating-system-accessibility-support.html)|Scale interface across different device pixel ratios|Partial|High|Medium|QDockWidget / actions|Qt|GPL|1|
|Effects|Stack|[Shotcut](https://shotcut.org/features/)|Reorder, toggle and adjust effects per clip|Partial|High|Medium|Compositor / masks|OpenCV|Apache|3|
|Effects|Parameter animation|[Shotcut](https://shotcut.org/features/)|Interpolate scale, opacity and gain keys|Partial|High|Medium|Compositor / masks|OpenCV|Apache|3|
|Effects|Transforms|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Scale and rotate a clip around its center|Partial|High|Medium|Compositor / masks|OpenCV|Apache|3|
|Effects|Compositing|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Blend an upper track over existing imagery|Partial|High|Medium|Compositor / masks|OpenCV|Apache|3|
|Effects|Dissolve|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Fade incoming media over another track|Partial|High|Medium|Compositor / masks|OpenCV|Apache|3|
|Effects|Object masking|[Premiere](https://helpx.adobe.com/premiere/desktop/whats-new/release-notes.html)|Refine and track selected object edges|Missing|High|High|Compositor / masks|OpenCV|Apache|3|
|Effects|Stabilization|[Shotcut](https://shotcut.org/features/)|Reduce camera shake through motion estimation|Missing|High|High|Compositor / masks|OpenCV|Apache|3|
|Effects|Title design|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Create styled reusable graphic elements|Missing|Useful|Medium|Text engine|Qt|GPL|3|
|Color|Primary grade|[Shotcut](https://shotcut.org/features/)|Adjust brightness, contrast and saturation|Partial|High|Medium|Color pipeline|OpenColorIO|BSD|3|
|Color|Scopes|[Shotcut](https://shotcut.org/features/)|Inspect real histogram, parade, luma and chroma distributions|Partial|High|Medium|Color pipeline|OpenColorIO|BSD|3|
|Color|LUTs|[Shotcut](https://shotcut.org/features/)|Apply a color lookup table with adjustable strength|Missing|High|Medium|Color pipeline|OpenColorIO|BSD|3|
|Color|HDR pipeline|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Maintain transfer functions and extended luminance|Missing|High|High|Color pipeline|OpenColorIO|BSD|3|
|Color|Color matching|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Compare frames and harmonize shots|Missing|High|Medium|Color pipeline|OpenColorIO|BSD|3|
|Audio|Clip and track mix|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/advanced-audio-techniques/about-audio-track-mixer.html)|Combine gains with track and master levels|Partial|High|Medium|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Stereo metering|[Shotcut](https://shotcut.org/features/)|Measure independent channel peaks during playback|Partial|High|Medium|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Channel downmix|[Shotcut](https://shotcut.org/features/)|Convert mono, stereo and 5.1 PCM to stereo|Complete|High|Low|PCM mixer / DSP|FFmpeg|Codec|Regression|
|Audio|Submix|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/advanced-audio-techniques/about-audio-track-mixer.html)|Route several tracks through shared processing|Missing|Useful|Medium|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Ducking|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/adjust-volume-and-levels/automatically-duck-audio.html)|Generate music gain automation under dialogue|Missing|High|High|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Loudness|[Shotcut](https://shotcut.org/features/)|Measure integrated loudness and true peaks|Missing|High|High|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Equalization|[Shotcut](https://shotcut.org/features/)|Filter selected bands by frequency and gain|Missing|High|Medium|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Dynamics|[Shotcut](https://shotcut.org/features/)|Control peaks, thresholds and release envelopes|Missing|High|High|PCM mixer / DSP|FFmpeg|Codec|3|
|Audio|Pitch preservation|[Shotcut](https://shotcut.org/features/)|Retain voice pitch during speed edits|Missing|High|High|PCM mixer / DSP|FFmpeg|Codec|3|
|Speech|Transcription|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Create local timestamps from the sequence mix|Partial|High|Medium|Timed cues / workers|Whisper|Weights|4|
|Speech|Captions|[Premiere](https://helpx.adobe.com/premiere/desktop/add-text-images/insert-captions/create-captions.html)|Edit, import, export and burn timed subtitles|Partial|High|Medium|Timed cues / workers|Whisper|Weights|4|
|Speech|Text based cuts|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Map transcript edits to footage|Missing|High|High|Timed cues / workers|Whisper|Weights|4|
|Speech|Dialogue search|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Retrieve cues by case insensitive substring|Partial|High|Medium|Timed cues / workers|Whisper|Weights|4|
|Speech|Synthetic voice|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Generate a local narration take on A2|Partial|Useful|Medium|Offline inference|Kokoro|Weights|4|
|Delivery|Range export|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Render a frame interval with original sequence dimensions|Complete|High|Low|Muxer / encoder|FFmpeg|Codec|Regression|
|Delivery|Encoder selection|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Test encoders using generated video before offering them|Partial|High|Medium|Muxer / encoder|FFmpeg|Codec|2|
|Delivery|GPU decode|[Shotcut](https://shotcut.org/features/)|Use supported devices for interactive decode and retry CPU|Partial|High|High|Muxer / encoder|FFmpeg|Codec|2|
|Delivery|Queue|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Schedule multiple exports and independent failures|Missing|High|High|Muxer / encoder|FFmpeg|Codec|2|
|Delivery|Alpha export|[Shotcut](https://shotcut.org/features/)|Deliver a transparent overlay with alpha codec|Missing|Useful|Medium|Muxer / encoder|FFmpeg|Codec|2|
|Automation|Shot detection|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Find possible edits using image differences|Partial|Useful|Medium|Validation / IPC|MCP SDK|MIT|4|
|Automation|Reversible agent edits|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Review validated batches with shared undo history|Partial|High|Medium|Validation / IPC|MCP SDK|MIT|4|
|Automation|Skills|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Store and selectively retrieve project instructions|Partial|Useful|Medium|Validation / IPC|MCP SDK|MIT|4|
|Automation|Extension API|[Premiere](https://developer.adobe.com/premiere-pro/uxp/)|Allow third parties to extend the editor safely|Partial|Useful|Medium|Validation / IPC|MCP SDK|MIT|4|
|Automation|Adobe UXP runtime|[Premiere](https://developer.adobe.com/premiere-pro/uxp/)|Load Adobe-specific panels and host bindings|Not applicable|—|—|Adobe host|None|Excluded|Excluded|
|Collaboration|Shared productions|[Premiere](https://helpx.adobe.com/premiere/desktop/collaborate-with-others/collaborate-using-productions/about-productions.html)|Coordinate multiple projects with ownership locks|Missing|High|High|Sequence graph|OpenTimelineIO|Apache|5|
|Collaboration|Timeline interchange|[OTIO](https://opentimelineio.readthedocs.io/en/latest/)|Exchange editable cuts with other editors|Missing|High|High|Sequence graph|OpenTimelineIO|Apache|5|
|Collaboration|Cloud review|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Share cuts for timestamped comments|Missing|Useful|Medium|Sequence graph|OpenTimelineIO|Apache|5|
