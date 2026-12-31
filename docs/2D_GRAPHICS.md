# 2D graphics

A 2D Graphic layer is a short text that draws vector shapes, letters, charts and motion. It stays sharp at every size, is transparent where nothing is drawn, and stays editable. Open the workspace **Creative Coding**, press **2D graphic**, then **New graphic** for a template or an empty one.

The point (0, 0) is the top left corner and y points down. `W` and `H` are the size of the frame in units, 1080 on the short side. `cx` and `cy` are the middle, `t` is seconds since the start of the layer.

```python
title = "Sales"
background("#10121f")
text(title, size=90, position=(cx, 200), reveal=ramp(0, 0.6), name="title")
for i, v in enumerate([3, 6, 9]):
    rect((120, v * 60), 12, position=(cx - 200 + i * 200, 900 - v * 30), fill="#4fe3ff")
```

- Click a shape to select it and drag it. Hold Alt for no snapping, Shift for one axis or steps of 15 degrees. Arrow keys move by one unit, with Shift by ten. Each change is written into the text.
- **SVG**: drag a file into the workspace. Scripts, links and animations in it are left out, and HoshiFrame tells you so.
- **Save as an asset** keeps a graphic for other projects. Plain values at the top, such as `title`, can be changed at each use.
- A graphic with fixed positions does not rearrange itself for another shape. Use `W`, `H`, `cx` and `cy` when a graphic should fit both wide and tall videos.

The text is read by HoshiFrame itself and never given to Python. There are no imports, files or network.

## Functions
<!-- functions: written by tools/docs.py -->
| Function | Meaning |
|---|---|
| `rect(size=(400, 240), radius=0, position=(cx, cy), fill="#8a4dff")` | A rectangle around its position. radius rounds the corners. |
| `circle(radius=120, position=..., fill=...)` | A circle. |
| `ellipse(size=(300, 200))` | An ellipse. |
| `line((x, y), (x, y), stroke="white", stroke_width=6)` | A straight line. |
| `polygon([(x, y), ...], closed=True, smooth=False)` | A shape or line through points. smooth makes it round. |
| `star(5, radius=120, inner=0.45)` | A star. inner=1 gives a regular polygon. |
| `arc(radius=120, thickness=40, begin=0, end=270)` | A part of a ring, clockwise from the top. thickness equal to radius gives a slice. |
| `path("M 0 0 C ...", to="M ...", morph=ramp(0, 1))` | SVG path data with curves. With to and morph it becomes another shape. |
| `text("Hello", size=80, font="Segoe UI", weight=600, reveal=ramp(0, 1), by="letter", style="rise")` | Text, sharp at every size. reveal from 0 to 1 brings it in by letter, word or line. Styles: fade, rise, drop, pop, slide, lift, type, turn. along="M ..." puts it on a path. |
| `counter(ramp(0, 2, 0, 2500), size=120, digits=0, prefix="$", suffix="")` | A number that may change over time. |
| `image("asset name", size=(400, 300), fit="cover", radius=20)` | A picture that was added to this graphic. |
| `svg("asset name", width=400)` | An SVG drawing that was added to this graphic. |
| `group("name", position=..., opacity=..., clip="M ...")` | Holds other objects: with group("name"): and indented lines. They move, fade and blur together. clip cuts them to a shape. |
| `copies(object, points, scale=1, rotation=0, colors=[...], delay=0.05)` | Repeats an object at points. delay lets each copy start later. |
| `background(color, color2, gradient="linear", angle=90)` | A filled background. Without it the graphic is transparent. |
| `motion_blur(angle=180, samples=6)` | Smears what moves. More samples take longer. |
| `follow([(x, y), ...] or "M ...", start, stop, "smooth")` | A position that moves along a line. |
| `facing(points, start, stop)` | The direction of follow(), for rotation. |
| `grid(x, y, gap)` | Points in rows around the middle. |
| `ring(count, radius)` | Points on a circle. |
| `scatter(count, (width, height))` | Random points. |
| `along(points or "M ...", count)` | Evenly spaced points on a line. |
| `distance((x, y), (x, y))` | How far two points are apart. |
| `range(count)` | Whole numbers for a loop. |
| `keys([(0, a), (2, b)], "smooth")` | Keyframes. Eases: linear, smooth, smoother, in, out, expo, back, bounce, elastic, hold. |
| `ramp(start, stop, a, b, "smooth")` | From a to b between two times. |
| `wave(speed, low, high)` | Up and down, speed times each second. |
| `pulse(time, length)` | A quick flash that fades. |
| `when(t > 2, a, b)` | One of two values, for each frame. |
| `mix(a, b, amount)` | Between two numbers, positions or colors. |
| `audio("bass")` | The sound that was measured for this layer, 0 to 1: level, bass, mid, high, beat. |
| `random(low, high) or random(list)` | Always the same numbers for the same seed. |
| `seed(7)` | Starts another series of random numbers. |
| `len(list)` | How many items. |
| `set("name", position=(0, 1, 0))` | Changes an object that already exists. |
| `key("name", "position", [(0, a), (2, b)])` | Keyframes for an object that already exists. |
| `remove("name")` | Removes an object and what is inside of it. |
| `marker(time, "text")` | A moment that the timeline and code animation can use. |
| `print(value)` | Shows a value in the console. |
| `min(a, b)` | The smaller one. |
| `max(a, b)` | The larger one. |
| `int(x)` | Whole number below. |
| `round(x, digits)` | Rounded number. |
| `str(x)` | As text. |
| `pow(a, b)` | Power. |
| `enumerate(list)` | Numbers and items. |
| `zip(a, b)` | Two lists side by side. |
| `hsv(hue, 1, 1)` | A color from the color wheel, 0 to 1. |
<!-- end -->
