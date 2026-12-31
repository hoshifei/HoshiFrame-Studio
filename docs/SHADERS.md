# Shader Studio

A shader is one small function that calculates the color of each pixel. Open the workspace **Creative Coding**, press the shader button above the code, choose an example and change it.

```glsl
// name: Warm edge
uniform float amount = 0.5; // 0 .. 1, Amount
vec4 shade(vec2 uv) {
    vec4 c = source(uv);
    float edge = smoothstep(0.2, 0.8, length(uv - 0.5));
    return vec4(c.rgb + vec3(0.4, 0.15, 0.0) * edge * amount, c.a);
}
```

| Kind | How it is recognised | Where it goes |
|---|---|---|
| Effect | reads `source(uv)` | a clip or an adjustment layer |
| Background | reads no picture | a Shader layer |
| Transition | reads `start(uv)` and `target(uv)`, `progress` runs from 0 to 1 | the cut between two clips |
| Material | `vec4 surface(vec3 p, vec3 n, vec2 uv)` | an object of a 3D scene |

A `uniform` with a comment becomes a control with a range and keyframes. Given values: `time`, `duration`, `progress`, `resolution`, `aspect`, `pixel`, and from sound `level`, `bass`, `mid`, `treble`, `beat`. Helpers: `random`, `noise`, `fbm`, `cells`, `luma`, `hsv`, `palette`, `rotate`, `box`, `inside`, `over`.

## Safety
- Every text is checked first. Loops need a fixed end. `while`, extensions, buffers and direct access to the system are refused.
- A new shader then runs once in a process of its own. If it is too slow or crashes the driver there, the editor stays open and the shader is refused.
- After that it is drawn inside the editor. A shader from another person's project is not drawn before this trial.
- The approval belongs to the text, not to one graphics card. On other hardware a slow shader can still make the picture stutter.
