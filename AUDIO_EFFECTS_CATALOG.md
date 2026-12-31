# Audio processing • 0.1.3

Registry version 1. 17 entries exercised, 16 counted separately.

All 17 entries were processed through the rendered stereo mix. Count 16 processor families by merging gate and expander. Normalization is an independent EBU scan plus constrained master gain, not a seventeenth processor family. Power and linear fades are not counted. Two-second windows have half a second of source context on each side. Stateful effects can show boundary artifacts and tails end at clip boundaries. No VST hosting or broadcast compliance claim.

Test evidence in tests/catalog.py. A deterministic fixture checks changed pixels or samples and decoded delivery tolerances. This is not full parameter coverage. The registry lives in engine/registry.py. No proprietary implementation was reused.

| Name | Category | Default | Path | Counted | Scope |
|---|---|---|---|---|---|
| Parametric EQ | Sound | 55 % | 48 kHz stereo | Yes | Fixed 1 kHz, Q 1. Adjustable boost only. |
| Compressor | Sound | 55 % | 48 kHz stereo | Yes | — |
| Limiter | Sound | 55 % | 48 kHz stereo | Yes | — |
| Noise gate | Sound | 55 % | 48 kHz stereo | Yes | — |
| Expander | Sound | 55 % | 48 kHz stereo | No | Uses agate with different ratio and floor. Counted with gate. |
| De-esser | Sound | 55 % | 48 kHz stereo | Yes | — |
| Noise reduction | Sound | 55 % | 48 kHz stereo | Yes | Spectral reduction. No neural restoration. |
| High-pass | Sound | 55 % | 48 kHz stereo | Yes | — |
| Low-pass | Sound | 55 % | 48 kHz stereo | Yes | — |
| Room reverb | Sound | 55 % | 48 kHz stereo | Yes | Fixed deterministic decaying impulse response |
| Delay | Sound | 55 % | 48 kHz stereo | Yes | — |
| Chorus | Sound | 55 % | 48 kHz stereo | Yes | — |
| Distortion | Sound | 55 % | 48 kHz stereo | Yes | — |
| Pitch shift | Sound | 55 % | 48 kHz stereo | Yes | Resampling and time compensation |
| Flanger | Sound | 55 % | 48 kHz stereo | Yes | — |
| Stereo width | Sound | 55 % | 48 kHz stereo | Yes | — |
| Tremolo | Sound | 55 % | 48 kHz stereo | Yes | — |
