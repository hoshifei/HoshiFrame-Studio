# Component choices for 0.1.3
The [glTF skinning tutorial](https://github.khronos.org/glTF-Tutorials/gltfTutorial/gltfTutorial_020_Skins.html) and [format specification](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html) inform the constrained mesh path. A shared CPU renderer keeps preview and delivery comparable for small meshes. Evaluate [Qt Quick 3D](https://doc.qt.io/qt-6/qtquick3d-index.html) for larger scenes after testing offscreen capture and licensing. [FFmpeg filters](https://www.ffmpeg.org/ffmpeg-filters.html) reuse the existing media stack. Future [VST3](https://github.com/steinbergmedia/vst3sdk) hosting needs isolation, branding review and reproducible offline rendering. Neither SDK was added. See STUDIO_FEATURE_GAP_ANALYSIS.md for workflow references.

# Component choices for 0.1.2
The six ZIP archives remain outside Git. See THIRD_PARTY_NOTICES.md for archive-level licensing, DEPENDENCIES.md for hashes. This pass checked the archive structures again against the timeline work. No code copied or linked from those archives.

| Source | Declared terms or review gate | Decision |
|---|---|---|
|[Kdenlive](https://github.com/KDE/kdenlive), [Shotcut](https://github.com/mltframework/shotcut)|GPL v3 texts, verify individual files|Study snapping, linked tracks and seek coalescing. Avoid bundling entire KDE or MLT frontends.|
|[MLT](https://github.com/mltframework/mlt)|LGPL 2.1 core, optional modules vary|Compare consumer buffering against the current preview scheduler before migration.|
|[libopenshot](https://github.com/OpenShot/libopenshot)|LGPL 3 or later|Study frame mapping and audio peaks, no new native runtime.|
|[FilmCraft](https://github.com/storytold/filmcraft)|MIT or Apache 2.0 manifest|Study transaction tests and interchange boundaries.|
|[Natron](https://github.com/NatronGitHub/Natron)|GPL 2 or later per README|Tile and viewer cache reference.|
|[PyAV](https://github.com/PyAV-Org/PyAV) and [FFmpeg](https://ffmpeg.org/legal.html)|BSD 3 for wrapper, native build varies|Retained shared timestamp decoding, AAC and video muxing. Inspect every DLL before redistribution.|
|[GStreamer](https://gstreamer.freedesktop.org/documentation/frequently-asked-questions/licensing.html)|LGPL framework, plugin obligations vary|Alternative device clock if measured drift warrants another backend.|
|[OpenTimelineIO](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/main/LICENSE.txt)|Apache 2.0|Editable interchange after track migration.|
|[OpenColorIO](https://github.com/AcademySoftwareFoundation/OpenColorIO/blob/main/LICENSE)|BSD 3|Future working-space transforms. Review configuration rights.|
|[OpenCV](https://github.com/opencv/opencv), [PySceneDetect](https://github.com/Breakthrough/PySceneDetect)|Apache 2.0 and BSD 3 respectively|Evaluate optical flow, stabilization and better cut candidates.|
|[Rubber Band](https://github.com/breakfastquay/rubberband)|GPL family or commercial. Confirm source version before use|Pitch-aware retiming candidate, unlinked.|
|[Whisper.cpp](https://github.com/ggml-org/whisper.cpp), [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)|MIT implementations, weights separate|CPU and GPU candidates. Existing local Whisper Base checkpoint favored Transformers without conversion.|
|[Transformers](https://github.com/huggingface/transformers), [Whisper Base](https://huggingface.co/openai/whisper-base)|Apache 2.0 library and model card|Optional CPU timed transcription.|
|[Kokoro](https://github.com/hexgrad/kokoro), [model](https://huggingface.co/hexgrad/Kokoro-82M), [voice listing](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)|Apache 2.0 repository and model card. Voice listed with matching hash prefix. No independent voice redistribution clearance asserted.|Local US English worker only.|
|[ONNX Runtime](https://github.com/microsoft/onnxruntime), [Silero VAD](https://github.com/snakers4/silero-vad)|MIT declarations, verify artifacts|Potential lower-overhead inference and speech detection. Current quiet detector measures energy only.|
|[Blender VSE](https://docs.blender.org/manual/en/latest/editors/video_sequencer/sequencer/sidebar/proxy.html), [OpenShot](https://www.openshot.org/user-guide/)|Study only, no code reuse|Compare proxy sizes, monitor behavior and strip controls.|

## External integration screening
No account, token, upload, paid request or configuration write was made. These are candidates only. Contract, quotas, current prices and usage rights must be checked for the specific product and account before activation. No automatic provider routing.

- [Pexels](https://help.pexels.com/hc/en-us/articles/900004904026-How-do-I-get-an-API-key) and [Pixabay](https://pixabay.com/api/docs/) publish keyed search APIs. Enforce caching and link-back rules, preserve source and asset terms. [Freesound](https://freesound.org/docs/api/terms_of_use.html) has separate API terms and sound licenses. Avoid assuming commercial API use is free.
- [ElevenLabs](https://elevenlabs.io/docs/api-reference/authentication) and [Higgsfield](https://higgsfield.ai/blog/higgsfield-api) have authenticated generation APIs. Do not enable until account-specific credit and usage terms are confirmed. No Blender MCP server was trusted or executed.
- [Ollama](https://docs.ollama.com/quickstart) and [LM Studio](https://lmstudio.ai/docs/developer/rest/quickstart) are local server candidates. Limit endpoints to authorized addresses and check model licenses independently. [Gemini](https://ai.google.dev/gemini-api/docs/get-started), [Claude](https://platform.claude.com/docs/en/about-claude/pricing) and [OpenRouter](https://openrouter.ai/support) have model-dependent access and billing. OpenAI and other hosted provider support, credential storage, spending limits and capability checks remain deferred.
