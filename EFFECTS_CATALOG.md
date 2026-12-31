# Visual stacks • 0.1.3

Registry version 1. 67 entries exercised, 56 counted separately.

The 67 tested entries include three one-clip entrances excluded from both totals and eight closely related controls excluded from the conservative visual count. Grade nodes and shape tools are outside this count. Missing or limited targets include true motion-vector blur, highlight-aware bokeh, full custom white balance and arbitrary curve knots. Use the FX inspector diamond for linear amount keys.

Test evidence in tests/catalog.py. A deterministic fixture checks changed pixels or samples and decoded delivery tolerances. This is not full parameter coverage. The registry lives in engine/registry.py. No proprietary implementation was reused.

| Name | Category | Default | Path | Counted | Scope |
|---|---|---|---|---|---|
| Sharpen | Essentials | 65 % | SDR | Yes | — |
| Bloom | Essentials | 65 % | SDR | Yes | — |
| Vignette | Essentials | 65 % | SDR | Yes | — |
| Pixelate | Essentials | 65 % | SDR | Yes | — |
| Median denoise | Essentials | 65 % | SDR | Yes | — |
| Grain | Essentials | 65 % | SDR | Yes | — |
| Exposure | Essentials | 65 % | SDR | No | Counted with brightness / contrast |
| Warmth | Essentials | 65 % | SDR | No | Variant of channel balance |
| Cool tone | Essentials | 65 % | SDR | No | Variant of channel balance |
| Monochrome | Essentials | 65 % | SDR | No | Desaturation variant |
| Mirror | Essentials | 65 % | SDR | Yes | — |
| Wipe in | Entrances | 15 frames | SDR | No | Single clip entrance |
| Slide in | Entrances | 15 frames | SDR | No | Single clip entrance |
| Dissolve in | Entrances | 15 frames | SDR | No | Single clip entrance |
| Flip vertical | Essentials | 65 % | SDR | No | Axis variant of Mirror |
| Gaussian blur | Essentials | 65 % | SDR | Yes | — |
| Tint | Essentials | 65 % | SDR | No | Counted with color balance |
| Crop edges | Essentials | 65 % | SDR | Yes | — |
| Box blur | Optics | 65 % | SDR | Yes | — |
| Directional blur | Optics | 65 % | SDR | Yes | Spatial sampling, not temporal motion blur |
| Radial blur | Optics | 65 % | SDR | Yes | — |
| Zoom blur | Optics | 65 % | SDR | Yes | — |
| Aperture blur | Optics | 65 % | SDR | Yes | Disk sampling, not depth-based bokeh |
| Detail sharpen | Optics | 65 % | SDR | No | Counted with Sharpen |
| Brightness / contrast | Grade | 65 % | SDR | Yes | — |
| Hue rotation | Grade | 65 % | SDR | Yes | — |
| Saturation | Grade | 65 % | SDR | Yes | — |
| RGB curve | Grade | 65 % | SDR | Yes | Strength of a fixed S curve |
| Levels | Grade | 65 % | SDR | Yes | — |
| Color balance | Grade | 65 % | SDR | Yes | — |
| Vibrance | Grade | 65 % | SDR | Yes | — |
| Three-way grade | Grade | 65 % | SDR | Yes | Fixed shadow, midtone and highlight tint mix |
| Invert | Grade | 65 % | SDR | Yes | — |
| Shadow lift | Grade | 65 % | SDR | Yes | — |
| Highlight recovery | Grade | 65 % | SDR | Yes | — |
| Gamma | Grade | 65 % | SDR | Yes | — |
| Solarize | Grade | 65 % | SDR | Yes | — |
| Glow | Light | 65 % | SDR | Yes | — |
| Lens flare | Light | 65 % | SDR | Yes | — |
| Light rays | Light | 65 % | SDR | Yes | — |
| Light sweep | Light | 65 % | SDR | Yes | — |
| Light leak | Light | 65 % | SDR | Yes | — |
| Halation | Light | 65 % | SDR | Yes | — |
| Wave | Distort | 65 % | SDR | Yes | — |
| Ripple | Distort | 65 % | SDR | Yes | — |
| Twirl | Distort | 65 % | SDR | Yes | — |
| Bulge | Distort | 65 % | SDR | Yes | — |
| Luminance displacement | Distort | 65 % | SDR | Yes | — |
| Barrel lens | Distort | 65 % | SDR | Yes | — |
| Chromatic aberration | Distort | 65 % | SDR | Yes | — |
| RGB split | Distort | 65 % | SDR | Yes | — |
| Digital glitch | Distort | 65 % | SDR | Yes | — |
| VHS | Distort | 65 % | SDR | Yes | — |
| Posterize | Stylize | 65 % | SDR | Yes | — |
| Edges | Stylize | 65 % | SDR | Yes | — |
| Emboss | Stylize | 65 % | SDR | Yes | — |
| Ink cartoon | Stylize | 65 % | SDR | Yes | — |
| Halftone | Stylize | 65 % | SDR | Yes | — |
| Mosaic tiles | Stylize | 65 % | SDR | No | Counted with Pixelate |
| Pencil sketch | Stylize | 65 % | SDR | Yes | — |
| Oil daubs | Stylize | 65 % | SDR | Yes | — |
| Threshold | Stylize | 65 % | SDR | Yes | — |
| Drop shadow | Composite | 65 % | SDR | Yes | Requires transparency and contrast underneath |
| Outer glow | Composite | 65 % | SDR | Yes | Requires alpha edges |
| Green key | Composite | 65 % | SDR | Yes | Uses green excess, no spill suppression |
| Luma key | Composite | 65 % | SDR | Yes | — |
| Liquid Glass | Composite | 65 % | SDR | Yes | Circular background resampling, spectral offset and highlights |
