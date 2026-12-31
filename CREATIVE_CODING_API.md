# Creative coding API

A scene is a short text. y is up, the camera looks along -z, angles are degrees, `t` is seconds since the start of the layer. Any value that is not fixed can be a formula of `t`.

```python
background("#0b0b20", "#2a1550")
sun((-1, -1, -1), "white", 2)
text("2027", material=gold, rotation=(0, wave(0.2, -20, 20), 0), name="year")
for p in ring(12, 2):
    sphere(0.08, position=p, material=neon)
camera((0, 1, 6), (0, 0, 0))
```

Assignments, `for`, `while`, `if`, `def`, `lambda`, lists, dicts and list comprehensions work as in Python. The text is read by HoshiFrame itself and never given to Python. There are no imports, files, network, classes or attributes.

Limits: 60000 characters, 600000 steps, 24 levels of functions, 1500 objects, 6 seconds. Opening a project calculates nothing.

## Functions
<!-- functions: written by tools/docs.py -->
| Function | Meaning |
|---|---|
| `box(size=(1, 1, 1), bevel=0, color=..., material=...)` | A box. bevel rounds its edges. |
| `sphere(radius=0.5)` | A ball. |
| `cylinder(radius=0.5, height=1, top=None)` | A cylinder. top gives another radius at the top. |
| `cone(radius=0.5, height=1)` | A cone. |
| `plane(size=(1, 1))` | A flat sheet that faces the camera. Turn it with rotation=(-90, 0, 0) to make a floor. |
| `torus(radius=0.5, thickness=0.14)` | A ring. |
| `crystal(radius=0.5, height=1.4, detail=6)` | A cut gem. |
| `tube(points, radius=0.05, end_radius=None, reveal=ramp(0, 2))` | A round line through points. reveal lets it grow. |
| `extrude("star" or "M0 0 L1 0 L1 1 Z" or [(x, y), ...], depth=0.3, bevel=0)` | A flat outline with depth, for logos and symbols. star, heart, hexagon, triangle, circle, petal, arrow, gear. |
| `lathe([(radius, y), ...])` | A profile turned around the y axis. |
| `text("2027", size=1, depth=0.2, bevel=0.02, font="Segoe UI Black")` | Real 3D letters. |
| `mesh(vertices, faces, smooth=False)` | Your own corners and faces. |
| `surface(lambda x, z: noise(x) * 0.5, size=(10, 10), detail=64)` | Land or water from a formula. |
| `model("asset name", fit=1, animation="Walk" or "first", animation_speed=1, trim_start=0, trim_end=None, loop=True, extras=False)` | A GLB, glTF or OBJ file that was added to this scene. animation plays a clip of the file. extras uses its glass, clear coat and occlusion. |
| `land(size=(60, 8, 60), form="mountains", seed=1, features=3, rugged=0.5, erosion=0.4, valley=0)` | Ground with height, cliffs and snow. Forms: mountains, hills, dunes, islands, canyon. Colors: low_color, ground_color, high_color, cliff_color, snow_color. |
| `cloud(position=(0, 4, -8), size=(6, 3, 4), density=1, form="cloud" or "nebula", color, color2, glow=0, cover=0.5, drift=(0.1, 0, 0))` | A soft cloud or glowing nebula with depth. It is drawn after glass and particles. |
| `group("name", position=...)` | Holds other objects. Use parent=, or with group("name"): and indented lines. |
| `copies(object, points, scale=(0.5, 1), rotation=..., colors=[...])` | Draws one object many times, very fast. |
| `ambient(color, intensity)` | Even light from everywhere. |
| `sun(direction, color, intensity, shadow=True)` | Parallel light with shadows. |
| `point(position, color, intensity, range=20)` | Light in all directions. |
| `spot(position, target, color, intensity, angle=28)` | A cone of light. |
| `camera(position, target, fov=45, start=0)` | A camera. The one with the latest start is active, so several cameras make cuts. blend=1 glides over from the camera before. target can be an object. |
| `particles(position, rate=40 or burst=200, life=2, speed=1, spread=25, gravity=1, shape="glow", trail=0, points=None, gather=1)` | Many small lights. With points they form a shape, and gather from 0 to 1 collects them. colors=[...] mixes colors, attract=(x, y, z) with pull draws them in (negative pushes away), vortex turns them around, source="object" lets them leave the surface of an object. |
| `background(color, color2)` | A filled background. Without it the scene is transparent. |
| `environment(sky, horizon, ground, strength=1, softbox=1)` | What metal and glass mirror. |
| `fog(color, density)` | Haze over distance. |
| `bloom(strength, threshold)` | Bright parts shine. |
| `shadows(count=3, softness=1)` | Soft shadows for up to 4 suns and spots. width on a light makes its shadow softer with distance. |
| `occlusion(strength=1, radius=0.5)` | Darkens corners and contact places. |
| `haze(color, density=0.05, falloff=0.3, noise=0.5, light=1)` | Air that catches light, with visible beams from spots and suns. |
| `fbm(x, z, 5)` | Noise in several layers, for land and clouds. The last number is how many. |
| `ridged(x, z, 5)` | Like fbm, with sharp ridges. |
| `exposure(value, tone="film", contrast=1, saturation=1)` | Brightness and tone. |
| `focus(distance, amount)` | Depth of field. |
| `shutter(angle=180, samples=6)` | Motion blur. |
| `vignette(amount)` | Darker corners. |
| `firework(position, time, color, size=1, style="ball")` | A rocket and its burst. Styles: ball, willow, ring, palm. |
| `stars(count, radius)` | A sky of small stars. |
| `material("gold", roughness=0.3)` | A look to reuse with material=. Ready ones: gold, chrome, silver, copper, glass, neon, matte, plastic, rubber, water, clear glass, frosted glass, tinted glass, diamond, car paint, lacquer, ceramic, velvet, brushed steel. |
| `keys([(0, a), (2, b)], "smooth")` | Keyframes. Eases: linear, smooth, smoother, in, out, expo, back, bounce, elastic, hold. |
| `ramp(start, stop, a, b, "smooth")` | From a to b between two times. |
| `wave(speed, low, high)` | Up and down, speed times each second. |
| `pulse(time, length)` | A quick flash that fades. |
| `path(points, start, stop)` | A position that moves along a round line. |
| `orbit(center, radius, height, speed)` | A position that circles. Useful for cameras. |
| `when(t > 2, a, b)` | One of two values, for each frame. |
| `mix(a, b, amount)` | Between two numbers, positions or colors. |
| `audio("bass")` | The sound that was measured for this layer, 0 to 1: level, bass, mid, high, beat. |
| `set("name", position=(0, 1, 0))` | Changes an object that already exists. |
| `key("name", "position", [(0, a), (2, b)])` | Keyframes for an object that already exists. |
| `remove("name")` | Removes an object and what is inside of it. |
| `marker(time, "text")` | A moment that the timeline and code animation can use. |
| `random(low, high) or random(list)` | Always the same numbers for the same seed. |
| `seed(7)` | Starts another series of random numbers. |
| `grid(x, y, z, gap)` | Points in rows. |
| `ring(count, radius)` | Points on a circle. |
| `spiral(count, radius, height, turns)` | Points on a spiral. |
| `scatter(count, (10, 0, 10))` | Random points. |
| `ball(count, radius)` | Points on a ball. |
| `line(a, b, count)` | Points between two places. |
| `along(points, count)` | Points on a round line. |
| `text_points("2027", 3000, size=2)` | Points inside of letters, for particles. |
| `range(count)` | Whole numbers for a loop. |
| `len(list)` | How many items. |
| `min(a, b)` | The smaller one. |
| `max(a, b)` | The larger one. |
| `int(x)` | Whole number below. |
| `round(x, digits)` | Rounded number. |
| `str(x)` | As text. |
| `pow(a, b)` | Power. |
| `length((x, y, z))` | How long a direction is. |
| `normalize((x, y, z))` | The same direction with length 1. |
| `dot(a, b)` | How much two directions agree. |
| `cross(a, b)` | A direction at right angles to two others. |
| `enumerate(list)` | Numbers and items. |
| `zip(a, b)` | Two lists side by side. |
| `hsv(hue, 1, 1)` | A color from the color wheel, 0 to 1. |
| `print(value)` | Shows a value in the console. |
<!-- end -->

