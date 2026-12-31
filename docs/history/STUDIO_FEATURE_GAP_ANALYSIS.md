# HoshiFrame Studio 0.1.3 • Capability inventory

141 capabilities in 18 categories. The 92 earlier rows have been carried forward with targeted status updates. Complete 22 · Partial 79 · Missing 35 · Unverified 4 · Not applicable 1.

Projects 6 · Media 8 · Monitors 8 · Timeline 12 · Editing 13 · Workspace 5 · Effects 8 · Color 9 · Audio 15 · Speech 5 · Delivery 6 · Automation 10 · Collaboration 3 · Canvas 8 · 3D 7 · Motion 7 · VFX 7 · Lab 4.

Complete refers to the narrow stated scope. Partial identifies a limited working subset, not release readiness. Missing and unverified are backlog items. Acceptance tests are criteria, not evidence of passing. See TEST_REPORT.md for executed tests. Phases A–F map to FEATURE_ROADMAP.md. References describe the feature family, not code sources or guarantees of parity. Studio-specific rows use protocol or implementation references. All external dependencies require the review in THIRD_PARTY_NOTICES.md.

## Projects

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|New project|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Create a named folder and file without a second prompt|Complete|None in scoped fixture|Qt / JSON / Qt|Low|GPL|High|A|Check new project against a known fixture and verify expected behavior after reopen|
|Sequence matching|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Match dimensions and integer cadence on first video|Partial|Bulk operations, recovery conflict tests and migration|Qt / JSON / Qt|Medium|GPL|High|A|Check sequence matching against a known fixture and verify expected behavior after reopen|
|Project templates|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reuse a complete bin and sequence structure|Missing|Implementation and tests|Qt / JSON / Qt|Medium|GPL|High|A|Check project templates against a known fixture and verify expected behavior after reopen|
|Recent media|[Shotcut](https://shotcut.org/features/)|Search and sort saved projects with rendered covers|Partial|Bulk operations, recovery conflict tests and migration|Qt / JSON / Qt|Medium|GPL|High|A|Check recent media against a known fixture and verify expected behavior after reopen|
|Autosave|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Protect changes using a recovery sidecar|Partial|Bulk operations, recovery conflict tests and migration|Qt / JSON / Qt|Medium|GPL|High|A|Check autosave against a known fixture and verify expected behavior after reopen|
|Project consolidation|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Collect used assets and handles for transfer|Missing|Implementation and tests|Qt / JSON / Qt|Medium|GPL|High|A|Check project consolidation against a known fixture and verify expected behavior after reopen|

## Media

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Project bins|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Group footage hierarchically|Missing|Implementation and tests|Media index / demux / PyAV|Medium|Codec|High|A|Check project bins against a known fixture and verify undo and rendered output|
|File import|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Reference video, stills and sound without copying|Partial|Asynchronous indexing and error paths|Media index / demux / PyAV|Medium|Codec|High|A|Check file import against a known fixture and verify undo and rendered output|
|Relink|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reconnect moved media with bounds checks|Unverified|End-to-end verification|Media index / demux / PyAV|Test|Codec|High|A|Check relink against a known fixture and verify undo and rendered output|
|Camera ingest|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Verify and copy card structures|Missing|Implementation and tests|Media index / demux / PyAV|Medium|Codec|High|A|Check camera ingest against a known fixture and verify undo and rendered output|
|Proxies|[Premiere](https://helpx.adobe.com/premiere/desktop/organize-media/ingest-proxy-workflow/create-proxies.html)|Background transcode and preview switching|Partial|Persistent associations and eviction policy|Media index / demux / PyAV|High|Codec|High|A|Compare preview against original, disable and verify source export|
|Image sequences|[Shotcut](https://shotcut.org/features/)|Interpret numbered stills as moving footage|Missing|Implementation and tests|Media index / demux / PyAV|Medium|Codec|High|A|Check image sequences against a known fixture and verify undo and rendered output|
|Metadata labels|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Attach searchable clip labels and ratings|Missing|Implementation and tests|Media index / demux / PyAV|Medium|Codec|Useful|A|Check metadata labels against a known fixture and verify undo and rendered output|
|Source channel mapping|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Select source streams or channels before insert|Partial|Asynchronous indexing and error paths|Media index / demux / PyAV|High|Codec|High|A|Check source channel mapping against a known fixture and verify undo and rendered output|

## Monitors

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Source preview|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Inspect media independently from the sequence|Partial|Monitor parity and performance under load|PTS clock / Qt / PyAV|Medium|Codec|High|A|Check source preview against a known fixture and verify expected behavior after reopen|
|Program preview|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Composite timeline clips and effects|Partial|Monitor parity and performance under load|PTS clock / Qt / PyAV|Medium|Codec|High|A|Check program preview against a known fixture and verify expected behavior after reopen|
|Active scrub|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Present decoded frames while the cursor moves|Complete|None in scoped fixture|PTS clock / Qt / PyAV|Low|Codec|High|A|Check active scrub against a known fixture and verify expected behavior after reopen|
|Match frame|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Reveal source time for a selected edit|Unverified|End-to-end verification|PTS clock / Qt / PyAV|Test|Codec|High|A|Check match frame against a known fixture and verify expected behavior after reopen|
|Frame step|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move one sequence frame with arrow keys|Complete|None in scoped fixture|PTS clock / Qt / PyAV|Low|Codec|High|A|Check frame step against a known fixture and verify expected behavior after reopen|
|Reverse shuttle|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|J plays video backward silently|Partial|Audio shuttle and multiple rates|PTS clock / Qt / PyAV|High|Codec|High|A|Check reverse shuttle against a known fixture and verify expected behavior after reopen|
|Safe areas|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Overlay two safe margins|Partial|Adjustable margin percentages|PTS clock / Qt / PyAV|Medium|Codec|Useful|A|Check safe areas against a known fixture and verify expected behavior after reopen|
|Frame capture|[Shotcut](https://shotcut.org/features/)|Save displayed image using monitor controls|Unverified|Full-resolution still export|PTS clock / Qt / PyAV|Medium|Codec|High|A|Check frame capture against a known fixture and verify expected behavior after reopen|

## Timeline

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Fit sequence|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Fit 106 minutes into viewport without giant widgets|Complete|None in scoped fixture|Frame model / viewport / Kdenlive|Low|Study|High|A|Check fit sequence against a known fixture and verify undo and rendered output|
|Track zoom|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Scale timeline around pointer and adjust track height|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|High|A|Check track zoom against a known fixture and verify undo and rendered output|
|Audio peaks|[Shotcut](https://shotcut.org/features/)|Draw source PCM peaks across visible audio clips|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|High|A|Check audio peaks against a known fixture and verify undo and rendered output|
|Video filmstrip|[Shotcut](https://shotcut.org/features/)|Draw representative imagery inside clip blocks|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|Useful|A|Check video filmstrip against a known fixture and verify undo and rendered output|
|In and out|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Set program range for export|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|High|A|Check in and out against a known fixture and verify undo and rendered output|
|Linked trim|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Move, trim and split synchronized components|Complete|None in scoped fixture|Frame model / viewport / Kdenlive|Low|Study|High|A|Check linked trim against a known fixture and verify undo and rendered output|
|Track protection|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Block edits to locked clip content|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|High|A|Check track protection against a known fixture and verify undo and rendered output|
|Sync locks|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Include extra tracks in range edits|Partial|Per-operation synchronization policies|Frame model / viewport / Kdenlive|High|Study|High|A|Check sync locks against a known fixture and verify undo and rendered output|
|Add tracks|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Add and reorder tracks and remove empty secondary tracks|Complete|None for specified scope|Frame model / viewport / Kdenlive|Medium|Study|High|A|Exercise add, rename, up, solo, remove in tests.splice|
|Markers|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Store and navigate sequence landmarks|Partial|Broader targeting and interactions|Frame model / viewport / Kdenlive|Medium|Study|High|A|Check markers against a known fixture and verify undo and rendered output|
|Nesting|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Nest sequences with a shared frame rate|Partial|Per-sequence rates, transitions and trimming child time|Frame model / viewport / Kdenlive|High|Study|High|A|Reject cycles and propagate edits from child|
|Multicam|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Switch synchronized angles during playback|Missing|Implementation and tests|Frame model / viewport / Kdenlive|High|Study|High|A|Check multicam against a known fixture and verify undo and rendered output|

## Editing

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Razor|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Divide selected media without modifying source|Complete|None in scoped fixture|Transaction engine / MLT|Low|Modules|High|A|Check razor against a known fixture and verify undo and rendered output|
|Slip|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Change source window while keeping placement|Complete|None in scoped fixture|Transaction engine / MLT|Low|Modules|High|A|Check slip against a known fixture and verify undo and rendered output|
|Slide|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move an edit between two adjusted neighbors|Complete|None in scoped fixture|Transaction engine / MLT|Low|Modules|High|A|Check slide against a known fixture and verify undo and rendered output|
|Roll|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Move a shared boundary without changing total length|Complete|None in scoped fixture|Transaction engine / MLT|Low|Modules|High|A|Check roll against a known fixture and verify undo and rendered output|
|Ripple trim|[Kdenlive](https://docs.kdenlive.org/en/cutting_and_assembling/editing.html)|Shorten an edit and move subsequent clips|Partial|Interaction coverage across multiple tracks|Transaction engine / MLT|Medium|Modules|High|A|Check ripple trim against a known fixture and verify undo and rendered output|
|Ripple overwrite|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Replace a shot and shift following edits by duration difference|Missing|Implementation and tests|Transaction engine / MLT|Medium|Modules|High|A|Check ripple overwrite against a known fixture and verify undo and rendered output|
|Track select|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Slide selected track range and linked counterparts|Partial|Arbitrary multi-selection and cross-track lasso|Transaction engine / MLT|Medium|Modules|High|A|Check track select against a known fixture and verify undo and rendered output|
|Rate stretch|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/default-keyboard-shortcuts.html)|Change playback rate with fixed output duration|Partial|Speed ramps, better long-form pitch handling|Transaction engine / MLT|Medium|Modules|High|A|Render 60 source frames to 90 at 30000/1001|
|Three point editing|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Use source marks and playhead for insert and overwrite|Partial|Program out backtiming|Transaction engine / MLT|Medium|Modules|High|A|Verify source offset, target length and gap behavior|
|Lift and extract|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Remove a target range with optional gap close|Partial|Caption and Canvas sync behavior|Transaction engine / MLT|Medium|Modules|High|A|Check post-edit duration with linked locks|
|Freeze|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Hold selected source frame through the clip|Partial|Frame export and duration extension UI|Transaction engine / MLT|Medium|Modules|High|A|Check freeze against a known fixture and verify undo and rendered output|
|Speed ramps|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Animate clip playback rate|Missing|Implementation and tests|Transaction engine / MLT|High|Modules|High|A|Check speed ramps against a known fixture and verify undo and rendered output|
|Adjustment clips|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Grade multiple underlying clips with one layer|Missing|Implementation and tests|Transaction engine / MLT|Medium|Modules|High|A|Check adjustment clips against a known fixture and verify undo and rendered output|

## Workspace

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Panel layout|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Dock, hide, resize and restore Qt panel groups|Partial|More customizable controls and accessibility|QDockWidget / actions / Qt|Medium|GPL|Useful|A|Check panel layout against a known fixture and verify expected behavior after reopen|
|Saved layout|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Retain last panel visibility on reopening|Complete|None in scoped fixture|QDockWidget / actions / Qt|Low|GPL|Useful|A|Check saved layout against a known fixture and verify expected behavior after reopen|
|Keyboard mapping|[Premiere](https://helpx.adobe.com/premiere/desktop/get-started/keyboard-shortcuts/customize-keyboard-shortcuts.html)|Search menu commands and exchange binding presets|Partial|More customizable controls and accessibility|QKeySequence / Qt|High|GPL|High|A|Check keyboard mapping against a known fixture and verify expected behavior after reopen|
|Accessibility|[Premiere](https://helpx.adobe.com/ca/premiere/desktop/get-started/set-up-accessibility-features/screen-reader-screen-magnifier-and-operating-system-accessibility-support.html)|Support assistive reading and operating system magnification|Unverified|End-to-end verification|QDockWidget / actions / Qt|Test|GPL|High|A|Check accessibility against a known fixture and verify expected behavior after reopen|
|High DPI|[Premiere](https://helpx.adobe.com/ca/premiere/desktop/get-started/set-up-accessibility-features/screen-reader-screen-magnifier-and-operating-system-accessibility-support.html)|Qt offscreen layouts checked at 100, 125 and 150 percent|Partial|Native mixed-monitor transitions|QDockWidget / actions / Qt|Medium|GPL|High|A|Repeat tests.studio13 at three scale factors|

## Effects

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Stack|[Shotcut](https://shotcut.org/features/)|Reorder, toggle and adjust effects per clip|Partial|More parameters, animation and presets|Compositor / masks / OpenCV|Medium|Apache|High|B|Check stack against a known fixture and verify undo and rendered output|
|Parameter animation|[Shotcut](https://shotcut.org/features/)|Interpolate scale, opacity and gain keys|Partial|More parameters, animation and presets|Compositor / masks / OpenCV|Medium|Apache|High|B|Check parameter animation against a known fixture and verify undo and rendered output|
|Transforms|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Scale and rotate a clip around its center|Partial|More parameters, animation and presets|Compositor / masks / OpenCV|Medium|Apache|High|B|Check transforms against a known fixture and verify undo and rendered output|
|Compositing|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/edit)|Blend an upper track over existing imagery|Partial|More parameters, animation and presets|Compositor / masks / OpenCV|Medium|Apache|High|B|Check compositing against a known fixture and verify undo and rendered output|
|Dissolve|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Render a two-sided dissolve from adjacent source handles|Complete|None for contiguous video|Compositor / masks / OpenCV|Medium|Apache|High|B|Verify actual source indices on both sides of cut|
|Object masking|[Premiere](https://helpx.adobe.com/premiere/desktop/whats-new/release-notes.html)|Rectangle or ellipse with softness|Partial|Arbitrary tracked paths|Compositor / masks / OpenCV|High|Apache|High|B|Check object masking against a known fixture and verify undo and rendered output|
|Stabilization|[Shotcut](https://shotcut.org/features/)|Reduce camera shake through motion estimation|Missing|Implementation and tests|Compositor / masks / OpenCV|High|Apache|High|B|Check stabilization against a known fixture and verify undo and rendered output|
|Title design|[Adobe Learn](https://www.adobe.com/learn/premiere-pro)|Compose text overlays with motion|Partial|Typography templates and advanced shaping|Text engine / Qt|Medium|GPL|Useful|B|Check title design against a known fixture and verify undo and rendered output|

## Color

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Primary grade|[Shotcut](https://shotcut.org/features/)|Adjust brightness, contrast and saturation|Partial|Managed spaces, precision and control depth|Color pipeline / OpenColorIO|Medium|BSD|High|C|Check primary grade against a known fixture and verify undo and rendered output|
|Scopes|[Shotcut](https://shotcut.org/features/)|Inspect real histogram, parade, luma and chroma distributions|Partial|Managed spaces, precision and control depth|Color pipeline / OpenColorIO|Medium|BSD|High|C|Check scopes against a known fixture and verify undo and rendered output|
|LUTs|[Shotcut](https://shotcut.org/features/)|Normalized SDR cube files up to 33 cubed|Partial|Larger or custom-domain tables|Color pipeline / OpenColorIO|Medium|BSD|High|C|Check luts against a known fixture and verify undo and rendered output|
|HDR pipeline|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Maintain transfer functions and extended luminance|Missing|Implementation and tests|Color pipeline / OpenColorIO|High|BSD|High|C|Check hdr pipeline against a known fixture and verify undo and rendered output|
|Color matching|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Compare frames and harmonize shots|Missing|Implementation and tests|Color pipeline / OpenColorIO|Medium|BSD|High|C|Check color matching against a known fixture and verify undo and rendered output|
|Serial corrections|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/color)|Apply sequential color changes and normalized cube tables|Complete|None for an ordered SDR stack|Grade engine + OCIO candidate|Regression|BSD|High|C|Swap LUT and balance and require different output|
|Lift gamma gain offset|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/color)|Adjust channel balance in four tonal ranges|Partial|Full luminance and printer-light controls|Grade engine + OCIO candidate|Medium|BSD|High|C|Sample RGB patches after moving each wheel|
|Tracked qualifiers|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/color)|Limit corrections by color and tracked windows|Missing|HSL matte and tracker binding|Grade engine + OCIO candidate|High|BSD|Medium|C|Grade moving skin-tone chart without affecting background|
|Gallery stills|[Resolve](https://www.blackmagicdesign.com/products/davinciresolve/color)|Store comparisons between shots|Missing|Frame database and split view|Grade engine + OCIO candidate|High|BSD|Medium|C|Recall reference after a restart|

## Audio

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Clip and track mix|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/advanced-audio-techniques/about-audio-track-mixer.html)|Combine gains with track and master levels|Partial|Routing, calibrated feedback and control depth|PCM mixer / DSP / FFmpeg|Medium|Codec|High|C|Check clip and track mix against a known fixture and verify undo and rendered output|
|Stereo metering|[Shotcut](https://shotcut.org/features/)|Measure independent channel peaks during playback|Partial|Routing, calibrated feedback and control depth|PCM mixer / DSP / FFmpeg|Medium|Codec|High|C|Check stereo metering against a known fixture and verify undo and rendered output|
|Channel downmix|[Shotcut](https://shotcut.org/features/)|Convert mono, stereo and 5.1 PCM to stereo|Complete|None in scoped fixture|PCM mixer / DSP / FFmpeg|Low|Codec|High|C|Check channel downmix against a known fixture and verify undo and rendered output|
|Submix|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/advanced-audio-techniques/about-audio-track-mixer.html)|Route several tracks through shared processing|Missing|Implementation and tests|PCM mixer / DSP / FFmpeg|Medium|Codec|Useful|C|Check submix against a known fixture and verify undo and rendered output|
|Ducking|[Premiere](https://helpx.adobe.com/premiere/desktop/add-audio-effects/adjust-volume-and-levels/automatically-duck-audio.html)|Set music gain keys using energy thresholds|Partial|Speech classification and long projects|PCM mixer / DSP / FFmpeg|High|Codec|High|C|Check ducking against a known fixture and verify undo and rendered output|
|Loudness|[Shotcut](https://shotcut.org/features/)|Offline EBU scan and constrained master gain|Partial|Calibrated streaming loudness|PCM mixer / DSP / FFmpeg|High|Codec|High|C|Check loudness against a known fixture and verify undo and rendered output|
|Equalization|[Shotcut](https://shotcut.org/features/)|Fixed-center EQ with adjustable intensity|Partial|Arbitrary bands, Q and frequency selection|PCM mixer / DSP / FFmpeg|Medium|Codec|High|C|Check equalization against a known fixture and verify undo and rendered output|
|Dynamics|[Shotcut](https://shotcut.org/features/)|Process a stereo signal through compressor, gate and limiter|Partial|Sidechain routing and detailed parameters|PCM mixer / DSP / FFmpeg|High|Codec|High|C|Check dynamics against a known fixture and verify undo and rendered output|
|Pitch preservation|[Shotcut](https://shotcut.org/features/)|Maintain pitch for selected short rates|Partial|Multichannel long durations|PCM mixer / DSP / FFmpeg|High|Codec|High|C|Retain 440 Hz at two-thirds speed|
|R128 scan|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Report integrated loudness and estimated true peak from stereo mix|Partial|Reference corpus and live compliance checks|DSP + libavfilter|Medium|Codec / SDK review|High|C|Recover −20 LUFS and −20 dBTP test tone|
|Constant-power fades|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Write sine envelopes across an audio overlap|Complete|None for a same-track overlap|DSP + libavfilter|Regression|Codec / SDK review|High|C|Measure combined power at midpoint|
|Live spectrum|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Display FFT bands from output blocks|Partial|Calibrated metering and peak hold|DSP + libavfilter|Medium|Codec / SDK review|High|C|Inject known tones and compare displayed peak bins|
|ADR recording|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Record replacement dialogue with cue prompts|Missing|Microphone consent, recording engine and take list|DSP + libavfilter|High|Codec / SDK review|Medium|C|Record and select two alternate takes|
|VST3 hosting|[Steinberg](https://github.com/steinbergmedia/vst3sdk)|Load third-party processors in isolation|Missing|Separate host and failure protocol|DSP + libavfilter|High|Codec / SDK review|Medium|C|Crash test plug-in without stopping playback|
|Track bounce|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Print a bus or selection into an editable source|Missing|Stem renderer and routing graph|DSP + libavfilter|High|Codec / SDK review|Medium|C|Reimport a stem and check sample alignment|

## Speech

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Transcription|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Create local timestamps from the sequence mix|Partial|Language coverage and alignment quality|Timed cues / workers / Whisper|Medium|Weights|High|C|Check transcription against a known fixture and verify expected behavior after reopen|
|Captions|[Premiere](https://helpx.adobe.com/premiere/desktop/add-text-images/insert-captions/create-captions.html)|Edit, import, export and burn timed subtitles|Partial|Language coverage and alignment quality|Timed cues / workers / Whisper|Medium|Weights|High|C|Check captions against a known fixture and verify expected behavior after reopen|
|Text based cuts|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Map transcript edits to footage|Missing|Implementation and tests|Timed cues / workers / Whisper|High|Weights|High|C|Check text based cuts against a known fixture and verify expected behavior after reopen|
|Dialogue search|[Premiere](https://helpx.adobe.com/premiere/desktop/edit-projects/edit-video-using-text-based-editing/overview-of-text-based-editing.html)|Retrieve cues by case insensitive substring|Partial|Language coverage and alignment quality|Timed cues / workers / Whisper|Medium|Weights|High|C|Check dialogue search against a known fixture and verify expected behavior after reopen|
|Synthetic voice|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Generate a local narration take on A2|Partial|Language coverage and alignment quality|Offline inference / Kokoro|Medium|Weights|Useful|C|Check synthetic voice against a known fixture and verify expected behavior after reopen|

## Delivery

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Range export|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Render a frame interval with original sequence dimensions|Complete|None in scoped fixture|Muxer / encoder / FFmpeg|Low|Codec|High|F|Check range export against a known fixture and verify expected behavior after reopen|
|Encoder selection|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Test encoders using generated video before offering them|Partial|Queueing and wider format coverage|Muxer / encoder / FFmpeg|Medium|Codec|High|F|Check encoder selection against a known fixture and verify expected behavior after reopen|
|GPU decode|[Shotcut](https://shotcut.org/features/)|Use supported devices for interactive decode and retry CPU|Partial|Queueing and wider format coverage|Muxer / encoder / FFmpeg|High|Codec|High|F|Check gpu decode against a known fixture and verify expected behavior after reopen|
|Queue|[Premiere](https://helpx.adobe.com/ie/premiere/desktop/render-and-export/export-files/overview-of-export-settings.html)|Schedule multiple exports and independent failures|Missing|Implementation and tests|Muxer / encoder / FFmpeg|High|Codec|High|F|Check queue against a known fixture and verify expected behavior after reopen|
|Alpha export|[Shotcut](https://shotcut.org/features/)|Deliver a transparent overlay with alpha codec|Missing|Implementation and tests|Muxer / encoder / FFmpeg|Medium|Codec|Useful|F|Check alpha export against a known fixture and verify expected behavior after reopen|
|Offline source distribution|[Studio / MCP](https://modelcontextprotocol.io/specification/)|Distribute the application source and local launcher|Partial|Signed installer, dependency review and clean VM|Packager and CI|Medium|Native audit|High|F|Install and remove with a fresh user account|

## Automation

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Shot detection|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Find possible edits using image differences|Partial|External-client and permission coverage|Validation / IPC / MCP SDK|Medium|MIT|Useful|E|Check shot detection against a known fixture and verify expected behavior after reopen|
|Reversible agent edits|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Review validated batches with shared undo history|Partial|External-client and permission coverage|Validation / IPC / MCP SDK|Medium|MIT|High|E|Check reversible agent edits against a known fixture and verify expected behavior after reopen|
|Skills|[HoshiFrame / MCP](https://modelcontextprotocol.io/specification/)|Store and selectively retrieve project instructions|Partial|External-client and permission coverage|Validation / IPC / MCP SDK|Medium|MIT|Useful|E|Check skills against a known fixture and verify expected behavior after reopen|
|Extension API|[Premiere](https://developer.adobe.com/premiere-pro/uxp/)|Allow third parties to extend the editor safely|Partial|External-client and permission coverage|Validation / IPC / MCP SDK|Medium|MIT|Useful|E|Check extension api against a known fixture and verify expected behavior after reopen|
|Adobe UXP runtime|[Premiere](https://developer.adobe.com/premiere-pro/uxp/)|Load Adobe-specific panels and host bindings|Not applicable|Excluded by product direction|Adobe host / None|—|Excluded|—|E|Check adobe uxp runtime against a known fixture and verify expected behavior after reopen|
|Codex connection|[Codex](https://developers.openai.com/codex/app-server)|Discover tools and inspect the bound blank project via CLI|Complete|None for isolated read-only client|MCP + native workers|Regression|MIT / service terms|High|E|Run tests.codex_client and compare project ID|
|Revision checks|[Studio / MCP](https://modelcontextprotocol.io/specification/)|Reject outdated creative transactions|Complete|None for edit_studio|MCP + native workers|Regression|MIT / service terms|High|E|Replay an accepted revision and require refusal|
|Local provider discovery|[Ollama](https://docs.ollama.com/api/tags)|Request local model metadata without sending prompts|Partial|Live-service certification and actual inference|MCP + native workers|Medium|MIT / service terms|High|E|Use a local fixture with missing capabilities|
|Model isolation|[Studio / MCP](https://modelcontextprotocol.io/specification/)|Run speech jobs in a separate offline interpreter|Partial|GPU inference, quotas and verified model installer|MCP + native workers|Medium|MIT / service terms|High|E|Run tests.speech and check cue undo|
|Credential protection|[Windows](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)|Store optional provider secrets with Windows user protection|Partial|Other operating systems and hosted provider clients|MCP + native workers|Medium|MIT / service terms|High|E|Round-trip only a synthetic test value|

## Collaboration

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Shared productions|[Premiere](https://helpx.adobe.com/premiere/desktop/collaborate-with-others/collaborate-using-productions/about-productions.html)|Coordinate multiple projects with ownership locks|Missing|Implementation and tests|Sequence graph / OpenTimelineIO|High|Apache|High|F|Check shared productions against a known fixture and verify expected behavior after reopen|
|Timeline interchange|[OTIO](https://opentimelineio.readthedocs.io/en/latest/)|Exchange editable cuts with other editors|Missing|Implementation and tests|Sequence graph / OpenTimelineIO|High|Apache|High|F|Check timeline interchange against a known fixture and verify expected behavior after reopen|
|Cloud review|[Premiere](https://helpx.adobe.com/premiere-pro/user-guide.html)|Share cuts for timestamped comments|Missing|Implementation and tests|Sequence graph / OpenTimelineIO|Medium|Apache|Useful|F|Check cloud review against a known fixture and verify expected behavior after reopen|

## Canvas

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Shape layers|[Clip Studio](https://www.clipstudio.net/en/)|Edit and transform rectangle and ellipse objects|Partial|Vector boolean paths|Canvas model + Pillow|Medium|MIT-CMU|High|D|Draw a shape and undo its translation|
|Brush strokes|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Store a freehand stroke as normalized control points|Partial|Brush dynamics and eraser|Canvas model + Pillow|Medium|MIT-CMU|High|D|Reopen a pen layer at double resolution|
|Mixed image layers|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Reference an existing still in the media pool|Partial|Raster painting and clipping groups|Canvas model + Pillow|Medium|MIT-CMU|High|D|Relink a PNG and compare alpha coverage|
|Glass overlays|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Refract the existing composite behind a rounded panel|Partial|Material thickness and multi-light shading|Canvas model + Pillow|Medium|MIT-CMU|High|D|Animate bend and compare center and edge refraction|
|Adjustment masks|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Feather rectangular or elliptical alpha boundaries|Partial|Arbitrary path and moving masks|Canvas model + Pillow|Medium|MIT-CMU|High|D|Compare inside, edge and outside alpha|
|Perspective guides|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Constrain drawing to vanishing points|Missing|Guide model and snapping|Canvas model + Pillow|High|MIT-CMU|Medium|D|Snap two strokes toward one horizon|
|Layer comps|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Save variations of layer visibility|Missing|Named visibility snapshots|Canvas model + Pillow|High|MIT-CMU|Medium|D|Swap two arrangements without duplicating assets|
|Vector export|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Preserve supported shapes as SVG paths|Missing|Safe serializer|Canvas model + Pillow|High|MIT-CMU|Medium|D|Reimport shapes and compare coordinates|

## 3D

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Static mesh import|[Qt Quick 3D](https://doc.qt.io/qt-6/qtquick3d-index.html)|Read OBJ and single embedded triangle meshes in GLB or glTF|Partial|External resources, textures and multi-mesh nodes|glTF parser + NumPy|Medium|BSD / asset rights|High|D|Import equivalent triangles in all three formats|
|Rigged figure|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Transform weighted vertices using local joint rotations|Partial|IK, more influences, facial morphs and animation clips|glTF parser + NumPy|Medium|BSD / asset rights|High|D|Bend elbow while root vertices stay still|
|Skin bind pose|[Khronos](https://github.khronos.org/glTF-Tutorials/gltfTutorial/gltfTutorial_020_Skins.html)|Preserve generated two-joint bind-pose vertices|Complete|None for test geometry|glTF parser + NumPy|Regression|BSD / asset rights|High|D|Run tests.rig and compare rest geometry|
|Depth rasterization|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Resolve triangle visibility using interpolated depth|Partial|Clipping planes, shadows and cross-layer depth|glTF parser + NumPy|Medium|BSD / asset rights|High|D|Rotate intersecting triangles and check front surface|
|Camera projection|[Qt Quick 3D](https://doc.qt.io/qt-6/qtquick3d-index.html)|Switch a mesh between perspective and orthographic|Partial|Camera hierarchy and focal-length animation|glTF parser + NumPy|Medium|BSD / asset rights|High|D|Compare depth scaling at two distances|
|Material library|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Apply reusable texture and surface parameters|Missing|Texture management and PBR pipeline|glTF parser + NumPy|High|BSD / asset rights|Medium|D|Change one shared material on three objects|
|Pose reference tools|[Clip Studio](https://www.clipstudio.net/en/functional_list/)|Apply reusable body poses|Missing|Retargeting, joint limits and named skeleton mappings|glTF parser + NumPy|High|BSD / asset rights|Medium|D|Load a pose without changing proportions|

## Motion

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Layer transform keys|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Interpolate position, rotation, opacity and dimensions|Partial|Bezier tangents and parent transforms|Animation tracks + Qt|Medium|GPL|High|D|Verify midpoint and last frame after reopening|
|Curve graph|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Draw per-property normalized keys|Partial|Tangent editing and speed view|Animation tracks + Qt|Medium|GPL|High|D|Navigate by clicking an exact key|
|Typewriter|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Reveal text by time|Partial|Grapheme clusters and variable timing|Animation tracks + Qt|Medium|GPL|High|D|Compare start, midpoint and complete title|
|Parent and null|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Inherit transforms from an invisible controller|Missing|Hierarchy with cycle checks|Animation tracks + Qt|High|GPL|Medium|D|Move parent while child retains its local offset|
|Nested overlay|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Reuse child video and stereo mix in a parent|Complete|None for aligned common-rate sequences|Animation tracks + Qt|Regression|GPL|High|D|Run tests.sequences and reject a cycle|
|Tracking to keys|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Move overlays through tracked XY keys|Partial|Scale, perspective and occlusion recovery|Animation tracks + Qt|Medium|GPL|High|D|Recover all 36 synthetic corner positions|
|Procedural particles|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Generate deterministic drifting point sprites|Partial|User emitters, force fields and collisions|Animation tracks + Qt|Medium|GPL|High|D|Compare same-frame renders from separate sessions|

## VFX

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Chroma and luma keys|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Build an alpha matte from green excess or luminance|Partial|Despill controls and alternate key colors|Compositor + pixel processing|Medium|Codec / BSD|High|E|Composite a green patch over a contrasting plate|
|Planar tracker|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Follow a deforming screen quadrilateral|Missing|Homography and a robust correspondence solver|Compositor + pixel processing|High|Codec / BSD|Medium|E|Track a rotating screen with four reference corners|
|Rotoscoping|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Animate editable subject mattes|Missing|Spline contours and temporal propagation|Compositor + pixel processing|High|Codec / BSD|Medium|E|Maintain a contour over an occlusion|
|Glass transition|[Premiere](https://helpx.adobe.com/premiere/desktop/add-video-effects/types-of-effects/transitions.html)|Refract the two sides of an edit|Partial|Optical dispersion controls|Compositor + pixel processing|Medium|Codec / BSD|High|E|Confirm two source handles at the midpoint|
|Transition alignment|[Premiere](https://helpx.adobe.com/premiere/desktop/add-video-effects/effects-and-transitions-library/list-of-video-transitions.html)|Anchor edits at start, center or end with handle validation|Complete|None for contiguous video pairs|Compositor + pixel processing|Regression|Codec / BSD|High|E|Run tests.catalog using insufficient and sufficient handles|
|Preset favorites|[Premiere](https://helpx.adobe.com/premiere/desktop/add-video-effects/effects-and-transitions-library/list-of-effects-and-transitions.html)|Search, favorite and recall applied operations|Partial|Custom preset export and generated previews|Compositor + pixel processing|Medium|Codec / BSD|High|E|Restart and find a starred operation|
|Depth of field|[After Effects](https://helpx.adobe.com/after-effects/user-guide.html)|Select a focus plane for synthetic imagery|Missing|Depth map and variable aperture kernel|Compositor + pixel processing|High|Codec / BSD|Medium|E|Shift focus from front to back|

## Lab

|Feature|Reference|Description|Support|Remaining work|Dependencies / candidate|Effort|License review|Priority|Phase|Acceptance test|
|---|---|---|---|---|---|---|---|---|---|---|
|Oscillators|[Studio / MCP](https://modelcontextprotocol.io/specification/)|Generate deterministic tone events and ADSR envelopes|Complete|None for the eleven built-in generators|NumPy + asset schema|Regression|BSD|High|E|Run tests.studio13 and check nonzero output per wave|
|Declarative recipes|[Studio / MCP](https://modelcontextprotocol.io/specification/)|Build editable graphic and synth layers from typed JSON|Partial|Visual workflow editor and portable recipes|NumPy + asset schema|Medium|BSD|High|E|Reject unknown operations and undo the entire batch|
|Procedural backgrounds|[Fusion](https://www.blackmagicdesign.com/products/davinciresolve/fusion)|Render gradients and line fields from time|Partial|Custom shaders and node authoring|NumPy + asset schema|Medium|BSD|High|E|Render two timestamps and verify stable replay|
|MIDI sequencing|[Fairlight](https://www.blackmagicdesign.com/products/davinciresolve/fairlight)|Import notes with tempo and velocity|Missing|MIDI parser and tempo map|NumPy + asset schema|High|BSD|Medium|E|Match note-on offsets across a tempo change|


