"""Original example shaders. They are part of HoshiFrame Studio and use its licence."""
START='''// name: Drifting color
// about: Soft clouds of two colors
uniform vec3 deep = vec3(0.07, 0.05, 0.20); // Deep color
uniform vec3 bright = vec3(0.55, 0.36, 1.0); // Bright color
uniform float zoom = 2.4; // 0.5 .. 10, Zoom
uniform float speed = 0.25; // 0 .. 2, Speed

vec4 shade(vec2 uv) {
    vec2 p = (uv - 0.5) * vec2(aspect, 1.0) * zoom;
    float a = fbm(p + time * speed);
    float b = fbm(p * 1.4 + a * 2.5 - time * speed * 0.6);
    vec3 color = mix(deep, bright, smoothstep(0.25, 0.85, b));
    return vec4(color + 0.12 * a * bright, 1.0);
}
'''
EXAMPLES={
'Drifting color':START,
'Liquid glass':'''// name: Liquid glass
// about: A moving lens of glass with bent light, a bright rim and split colors
uniform vec2 center = vec2(0.5, 0.5); // 0 .. 1, Center
uniform float size = 0.32; // 0.02 .. 1, Size
uniform float bend = 0.55; // 0 .. 1.5, Bend
uniform float wobble = 0.35; // 0 .. 1, Liquid motion
uniform float split = 0.35; // 0 .. 1, Color split
uniform float rim = 0.7; // 0 .. 2, Rim light

float shape(vec2 p) {
    float a = atan(p.y, p.x);
    float wave = 0.10 * sin(a * 3.0 + time * 1.7) + 0.06 * sin(a * 5.0 - time * 2.3);
    return length(p) - size * (1.0 + wobble * wave);
}
vec4 shade(vec2 uv) {
    vec2 k = vec2(aspect, 1.0);
    vec2 p = (uv - center) * k;
    float d = shape(p);
    float e = 0.002;
    vec2 n = vec2(shape(p + vec2(e, 0.0)) - d, shape(p + vec2(0.0, e)) - d) / e;
    float depth = clamp(-d / size, 0.0, 1.0);
    float lens = pow(1.0 - depth, 3.0) * bend * size;
    vec2 shift = -n * lens / k;
    vec3 glass = vec3(source(uv + shift * (1.0 - 0.25 * split)).r, source(uv + shift).g, source(uv + shift * (1.0 + 0.25 * split)).b);
    float light = pow(max(0.0, dot(normalize(n + 1e-5), normalize(vec2(-0.6, -0.8)))), 3.0);
    float edge = exp(-abs(d + 0.006) * 160.0);
    glass = glass * 1.06 + rim * (edge * (0.25 + light) + 0.10 * light * (1.0 - depth));
    vec4 below = source(uv);
    float shade_ = 0.35 * exp(-max(0.0, shape(p - vec2(0.0, 0.03))) * 22.0);
    below.rgb *= 1.0 - shade_ * step(0.0, d);
    return vec4(mix(glass, below.rgb, smoothstep(-0.0015, 0.0015, d)), max(below.a, 1.0 - smoothstep(-0.0015, 0.0015, d)));
}
''',
'Water surface':'''// name: Water surface
// about: Waves that bend the picture and catch light
uniform float height = 0.35; // 0 .. 1, Wave height
uniform float scale = 6.0; // 1 .. 30, Wave size
uniform float speed = 0.6; // 0 .. 3, Speed
uniform float shine = 0.4; // 0 .. 2, Light

float surface_(vec2 p) {
    return noise(p + vec2(time * speed, 0.0)) + 0.6 * noise(p * 1.9 - vec2(0.3, time * speed * 0.8)) + 0.25 * noise(p * 3.7 + time * speed);
}
vec4 shade(vec2 uv) {
    vec2 p = uv * vec2(aspect, 1.0) * scale;
    float h = surface_(p);
    vec2 n = vec2(surface_(p + vec2(0.05, 0.0)) - h, surface_(p + vec2(0.0, 0.05)) - h) / 0.05;
    vec4 c = source(uv + n * height * 0.02);
    float light = smoothstep(0.9, 2.6, n.x - n.y);
    return vec4(c.rgb + shine * light * c.a, c.a);
}
''',
'Digital glitch':'''// name: Digital glitch
// about: Jumping bands with separated colors
uniform float amount = 0.5; // 0 .. 1, Amount
uniform float rate = 12.0; // 1 .. 30, Changes per second
uniform float bands = 24.0; // 2 .. 120, Bands

vec4 shade(vec2 uv) {
    float n = floor(time * rate);
    float row = floor(uv.y * bands);
    float on = step(1.0 - amount * 0.6, random(vec2(row, n)));
    float shift = (random(vec2(row * 3.1, n + 7.0)) - 0.5) * 0.25 * on * amount;
    float tear = 0.012 * amount * (random(vec2(n, 3.0)) - 0.5) + shift;
    vec4 c = source(vec2(fract(uv.x + shift), uv.y));
    c.r = source(vec2(fract(uv.x + shift + tear), uv.y)).r;
    c.b = source(vec2(fract(uv.x + shift - tear), uv.y)).b;
    float lines = 1.0 - 0.12 * amount * step(0.5, fract(uv.y * resolution.y * 0.25));
    return vec4(c.rgb * lines, c.a);
}
''',
'Light rays':'''// name: Light rays
// about: Light that streams out of the bright parts
uniform vec2 origin = vec2(0.72, 0.22); // -0.5 .. 1.5, Origin
uniform float strength = 2.0; // 0 .. 6, Strength
uniform float reach = 0.7; // 0.05 .. 1, Length
uniform float threshold = 0.55; // 0 .. 1, Threshold
uniform vec3 tint = vec3(1.0, 0.86, 0.62); // Color

vec4 shade(vec2 uv) {
    vec4 base = source(uv);
    vec2 stride = (origin - uv) * reach / 48.0;
    vec2 p = uv + stride * random(uv * resolution);
    float light = 0.0;
    float fade = 1.0;
    for (int i = 0; i < 48; i++) {
        vec4 c = source(p);
        light += max(0.0, luma(c.rgb) * c.a - threshold) * fade * inside(p);
        fade *= 0.965;
        p += stride;
    }
    vec3 glow = tint * light * strength / 14.0;
    return vec4(1.0 - (1.0 - base.rgb) * exp(-glow), base.a);
}
''',
'Pixel mosaic':'''// name: Pixel mosaic
// about: Large pixels with a thin raster
uniform float cells_wide = 80.0; // 4 .. 400, Pixels across
uniform float gap = 0.15; // 0 .. 0.6, Gap
uniform bool round_ = false; // Round pixels

vec4 shade(vec2 uv) {
    vec2 n = vec2(cells_wide, max(1.0, floor(cells_wide / aspect)));
    vec2 q = fract(uv * n) - 0.5;
    vec4 c = source((floor(uv * n) + 0.5) / n);
    float d = round_ ? length(q) : max(abs(q.x), abs(q.y));
    float m = 1.0 - smoothstep(0.5 - gap * 0.5 - 0.04, 0.5 - gap * 0.5, d - 0.001);
    return vec4(c.rgb * (gap > 0.0 ? m : 1.0), c.a);
}
''',
'Neon edges':'''// name: Neon edges
// about: Glowing outlines in moving colors
uniform float strength = 3.5; // 0 .. 10, Strength
uniform float width = 1.5; // 0.5 .. 8, Line width, px
uniform float keep = 0.15; // 0 .. 1, Original picture

float light(vec2 p) { return luma(source(p).rgb); }
vec4 shade(vec2 uv) {
    vec2 e = pixel * width;
    float x = light(uv + vec2(e.x, 0.0)) - light(uv - vec2(e.x, 0.0));
    float y = light(uv + vec2(0.0, e.y)) - light(uv - vec2(0.0, e.y));
    vec4 c = source(uv);
    vec3 neon = hsv(fract(uv.x * 0.5 + uv.y * 0.3 + time * 0.1), 0.75, 1.0);
    return vec4(c.rgb * keep + neon * length(vec2(x, y)) * strength, c.a);
}
''',
'Duotone print':'''// name: Duotone print
// about: Two inks with printed dots
uniform vec3 ink = vec3(0.10, 0.05, 0.30); // Ink
uniform vec3 paper = vec3(1.0, 0.86, 0.80); // Paper
uniform float dots = 0.6; // 0 .. 1, Dots
uniform float scale = 140.0; // 20 .. 400, Dots across

vec4 shade(vec2 uv) {
    vec4 c = source(uv);
    float l = luma(c.rgb);
    vec2 p = rotate((uv - 0.5) * vec2(aspect, 1.0), 28.0) * scale / aspect;
    float d = length(fract(p) - 0.5);
    float printed = smoothstep(d - 0.08, d + 0.08, sqrt(max(0.0, 1.0 - l)) * 0.72);
    return vec4(mix(paper, ink, mix(1.0 - l, printed, dots)), c.a);
}
''',
'Aurora':'''// name: Aurora
// about: Curtains of light over a dark sky. They rise with the sound when the layer listens
uniform vec3 low = vec3(0.15, 1.0, 0.65); // Lower color
uniform vec3 high = vec3(0.62, 0.30, 1.0); // Upper color
uniform float speed = 0.3; // 0 .. 2, Speed
uniform float power = 1.0; // 0 .. 3, Brightness

vec4 shade(vec2 uv) {
    vec2 p = vec2((uv.x - 0.5) * aspect, 1.0 - uv.y);
    vec3 c = mix(vec3(0.01, 0.015, 0.05), vec3(0.03, 0.02, 0.09), p.y);
    for (int i = 0; i < 4; i++) {
        float k = float(i);
        float wave = 0.35 + 0.07 * k + 0.22 * (noise(vec2(p.x * 1.6 + k * 4.0, time * speed + k)) - 0.5);
        float up = p.y - wave;
        float ray = 0.55 + 0.45 * noise(vec2(p.x * 26.0 + k * 9.0, time * speed * 2.0));
        float body = smoothstep(0.0, 0.03, up) * exp(-up * (5.0 - 2.0 * level));
        c += mix(low, high, clamp(up * 2.4, 0.0, 1.0)) * body * ray * power * (0.42 + 0.5 * bass);
    }
    float star = step(0.9975, random(floor(vec2(uv.x * aspect, uv.y) * 260.0)));
    return vec4(c + star * 0.6 * p.y, 1.0);
}
''',
'Soft light mask':'''// name: Soft light mask
// about: A moving spot of light with a soft edge. Everything else is transparent
uniform vec3 color = vec3(1.0, 0.92, 0.8); // Color
uniform float radius = 0.3; // 0.02 .. 1, Radius
uniform float softness = 0.5; // 0.01 .. 1, Softness

vec4 shade(vec2 uv) {
    vec2 p = (uv - 0.5 - 0.2 * vec2(cos(time * 0.9), sin(time * 1.3))) * vec2(aspect, 1.0);
    return vec4(color, 1.0 - smoothstep(radius * (1.0 - softness), radius, length(p)));
}
''',
'Ink wipe':'''// name: Ink wipe
// about: Ink that spreads and shows the next clip
uniform float scale = 3.5; // 1 .. 12, Pattern size
uniform float edge = 0.08; // 0.005 .. 0.5, Edge
uniform vec3 color = vec3(0.45, 0.25, 1.0); // Edge color

vec4 shade(vec2 uv) {
    float n = fbm(uv * vec2(aspect, 1.0) * scale) * 0.8 + length(uv - 0.5) * 0.35;
    float t = progress * (1.15 + edge * 2.0) - edge;
    float m = 1.0 - smoothstep(t - edge, t + edge * 0.2, n);
    vec4 c = mix(start(uv), target(uv), m);
    float line = smoothstep(0.0, 0.5, m) * smoothstep(1.0, 0.5, m) * smoothstep(0.0, 0.08, progress) * smoothstep(1.0, 0.92, progress);
    return vec4(c.rgb + color * line * 0.8, c.a);
}
''',
'Glass melt':'''// name: Glass melt
// about: The picture melts through moving glass into the next clip
uniform float strength = 0.5; // 0 .. 1.5, Strength
uniform float scale = 4.0; // 1 .. 14, Glass size

vec4 shade(vec2 uv) {
    float k = sin(progress * 3.14159);
    vec2 p = uv * vec2(aspect, 1.0) * scale + progress * 1.5;
    vec2 n = vec2(noise(p), noise(p + 31.0)) - 0.5;
    vec2 d = n * k * strength * 0.35;
    float m = smoothstep(0.2, 0.8, progress + (noise(p * 0.7) - 0.5) * 0.5 * k);
    vec4 a = start(uv + d);
    vec4 b = target(uv - d * 0.8);
    a.r = start(uv + d * 1.12).r;
    b.b = target(uv - d * 0.92).b;
    return mix(a, b, m) + vec4(vec3(0.12 * k * max(0.0, n.x + n.y)), 0.0);
}
''',
'Light sweep':'''// name: Light sweep
// about: A diagonal band of light carries the next clip in
uniform float angle = 25.0; // -90 .. 90, Angle
uniform float width = 0.22; // 0.02 .. 0.8, Band width
uniform vec3 color = vec3(1.0, 0.95, 0.86); // Light

vec4 shade(vec2 uv) {
    vec2 p = rotate((uv - 0.5) * vec2(aspect, 1.0), angle);
    float x = p.x / aspect + 0.5;
    float t = progress * (1.6 + width) - 0.3 - width * 0.5;
    float m = 1.0 - smoothstep(t - 0.02, t + 0.02, x);
    float band = exp(-pow((x - t) / width * 3.0, 2.0)) * smoothstep(0.0, 0.1, progress) * smoothstep(1.0, 0.9, progress);
    vec4 c = mix(start(uv + vec2(band * 0.03, 0.0)), target(uv), m);
    return vec4(1.0 - (1.0 - c.rgb) * (1.0 - color * band * 0.95), c.a);
}
''',
}
# Texts for 3D materials: used by shader="name" in a 3D scene.
def sample(n=0,w=960,h=540):
    """An original test picture with edges, light and small details."""
    from PIL import Image,ImageDraw
    a,b=(((70,40,130),(255,130,90)),((10,60,110),(80,210,190)))[n%2];im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im);k=w/640
    for y in range(h):d.line((0,y,w,y),fill=tuple(int(p+(q-p)*y/h) for p,q in zip(a,b))+(255,))
    d.ellipse([v*k for v in ((430,40,520,130) if not n%2 else (110,50,170,110))],fill=(255,244,214,255))
    for i in range(9):
        t=70+(i*53+n*40)%150;d.rectangle((i*74*k,h-t*k,(i*74+58)*k,h),fill=(24+i*6,20,52+i*8,255))
        for j in range(3):d.rectangle(((i*74+8+j*16)*k,h-(t-12)*k,(i*74+16+j*16)*k,h-(t-22)*k),fill=(255,214,120,255))
    return im