Math: abs, atan2, ceil, clamp, cos, degrees, exp, floor, fract, log, noise, radians, sign, sin, smoothstep, sqrt, tan. Eases: linear, smooth, smoother, in, out, expo, back, bounce, elastic, hold. Materials: gold, chrome, silver, copper, glass, neon, matte, plastic, rubber, water. Patterns: none, noise, checker, stripes, bricks, windows, marble, planet, clouds, wood, dots, grid. Templates: Glowing gem, 3D title, Fireworks, Night city, Planet, Blossom tree, Particle word, Sound bars, Logo.

## More looks
- `glass=1` with `ior` bends what is behind an object. `ior` near 1.1 keeps letters on a bottle clean, 1.5 is strong. It works with the finished picture, so a thing in front of the glass can leave a faint copy in it.
- `mirror=0.4` on one flat plane shows real reflections. Only one mirror plane is drawn.
- `shadows(3, softness=1.3)` gives up to three lights soft shadows. `occlusion(1, 0.4)` darkens corners.
- `land`, `cloud` and `haze` make outdoor scenes. Clouds are drawn over transparent objects.
- `focus(target="name", amount=0.5)` blurs the distance. It is left out while `shutter` motion blur is on.
- A shader of your own can color an object, see [shaders](docs/SHADERS.md).

## Agents
`scene_3d` with action guide explains everything in parts. check costs nothing and names the line of a mistake.

```json
{"action":"create","source":"sphere(1, name=\"ball\")","length":180}
{"action":"edit","layer":"ID","note":"Gold","edits":[{"do":"set","object":"ball","properties":{"color":"#ffd070","rotation":"=(0, t * 40, 0)"}},{"do":"key","object":"ball","property":"position","frames":[[0,[0,0,0]],[2,[0,1,0]]],"ease":"back"}]}
```

All edits of one call succeed together or not at all. For code animation add a Code layer over the same frames and use batch_operations layer sync with source scene or revisions.

## The older Procedural 3D layer
One instruction per line: start in seconds, shape, x y z, size, spin and color, for example `1 crystal 0 0 0 .48 42 #69ecff`. Shapes: cube, crystal, plane, sphere, cylinder, cone, torus, stars, burst. At most 4096 characters and 24 objects.
