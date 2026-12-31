# Sound • Phase C
Sound shows a scrollable track and master mixer, live stereo peaks and a windowed spectrum while playing. Apply audio filters to the separated audio component. To crossfade, overlap two audio clips on one track and select the incoming clip. Duck music measures dialogue energy and writes gain keys. Use a separate dialogue and music track. Existing gain keys are protected and analysis is limited to 20 minutes. The result is level-based, not speaker classification.

Scan LUFS runs FFmpeg ebur128 on the stereo mix via PyAV. Target −16 applies approximate master gain with a −1 dBTP ceiling and 200% maximum. Re-scan the resulting mix. Test with a standards corpus before relying on absolute readings or short-clip LRA. Device callback time is used for preview. Do not treat host scheduling as direct acoustic measurement.

Next implement uninterrupted stateful graph processing with seek preroll and tail extension. Test sample-exact joins, fractional rates, pitch lock on long footage, buses, recording consent and take storage. Investigate VST3 plug-in scanning and crash isolation in a separate sandbox before loading external code.
