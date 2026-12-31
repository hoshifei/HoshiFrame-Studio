# HoshiFrame link for Blender. Open this file in Blender's own Text Editor and press Run Script there.
# HoshiFrame never runs it. It writes hoshi-link.json beside the render output, with the frame rate,
# the first frame, the scene markers and the name of the .blend file. It sends nothing anywhere.
import bpy, json, os

scene = bpy.context.scene
folder = os.path.dirname(bpy.path.abspath(scene.render.filepath)) or bpy.path.abspath('//')
os.makedirs(folder, exist_ok=True)
data = {
    'format': 'hoshi-link', 'version': 1,
    'fps': scene.render.fps / scene.render.fps_base,
    'start': scene.frame_start, 'end': scene.frame_end,
    'source': bpy.data.filepath,
    'markers': [{'frame': m.frame, 'name': m.name} for m in sorted(scene.timeline_markers, key=lambda m: m.frame)],
}
path = os.path.join(folder, 'hoshi-link.json')
with open(path, 'w', encoding='utf8') as f:
    json.dump(data, f, indent=1)
print('HoshiFrame link written:', path)
