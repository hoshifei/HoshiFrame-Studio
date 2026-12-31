"""Starting points for 3D scenes. All of them are ordinary scene texts that can be changed freely."""
from .scenes3d import START
TEMPLATES={'Glowing gem':START,
'3D title':'''# A metal title. Change the word in the next line.
word = "HOSHI"
background("#080a18", "#1d1640")
environment(sky="#5d68d8", horizon="#7a4a5c", ground="#0b0818", softbox=1.5)
title = text(word, size=1.5, depth=0.35, bevel=0.035, material=gold, name="title")
title.rotation = (0, ramp(0, 2, -55, 0, "out") + wave(0.2, -6, 6), 0)
title.scale = ramp(0, 1.2, 0.2, 1, "back")
plane((40, 40), rotation=(-90, 0, 0), position=(0, -0.8, 0), color="#0a0818", roughness=0.35, name="floor")
particles((0, 0, 0), rate=50, box=(8, 3, 3), speed=0.1, gravity=0, life=4, size=0.02, color="#ffd9a0", glow=3, name="dust")
sun((-0.4, -1, -0.8), "#fff0dd", 3)
point((3, 1.5, 2), "#8a6bff", 14)
camera((0, 0.5, 7), (0, 0, 0), fov=38)
''',
'Fireworks':'''# Fireworks over water. Times are seconds.
background("#03040f", "#141238")
environment(sky="#1a2060", horizon="#5b4aa8", ground="#02030a", softbox=0)
stars(500, 60)
colors = ["#ffcf6b", "#ff6fae", "#7ad7ff", "#b48aff", "#8dffc0"]
styles = ["ball", "willow", "ring", "palm"]
for i in range(9):
    firework((random(-3.4, 3.4), random(1.6, 3.6), random(-3, 0)), 0.6 + i * 0.5, colors[i % 5], size=random(0.7, 1.2), style=styles[i % 4])
surface(lambda x, z: noise(x * 1.4, z * 1.4, t * 0.4) * 0.05, size=(40, 40), detail=120, position=(0, -1.6, -6), color="#0a1030", metallic=0.6, roughness=0.12, name="water")
bloom(0.9, 0.9)
camera((0, 0.2, 8), (0, 1.3, 0), fov=48)
''',
'Night city':'''# A city from one house and many copies.
background("#050613", "#231a4d")
environment(sky="#2a2f7a", horizon="#5b3a6e", ground="#05050d", softbox=0.4)
house = box((0.8, 1, 0.8), color="#12162e", color2="#ffcf8a", pattern="windows", pattern_scale=5, glow=2.2, roughness=0.4, name="houses")
places = [p for p in grid(18, 1, 14, 1.25) if abs(p[0]) > 1.1]
copies(house, [(p[0], -0.5, p[2] - 6) for p in places], scale=[(1, random(1, 5), 1) for p in places])
plane((80, 80), rotation=(-90, 0, 0), position=(0, -1, 0), color="#0b0d1c", roughness=0.3, metallic=0.5, name="street")
sphere(1.4, position=(5, 7, -26), color="#fff3d6", glow=1.6, lit=False, name="moon")
particles((0, 3, -4), rate=120, box=(24, 6, 18), speed=0.2, gravity=(0, -0.25, 0), life=6, size=0.03, shape="snow", color="#ffffff", name="snow")
fog("#1c1840", 0.035)
sun((-0.6, -1, -0.3), "#8f9dff", 1.4)
camera(path([(0, 0.6, 9), (0, 1.8, 4), (0, 3.2, -1)], 0, 6), (0, 1.2, -14), fov=52)
''',
'Planet':'''# A planet with clouds, a ring and stars.
background("#02030a", "#0b0c24")
stars(900, 80)
planet = sphere(1.3, detail=80, color="#1c4fa8", color2="#4f9b57", pattern="planet", pattern_scale=1.6, roughness=0.7, bump=0.4, rotation=(0, t * 9, 12), name="planet")
sphere(1.335, detail=80, color="#ffffff", pattern="clouds", pattern_scale=2.4, roughness=1, rotation=(0, t * 13, 12), name="clouds")
torus(2.3, 0.02, color="#d9c7ff", glow=0.6, rotation=(76, 0, 8), name="ring")
copies(crystal(0.04, 0.08, color="#cabfff", name="ice"), ring(160, 2.55), rotation=[(random(0, 360), random(0, 360), 0) for i in range(160)])
environment(sky="#1a2250", horizon="#0d1030", ground="#020208", softbox=0, strength=0.5)
sun((-1, -0.25, -0.6), "#fff4e0", 4)
camera(orbit((0, 0, 0), 6, 1.2, 0.03), "planet", fov=36)
''',
'Blossom tree':'''# A tree that grows from code, with falling petals.
background("#1b1f4a", "#f3a6c8")
environment(sky="#ffd3e6", horizon="#ff9fc4", ground="#3a2440", softbox=0.6)
seed(5)
tips = []
def branch(p, d, length, width, level, begin):
    q = (p[0] + d[0] * length, p[1] + d[1] * length, p[2] + d[2] * length)
    mid = (p[0] + d[0] * length * 0.5 + random(-0.05, 0.05), p[1] + d[1] * length * 0.5, p[2] + d[2] * length * 0.5 + random(-0.05, 0.05))
    tube([p, mid, q], radius=width, end_radius=width * 0.68, color="#4a2d35", roughness=0.9, detail=8, reveal=ramp(begin, begin + 0.6))
    if level == 0:
        tips.append(q)
        return
    for i in range(3):
        a = random(0, 6.28)
        s = random(0.45, 0.8)
        n = normalize((d[0] + cos(a) * s, d[1] + random(0.05, 0.3), d[2] + sin(a) * s))
        branch(q, n, length * 0.74, width * 0.66, level - 1, begin + 0.45)
branch((0, -1.6, 0), (0, 1, 0), 1.1, 0.11, 4, 0)
cloud = [(p[0] + random(-0.16, 0.16), p[1] + random(-0.12, 0.16), p[2] + random(-0.16, 0.16)) for p in tips for i in range(9)]
copies(sphere(0.055, detail=8, color="#ffb3d2", roughness=0.6, glow=0.15, scale=ramp(2.2, 4, 0, 1, "back"), name="blossoms"), cloud, scale=[random(0.6, 1.5) for p in cloud], colors=[mix("#ff8dbb", "#fff0f7", random(0, 1)) for p in cloud])
plane((30, 30), rotation=(-90, 0, 0), position=(0, -1.6, 0), color="#e58fb6", roughness=0.8, name="ground")
particles((0, 1.6, 0), rate=26, start=2.6, box=(3.4, 0.8, 3.4), speed=0.15, gravity=(0.12, -0.35, 0), turbulence=0.5, life=6, size=0.05, shape="petal", spin=90, color="#ffc4dc", end_size=0.05, name="petals")
sun((-0.5, -1, -0.5), "#fff1dc", 3)
camera(orbit((0, 0.2, 0), 6.4, 0.9, 0.025), (0, 0.4, 0), fov=42)
''',
'Particle word':'''# Light that gathers to a word and flies apart again.
word = "2027"
background("#05060f", "#120f2e")
particles((0, 0, 0), points=text_points(word, 9000, size=1.7), gather=keys([(0, 0), (1.8, 1), (4, 1), (5, 0)], "smooth"), scatter=5, size=0.018, color="#ffd27a", glow=2.2, twinkle=0.5, name="word")
bloom(0.8, 0.8)
camera((wave(0.1, -0.5, 0.5), 0.2, 7), (0, 0, 0), fov=40)
''',
'Sound bars':'''# Bars that follow the sound. Press Listen to measure the sound of the timeline.
background("#070812", "#1a1236")
for i in range(24):
    a = i / 24 * 6.2832
    band = ["bass", "mid", "high"][i % 3]
    box((0.22, 1, 0.22), position=(cos(a) * 2, 0, sin(a) * 2), rotation=(0, -a * 57.3, 0), scale=(1, 0.15 + audio(band) * 1.8, 1), color=hsv(i / 24, 0.6, 1), glow=0.4 + audio(band) * 2, bevel=0.03)
sphere(0.7, material=chrome, scale=1 + audio("beat") * 0.25, name="ball")
plane((20, 20), rotation=(-90, 0, 0), position=(0, -0.55, 0), color="#0d0c1e", roughness=0.15, metallic=0.6)
sun((-0.4, -1, -0.5), "#ffffff", 2)
camera(orbit((0, 0, 0), 6, 2.6, 0.05), (0, 0, 0), fov=42)
''',
'Logo':'''# A logo from an outline. Use "star", "heart", "gear" or an SVG path such as "M0 0 L1 0 L1 1 Z".
extrude("star", depth=0.3, bevel=0.04, material=gold, rotation=(0, ramp(0, 1.6, -180, 0, "out"), 0), scale=ramp(0, 1, 0, 1, "back"), name="logo")
torus(1.35, 0.035, material=neon, color="#8f7bff", scale=ramp(0.4, 1.3, 0, 1, "out"), name="ring")
environment(sky="#8fa2ff", horizon="#ffc79a", ground="#120d20", softbox=1.4)
sun((-0.4, -1, -0.8), "#ffffff", 3)
camera((0, 0, 5), (0, 0, 0), fov=42)
''',
'Perfume bottle':'''# A product on a mirror floor. Change the name in the next line.
brand = "AURÉLIA"
background("#140c12", "#3a1d22", kind="radial")
environment("#8a6a78", "#3b2430", "#120a0e", strength=1.1, softbox=1.4)
shadows(3, softness=1.2)
occlusion(1, 0.4)
plane((14, 14), rotation=(-90, 0, 0), color="#1b1014", roughness=0.18, mirror=0.35, name="floor")
box((1.5, 1.9, 0.75), bevel=0.16, position=(0, 0.97, 0), material="clear glass", name="bottle")
box((1.2, 1.05, 0.5), bevel=0.1, position=(0, 0.66, 0), color="#ff9d4a", glass=1, roughness=0.03, name="liquid")
cylinder(0.24, 0.22, position=(0, 2.03, 0), material="gold", name="neck")
box((0.62, 0.62, 0.62), bevel=0.08, position=(0, 2.45, 0), material="lacquer", name="cap")
text(brand, size=0.2, depth=0.02, position=(0, 0.95, 0.4), material="gold", font="Georgia", name="label")
spot((-3, 5, 3), (0, 0.8, 0), "#ffe2c0", 60, angle=30, width=0.6)
spot((4, 3.5, -2), (0, 1, 0), "#ff9ac0", 50, angle=34, width=0.4)
particles((0, 1.4, -1.2), rate=60, life=4, speed=0.12, spread=180, box=(5, 2.5, 1.5), gravity=0, size=0.03, colors=["gold", "#ff9ac0", "white"], brightness_vary=0.8, glow=3, name="dust")
camera(orbit((0, 1.2, 0), radius=6, speed=0.02, height=0.5), (0, 1.25, 0), fov=34)
focus(target="bottle", amount=0.7)
bloom(0.5)
''',
'Mountain valley':'''# Land with clouds and air. Another seed gives other mountains.
background("#6f9fd4", "#ecd8c4")
environment("#7fa8d8", "#d8c8b8", "#4a4438", softbox=0)
shadows(1)
sun((-0.7, -0.5, -0.35), "#ffe4c0", 4)
land(size=(80, 14, 80), form="mountains", seed=4, valley=0.7, features=4, detail=512, name="mountains")
cloud((-12, 15, -20), (26, 6, 12), density=1.2, cover=0.65, drift=(0.3, 0, 0), seed=2, name="cloud left")
cloud((14, 17, -28), (32, 7, 14), density=1, cover=0.6, drift=(0.3, 0, 0), seed=8, name="cloud right")
haze("#cfdcf0", density=0.01, falloff=0.12, noise=0.5, light=0.3, reach=90)
camera((ramp(0, 10, -2, 2), 6.5, ramp(0, 10, 30, 22)), (0, 5, 0), fov=44)
''',
'Stage lights':'''# Visible beams of light. Change the word in the next line.
word = "LIGHT"
background("#05060d")
shadows(3, softness=1)
plane((30, 30), rotation=(-90, 0, 0), color="#20222e", roughness=0.3, mirror=0.2, name="floor")
text(word, size=1.3, depth=0.3, position=(0, 0.9, 0), color="#d8dcf0", roughness=0.3, name="title")
spot((-4, 6, -3), (wave(0.2, -2, 1), 0, 0.5), "#4a7dff", 160, angle=18)
spot((4, 6, -3), (wave(0.2, 2, -1), 0, 0.5), "#ff4a9a", 160, angle=18)
spot((0, 7, -4), (0, 0.5, 0), "#ffffff", 100, angle=14)
haze(density=0.06, noise=0.8, light=1.3, falloff=0.1, reach=22)
camera((0, 1.6, 7), (0, 1.4, 0), fov=45)
''',
'Nebula and star':'''# A glowing cloud in space with a star that throws out light.
background("#02020a")
stars(900, 60)
cloud((0, 0, -2), (13, 7, 6), form="nebula", color="#ff5ac0", color2="#2a3dff", glow=1.3, density=0.5, cover=0.62, seed=5, name="pink cloud")
cloud((3, -1, -3), (9, 5, 5), form="nebula", color="#4ae0ff", color2="#4a1bd0", glow=1, density=0.45, cover=0.55, seed=11, name="blue cloud")
sphere(0.35, position=(-2, 0.4, 0), color="#ffcf8a", glow=5, name="star")
particles((-2, 0.4, 0), rate=400, life=3, speed=0.9, spread=180, gravity=0, vortex=3, axis=(0.2, 1, 0.1), size=0.03, colors=["#ffcf8a", "#ff7ad0", "#7af0ff"], glow=3, name="sparks")
camera((ramp(0, 8, -1, 1), 0, 8), (0, 0, 0), fov=50)
''',
'Glass and gems':'''# Clear glass, frosted glass, a diamond and glazed clay.
background("#0c1020", "#1c2444")
shadows(2, softness=2)
occlusion(1.2, 0.6)
plane((30, 30), rotation=(-90, 0, 0), color="#39415c", roughness=0.8, name="floor")
torus(0.8, 0.28, position=(-3, 1.1, 0), rotation=(20, t * 20, 0), material="clear glass", name="ring")
sphere(0.9, position=(-0.8, 0.9, 0), material="frosted glass", name="ball")
crystal(0.6, 1.6, position=(1.2, 0.85, 0), rotation=(0, t * 30, 0), material="diamond", name="diamond")
box((1.2, 1.2, 1.2), bevel=0.06, position=(3.1, 0.6, -0.3), rotation=(0, 30, 0), material="ceramic", name="block")
box((9, 1.4, 0.2), position=(0, 0.7, -2), pattern="checker", color="#ffb04a", color2="#5a2bd8", pattern_scale=2, name="wall")
particles((0, 0, 0), rate=200, life=2, speed=0.4, spread=60, gravity=0, size=0.03, source="block", color="cyan", glow=4, attract=(1.2, 2.6, 0), pull=0.6, name="sparks")
sun((-0.6, -1, -0.5), "#fff0dc", 3, width=2)
sun((0.8, -0.7, -0.2), "#8aa8ff", 1.2, width=1)
camera((0, 2.2, 9), (0, 1.2, 0), fov=40)
'''}