GUIDE='''# Shaders
A shader works out the color of every point of a picture. Write one function:

    vec4 shade(vec2 uv) { return source(uv); }

`uv` goes from 0, 0 at the upper left to 1, 1 at the lower right. The result is red, green, blue and opacity from 0 to 1.

## Kinds
| Call in the text | Kind | Where it goes |
|---|---|---|
| `source(uv)` | effect | clips and adjustment layers |
| `start(uv)`, `target(uv)` with `progress` | transition | between two clips |
| none of them | background | a layer, also with transparent parts |

`// name: …`, `// about: …` and `// kind: effect` in the first lines are optional.

## Parameters
    uniform float amount = 0.5; // 0 .. 1, Amount, %
    uniform int   count = 5;    // 1 .. 20, Count
    uniform bool  soft = true;  // Soft edge
    uniform vec2  center = vec2(0.5, 0.5); // 0 .. 1, Center
    uniform vec3  ink = vec3(1.0, 0.4, 0.2); // Color
    uniform sampler2D paper;    // a picture, read with paper(uv)

Each one becomes a control. Numbers can have keys.

## Given values
`time` in seconds, `frame`, `duration`, `progress` 0 to 1, `resolution`, `aspect`, `pixel` (the size of one point of a Full HD picture), and for layers that listen to the sound `level`, `bass`, `mid`, `treble`, `beat`.

## Given functions
`random(p)` `random2(p)` `noise(p)` `fbm(p)` `cells(p)` `luma(rgb)` `hsv(h, s, v)` `palette(t, a, b, c, d)` `rotate(p, degrees)` `box(p, half, radius)` `inside(uv)` `over(top, below)`, and the usual functions of GLSL 3.30 such as `mix`, `smoothstep`, `length` and `fract`.

## Limits
* Loops count between two plain numbers: `for (int i = 0; i < 20; i++)`. One loop runs at most 1,024 times, all together at most 4,096 times for one point.
* No `while`, no `#` lines, no recursion, no own inputs or outputs. 20,000 characters, 24 parameters, 3 pictures.
* A new text first runs in a separate process. If it fails or takes more than 400 ms for one Full HD picture, it stays off and the picture is not changed.
* A shader cannot read files, use the network or start programs.
'''
