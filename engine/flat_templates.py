"""Ready 2D graphics. Each one is a short text that can be changed completely."""
from .flat import START
FLAT_TEMPLATES={
'Title':START,
'Empty':'''# Transparent canvas. Its shorter side is always 1080 points; cx and cy are the middle.
circle(140, position=(cx, cy), fill="#8a4dff", name="disc")
''',
'Lower third':'''# A name plate. It comes in, stays, and leaves before the end.
name = "Alex Morgan"
role = "Director of Photography"
out = duration - 0.7
with group("plate", position=(120, H - 210), opacity=ramp(out, out + 0.5, 1, 0)):
    rect((720, 150), 20, position=(ramp(0, 0.7, -500, 360), 0), fill="#17142e", fill_opacity=0.92, shadow="black", name="panel")
    rect((12, 150), 6, position=(6, 0), scale=ramp(0.1, 0.6, (1, 0), (1, 1)), fill="#ff7ac8", fill2="#8a4dff", gradient="linear", angle=90, name="bar")
    text(name, size=58, weight=700, align="left", position=(48, -24), fill="white", reveal=ramp(0.35, 1.0), name="name")
    text(role, size=32, weight=400, align="left", position=(48, 36), fill="#c9b8ff", reveal=ramp(0.6, 1.2), style="fade", name="role")
''',
'Bar chart':'''# Change the names and values. The bars and numbers grow together.
background("#0e1026", "#1c1440")
data = [("Mon", 42), ("Tue", 65), ("Wed", 58), ("Thu", 91), ("Fri", 120), ("Sat", 76)]
colors = ["#4fe3ff", "#6aa8ff", "#8a7bff", "#b46bff", "#ff7ac8", "#ffb067"]
top = 120
text("Visitors per day", size=72, weight=700, position=(cx, 130), reveal=ramp(0, 0.8), name="heading")
for i in range(5):
    line((cx - 700, 900 - i * 160), (cx + 700, 900 - i * 160), stroke="white", stroke_width=2, stroke_opacity=0.12, trim_end=ramp(0.1 + i * 0.08, 0.8 + i * 0.08))
for i, (day, value) in enumerate(data):
    x = cx - 575 + i * 230
    begin = 0.5 + i * 0.12
    high = value / top * 640
    rect(ramp(begin, begin + 0.9, (120, 0), (120, high), "out"), 18, position=ramp(begin, begin + 0.9, (x, 900), (x, 900 - high / 2), "out"), fill=colors[i], name=day + " bar")
    counter(ramp(begin, begin + 0.9, 0, value, "out"), size=44, position=ramp(begin, begin + 0.9, (x, 860), (x, 860 - high), "out"), opacity=ramp(begin, begin + 0.3), fill="white", name=day + " value")
    text(day, size=36, weight=400, position=(x, 955), fill="#b9b4dd", opacity=ramp(begin, begin + 0.4), name=day)
''',
'Infographic':'''# Three rings with numbers and a line that joins them.
background("#f6f3ff", "#e3dcff")
text("How we spend the day", size=78, weight=700, fill="#231a4a", position=(cx, 170), reveal=ramp(0, 0.9), by="word", name="heading")
parts = [("Sleep", 33, "#6a5cff"), ("Work", 38, "#ff5fa8"), ("Free time", 29, "#16b8a6")]
path("M " + str(cx - 560) + " 560 L " + str(cx + 560) + " 560", stroke="#c9bdf5", stroke_width=6, dash=(4, 22), trim_end=ramp(0.3, 1.4), name="join")
for i, (label, share, color) in enumerate(parts):
    begin = 0.5 + i * 0.35
    with group(label, position=(cx - 560 + i * 560, 560), scale=ramp(begin, begin + 0.6, (0.4, 0.4), (1, 1), "back"), opacity=ramp(begin, begin + 0.25)):
        circle(190, fill="white", shadow="#4a3aa0", shadow_blur=50, shadow_offset=(0, 24), shadow_opacity=0.3)
        arc(160, 28, 0, 360, fill="#ece7ff")
        arc(160, 28, 0, ramp(begin + 0.3, begin + 1.5, 0, share * 3.6), fill=color)
        counter(ramp(begin + 0.3, begin + 1.5, 0, share), size=92, weight=700, suffix="%", fill="#231a4a")
        text(label, size=46, position=(0, 265), fill="#4b4177")
''',
'Shape morph':'''# One outline turns into another. Paste path data of your own.
background("#101226")
drop = "M 0 -190 C 70 -80 130 -10 130 70 C 130 145 70 190 0 190 C -70 190 -130 145 -130 70 C -130 -10 -70 -80 0 -190 Z"
heart = "M 0 -70 C 50 -190 210 -170 210 -40 C 210 70 90 130 0 210 C -90 130 -210 70 -210 -40 C -210 -170 -50 -190 0 -70 Z"
beat = 1 + 0.05 * wave(1.2)
path(drop, to=heart, morph=ramp(0.6, 1.6, 0, 1, "smoother"), position=(cx, cy), scale=(beat, beat), fill="#4fb8ff", fill2="#ff4f8b", gradient="linear", angle=70, glow=0.5, name="shape")
r = copies(circle(9, fill="#ff9ec7", opacity=ramp(1.5, 2.4, 1, 0), scale=ramp(1.4, 2.4, (1, 1), (0.2, 0.2))), ring(24, 330), delay=0.01)
''',
'Moving along a path':'''# The arrow follows a line that draws itself.
background("#0b1a2b", "#123a4d")
way = "M 200 820 C 500 250 760 950 1000 560 S 1450 180 1720 300"
path(way, stroke="#37e0c8", stroke_width=10, trim_end=ramp(0.2, 3, 0, 1, "smoother"), name="line")
path(way, stroke="white", stroke_width=3, stroke_opacity=0.25, dash=(3, 18), name="plan")
polygon([(34, 0), (-24, -24), (-10, 0), (-24, 24)], pivot=(0, 0), position=follow(way, 0.2, 3, "smoother"), rotation=facing(way, 0.2, 3, "smoother"), fill="white", glow=0.8, name="arrow")
for i, (x, y, label) in enumerate([(200, 820, "Start"), (1000, 560, "Halfway"), (1720, 300, "Goal")]):
    circle(18, position=(x, y), fill="#ffcf5c", scale=ramp(0.1 + i * 1.35, 0.5 + i * 1.35, (0, 0), (1, 1), "back"))
    text(label, size=40, position=(x + (110 if i == 1 else 0), y + 64), fill="white", reveal=ramp(0.2 + i * 1.35, 0.8 + i * 1.35))
''',
'Sound bars':'''# Press More, Listen to the timeline sound. Then the bars follow the music.
n = 40
level = 0.25 + 0.75 * audio("level")
for i in range(n):
    band = "bass" if i < 12 else "mid" if i < 28 else "high"
    high = 30 + 460 * audio(band) * (0.45 + 0.55 * wave(0.7 + i % 7 * 0.13, 0, 1, i * 0.21))
    rect((22, high), 11, position=(cx - 780 + i * 40, cy), fill="#ff7ac8", fill2="#6a5cff", gradient="linear", angle=90, name="bar " + str(i + 1))
''',
'Countdown':'''# Five seconds. The ring empties while the number changes.
background("#14101f", "#2c1436", gradient="radial")
left = 5 - min(5, t)
arc(330, 24, 0, 360, position=(cx, cy), fill="white", fill_opacity=0.1)
arc(330, 24, 0, left * 72, position=(cx, cy), fill="#ff9a5c", glow=0.7, name="ring")
counter(max(0, left + 0.49), size=330, weight=700, position=(cx, cy), fill="white", stop=5, name="number")
text("GO!", size=300, weight=900, position=(cx, cy), fill="#ffcf5c", start=5, reveal=ramp(5, 5.3), by="all", style="pop", name="go")
''',
'Kinetic words':'''# Each word has a moment of its own.
background("#ff4f6d", "#ff8a3d", angle=45)
words = ["Make", "every", "frame", "count"]
beat = 0.7
for i, w in enumerate(words):
    last = i == len(words) - 1
    text(w, size=300, weight=900, position=(cx, cy), start=i * beat, stop=duration if last else (i + 1) * beat, scale=ramp(i * beat, i * beat + 0.35, (1.6, 1.6), (1, 1), "out"), reveal=ramp(i * beat, i * beat + 0.3), style="rise", fill="white", name=w)
rect((ramp(4 * beat - 0.5, 4 * beat, 0, 700), 18), 9, position=(cx, cy + 210), fill="#2a0f2e", name="line")
''',
'Pattern':'''# A quiet moving background from one shape.
background("#120f2b", "#251a5c", angle=50)
for j in range(11):
    for i in range(20):
        beat = wave(0.3, 0, 1, -(i + j) * 0.035)
        circle(5 + 14 * beat, position=(i * 100 + 10, j * 104 + 20), fill="#7f6bff", opacity=0.15 + 0.4 * beat)
''',
}
