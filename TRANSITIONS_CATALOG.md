# Two-source video transitions • 0.1.3

Registry version 1. 25 entries exercised, 25 counted separately.

Use the second clip of a touching video pair. Trim both sources before joining. Default duration 12 frames, centered. At least six unused frames are needed on each side of that cut. Start uses the outgoing tail, End uses the incoming head. Stills can extend without source handles. In FX choose Incoming transition to edit duration, ease, mirror and alignment. Softness affects geometric wipes. Avoid third-party overlaps on the same track. Retimed pairs are rejected.

Test evidence in tests/catalog.py. A deterministic fixture checks changed pixels or samples and decoded delivery tolerances. This is not full parameter coverage. The registry lives in engine/registry.py. No proprietary implementation was reused.

| Name | Category | Default | Path | Counted | Scope |
|---|---|---|---|---|---|
| Cross Dissolve | Transitions | 12 frames | RGB pair | Yes | Two source handles at the cut, linear RGB channel interpolation in display space |
| Additive Dissolve | Transitions | 12 frames | RGB pair | Yes | — |
| Film Dissolve | Transitions | 12 frames | RGB pair | Yes | Square-root energy blend approximation |
| Dip to Black | Transitions | 12 frames | RGB pair | Yes | — |
| Dip to White | Transitions | 12 frames | RGB pair | Yes | — |
| Blur Dissolve | Transitions | 12 frames | RGB pair | Yes | — |
| Linear Wipe | Transitions | 12 frames | RGB pair | Yes | — |
| Radial Wipe | Transitions | 12 frames | RGB pair | Yes | — |
| Clock Wipe | Transitions | 12 frames | RGB pair | Yes | — |
| Iris Round | Transitions | 12 frames | RGB pair | Yes | — |
| Iris Diamond | Transitions | 12 frames | RGB pair | Yes | — |
| Checkerboard | Transitions | 12 frames | RGB pair | Yes | — |
| Venetian Blinds | Transitions | 12 frames | RGB pair | Yes | — |
| Gradient Wipe | Transitions | 12 frames | RGB pair | Yes | Trigonometric gradient field |
| Push | Transitions | 12 frames | RGB pair | Yes | — |
| Slide | Transitions | 12 frames | RGB pair | Yes | — |
| Split | Transitions | 12 frames | RGB pair | Yes | — |
| Cross Zoom | Transitions | 12 frames | RGB pair | Yes | — |
| Whip Pan | Transitions | 12 frames | RGB pair | Yes | — |
| Spin | Transitions | 12 frames | RGB pair | Yes | — |
| 3D Flip | Transitions | 12 frames | RGB pair | Yes | Perspective card transform |
| Flash | Transitions | 12 frames | RGB pair | Yes | — |
| Glitch | Transitions | 12 frames | RGB pair | Yes | Deterministic band displacement |
| Liquid Distortion | Transitions | 12 frames | RGB pair | Yes | — |
| Glass Refraction | Transitions | 12 frames | RGB pair | Yes | — |
