import bpy
import sys
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
output = args[0] if args else "output/scene.mp4"

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 8
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
scene.render.resolution_percentage = 100
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 96
scene.render.image_settings.file_format = "PNG"
scene.render.ffmpeg.format = "MPEG4"
scene.render.ffmpeg.codec = "H264"
scene.render.filepath = output.rsplit(".", 1)[0] + "_"
scene.world.color = (0.025, 0.035, 0.06)

def mat(name, color, roughness=0.82):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = roughness
    return m

road = mat("Asphalt", (0.055, 0.065, 0.085))
sidewalk = mat("Pavement", (0.30, 0.32, 0.35))
yellow = mat("Sign yellow", (0.95, 0.61, 0.08))
blue = mat("Character blue", (0.055, 0.22, 0.62))
skin = mat("Skin", (0.72, 0.43, 0.27))
hair = mat("Hair", (0.025, 0.022, 0.03))
window = mat("Warm windows", (0.95, 0.58, 0.19))
brick = mat("Building", (0.18, 0.21, 0.28))
cream = mat("Arcade facade", (0.42, 0.29, 0.22))

def cube(name, location, dimensions, material, bevel=0.04):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        mod = obj.modifiers.new("Rounded block edges", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return obj

cube("Road", (0, 1, -0.18), (18, 30, 0.3), road)
cube("Left sidewalk", (-5.1, 1, -0.02), (2.2, 30, 0.35), sidewalk)
cube("Right sidewalk", (5.1, 1, -0.02), (2.2, 30, 0.35), sidewalk)
for y in range(-10, 15, 5):
    cube("Road marking", (0, y, -0.015), (0.12, 1.8, 0.025), yellow, 0.0)

for side in (-1, 1):
    for i, y in enumerate((-5, 2, 9)):
        x = side * 7.0
        height = 5.5 + (i % 2) * 1.2
        cube("Town building", (x, y, height / 2), (4.0, 5.5, height), brick if i != 1 else cream, 0.12)
        for floor in range(2):
            for col in range(2):
                cube("Lit window", (x - side * 0.8 + col * side * 1.35, y - 2.78, 1.5 + floor * 1.7), (0.85, 0.08, 1.05), window, 0.025)

cube("Arcade sign", (0, 8.0, 4.1), (5.0, 0.25, 0.8), yellow, 0.1)
cube("Arcade doorway", (0, 7.7, 1.45), (1.7, 0.15, 2.9), hair, 0.03)
for x in (-1.35, 1.35):
    cube("Arcade column", (x, 7.65, 1.8), (0.22, 0.35, 3.6), yellow, 0.03)

# Character assembled from separate block-shaped pieces.
root = bpy.data.objects.new("Character root", None)
scene.collection.objects.link(root)
pieces = [
    cube("Torso", (0, 0, 1.65), (0.95, 0.48, 1.15), blue),
    cube("Head", (0, -0.02, 2.55), (0.82, 0.72, 0.82), skin),
    cube("Hair cap", (0, 0.0, 2.98), (0.86, 0.75, 0.18), hair),
    cube("Left leg", (-0.25, 0, 0.65), (0.34, 0.4, 0.9), hair),
    cube("Right leg", (0.25, 0, 0.65), (0.34, 0.4, 0.9), hair),
    cube("Left arm", (-0.65, 0, 1.72), (0.28, 0.38, 1.0), skin),
    cube("Right arm", (0.65, 0, 1.72), (0.28, 0.38, 1.0), skin),
]
for piece in pieces:
    piece.parent = root

root.location = (0, -1.5, 0)
root.keyframe_insert(data_path="location", frame=1)
root.location = (0, 0.0, 0)
root.keyframe_insert(data_path="location", frame=48)
root.location = (0, 1.0, 0)
root.keyframe_insert(data_path="location", frame=96)

for piece in pieces:
    if "leg" in piece.name.lower() or "arm" in piece.name.lower():
        piece.rotation_mode = "XYZ"
        piece.rotation_euler[0] = -0.16
        piece.keyframe_insert(data_path="rotation_euler", frame=1)
        piece.rotation_euler[0] = 0.16
        piece.keyframe_insert(data_path="rotation_euler", frame=13)
        piece.rotation_euler[0] = -0.16
        piece.keyframe_insert(data_path="rotation_euler", frame=25)
        # Blender 5 uses layered Actions rather than the old action.fcurves API.
        # Insert the complete walk cycle explicitly so this works across Blender versions.
        for frame, angle in ((37, 0.16), (49, -0.16), (61, 0.16),
                             (73, -0.16), (85, 0.16), (96, -0.16)):
            piece.rotation_euler[0] = angle
            piece.keyframe_insert(data_path="rotation_euler", frame=frame)

bpy.ops.object.camera_add(location=(8.5, -12.5, 6.8))
camera = bpy.context.object
camera.data.lens = 48
scene.camera = camera

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()

aim(camera, (0, 2.0, 1.8))
camera.keyframe_insert(data_path="location", frame=1)
camera.keyframe_insert(data_path="rotation_euler", frame=1)
camera.location = (6.2, -8.0, 5.4)
aim(camera, (0, 3.0, 1.9))
camera.keyframe_insert(data_path="location", frame=96)
camera.keyframe_insert(data_path="rotation_euler", frame=96)

bpy.ops.object.light_add(type="AREA", location=(1, -4, 10))
key = bpy.context.object
key.data.energy = 1500
key.data.shape = "DISK"
key.data.size = 8
bpy.ops.object.light_add(type="AREA", location=(-7, 3, 5))
fill = bpy.context.object
fill.data.energy = 700
fill.data.color = (0.35, 0.5, 1.0)
fill.data.size = 7

scene.view_settings.view_transform = "AgX"
bpy.ops.render.render(animation=True)
