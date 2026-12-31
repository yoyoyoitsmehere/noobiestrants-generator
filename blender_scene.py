import bpy, sys, math
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
output = args[0] if args else "output/scene.mp4"
duration = float(args[1]) if len(args) > 1 else 68.0
fps = 24
frames = max(240, int(duration * fps))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.eevee.taa_render_samples = 4
scene.render.resolution_x = 540
scene.render.resolution_y = 960
scene.render.resolution_percentage = 100
scene.render.fps = fps
scene.frame_start = 1
scene.frame_end = frames
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = output.rsplit(".", 1)[0] + "_"
scene.world.color = (0.045, 0.055, 0.075)

def material(name, color, emission=0.0):
    m=bpy.data.materials.new(name); m.diffuse_color=(*color,1); m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*color,1)
    bs.inputs["Roughness"].default_value=.78
    if emission:
        bs.inputs["Emission Color"].default_value=(*color,1)
        bs.inputs["Emission Strength"].default_value=emission
    return m

asphalt=material("Midnight asphalt",(.025,.035,.055))
concrete=material("Concrete",(.20,.23,.29))
brick=material("Dark brick",(.12,.15,.22))
gold=material("Arcade gold",(.95,.48,.035),1.2)
neon=material("Neon cyan",(.015,.65,.95),1.8)
skin=material("Mason skin",(.62,.34,.20))
blue=material("Mason jacket",(.035,.12,.55))
dark=material("Dark clothes",(.018,.025,.045))
glass=material("Cabinet screen",(.01,.08,.14),.7)
white=material("Text white",(.85,.91,1),.3)
red=material("Warning red",(.8,.025,.025),.8)

def cube(name, loc, dims, mat, bevel=.05):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o=bpy.context.object; o.name=name; o.dimensions=dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        b=o.modifiers.new("Soft block edges","BEVEL"); b.width=bevel; b.segments=2
    return o

def text_obj(body, loc, size, mat, rot=(math.pi/2,0,0)):
    bpy.ops.object.text_add(location=loc, rotation=rot)
    o=bpy.context.object; o.data.body=body; o.data.size=size
    o.data.extrude=.008; o.data.materials.append(mat); return o

def character(x,y,z=0, jacket=blue, name="Mason"):
    root=bpy.data.objects.new(name+" root",None); scene.collection.objects.link(root)
    parts=[
      cube(name+" torso",(x,y,z+1.55),(.85,.48,1.05),jacket),
      cube(name+" head",(x,y-.02,z+2.35),(.72,.68,.72),skin),
      cube(name+" hair",(x,y,z+2.73),(.76,.7,.18),dark),
      cube(name+" left leg",(x-.22,y,z+.58),(.3,.38,.82),dark),
      cube(name+" right leg",(x+.22,y,z+.58),(.3,.38,.82),dark),
      cube(name+" left arm",(x-.56,y,z+1.58),(.25,.36,.88),skin),
      cube(name+" right arm",(x+.56,y,z+1.58),(.25,.36,.88),skin)]
    for p in parts: p.parent=root
    for frame,xx in ((1,x-.35),(frames,x+.35)):
      root.location.x=xx; root.keyframe_insert(data_path="location",frame=frame)
    for p in parts:
      if "leg" in p.name:
        for fr,a in ((1,-.18),(12,.18),(24,-.18)):
          p.rotation_euler[0]=a; p.keyframe_insert(data_path="rotation_euler",frame=fr)
        for fr in range(36,frames+1,24):
          p.rotation_euler[0]=.18 if (fr//12)%2 else -.18
          p.keyframe_insert(data_path="rotation_euler",frame=fr)
    return root

def cabinet(x,y,screen_text="INSERT COIN"):
    cube("Arcade cabinet",(x,y,1.35),(1.05,.75,2.7),dark,.1)
    cube("Arcade screen",(x,y-.39,1.85),(.78,.045,.85),glass,.02)
    text_obj(screen_text,(x-.34,y-.425,1.7),.12,neon)
    cube("Control panel",(x,y-.48,1.18),(.88,.34,.12),gold,.03)
    for dx in (-.22,.22):
      bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=.07, location=(x+dx,y-.53,1.29))
      bpy.context.object.data.materials.append(red)

# Seven distinct story locations laid out along the X axis.
centers=[0,18,36,54,72,90,108]
# 1: quiet town street
c=centers[0]
cube("Street",(c,0,-.2),(15,18,.4),asphalt)
for side in (-1,1):
  cube("Town building",(c+side*5,2,2.8),(4,7,5.6),brick)
  for z in (1.7,3.5):
    for dx in (-.9,.9): cube("Glowing window",(c+side*5+dx,-1,z),(.65,.08,.9),gold,.02)
character(c,-2)
# 2: glowing arcade exterior
c=centers[1]
cube("Arcade pavement",(c,0,-.2),(13,14,.4),asphalt)
cube("Arcade facade",(c,1,3),(8,1,6),brick)
cube("Arcade sign",(c,-.0,5.6),(6,.25,.9),gold)
text_obj("ARCADE",(c-2.0,-.16,5.35),.72,white)
cube("Open doorway",(c,-.03,1.5),(2,.18,3),dark)
for x in (c-2.5,c+2.5): cube("Neon trim",(x,-.12,2.8),(.16,.18,4.7),neon)
character(c-3,-3)
# 3: empty arcade interior with rows of machines
c=centers[2]
cube("Arcade floor",(c,0,-.2),(14,16,.4),concrete)
cube("Arcade back wall",(c,4,3),(14,.5,6),brick)
for x in (c-4,c-2,c,c+2,c+4): cabinet(x,1)
# 4: leaderboard reveal
c=centers[3]
cube("Leaderboard room floor",(c,0,-.2),(13,14,.4),asphalt)
cube("Leaderboard wall",(c,2,3),(10,.5,6),brick)
cube("Leaderboard screen",(c,-.0,3.6),(7,.22,3.7),glass)
text_obj("HIGH SCORES",(c-2.7,-.14,4.8),.48,gold)
text_obj("MASON     9999999",(c-2.65,-.15,3.65),.31,white)
text_obj("PLAYER TWO  ???????",(c-2.65,-.15,2.9),.22,neon)
# 5: machine warning
c=centers[4]
cube("Dark arcade floor",(c,0,-.2),(13,14,.4),asphalt)
cabinet(c,-.3,"YOU'RE LATE")
cube("Red warning panel",(c,-.65,3.3),(3.8,.12,.65),red)
text_obj("YOU'RE LATE",(c-1.6,-.73,3.15),.4,white)
# 6: reflection and second player
c=centers[5]
cube("Mirror room floor",(c,0,-.2),(13,14,.4),asphalt)
cube("Mirror frame",(c,1,2.7),(5,.25,5.2),gold)
cube("Mirror glass",(c, .82,2.7),(4.5,.12,4.7),glass)
character(c-1.3,-2)
character(c+1.3,-1,jacket=red,name="Player Two")
# 7: morning closed arcade
c=centers[6]
cube("Morning sidewalk",(c,0,-.2),(14,14,.4),concrete)
cube("Closed arcade facade",(c,1,3),(8,.7,6),brick)
cube("Closed door",(c,-.0,1.5),(2,.15,3),dark)
cube("Final leaderboard",(c,-.45,4.1),(5,.2,2.2),glass)
text_obj("MASON + YOU",(c-1.9,-.58,4.25),.35,gold)
text_obj("GAME OVER?",(c-1.3,-.58,3.65),.25,white)

# Render seven separate storyboard keyframes; FFmpeg adds smooth motion between them.
bpy.ops.object.camera_add(location=(0,-12,5.2))
cam=bpy.context.object; cam.data.lens=32; scene.camera=cam
def aim(obj, point):
    obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()

bpy.ops.object.light_add(type="AREA",location=(0,-5,11))
key=bpy.context.object; key.data.energy=1700; key.data.shape="DISK"; key.data.size=9
bpy.ops.object.light_add(type="AREA",location=(45,2,7))
fill=bpy.context.object; fill.data.energy=900; fill.data.color=(.25,.45,1); fill.data.size=8
bpy.ops.object.light_add(type="AREA",location=(18,-5,9))
arcade_fill=bpy.context.object; arcade_fill.data.energy=1300; arcade_fill.data.color=(1,.72,.42); arcade_fill.data.size=9
bpy.ops.object.light_add(type="AREA",location=(72,-5,9))
warning_fill=bpy.context.object; warning_fill.data.energy=1100; warning_fill.data.color=(.35,.55,1); warning_fill.data.size=8
bpy.ops.object.light_add(type="AREA",location=(108,-4,9))
rim=bpy.context.object; rim.data.energy=1300; rim.data.color=(1,.55,.2); rim.data.size=7
scene.view_settings.view_transform="AgX"
prefix=output.rsplit(".",1)[0] + "_"
for i,center in enumerate(centers):
    frame=1+int(i*frames/len(centers))
    scene.frame_set(frame)
    cam.location=(center-0.7,-12,5.2)
    aim(cam,(center,0,2.2))
    scene.camera=cam
    scene.render.filepath=f"{prefix}{i+1:02d}.png"
    print(f"Rendering storyboard frame {i+1}/7",flush=True)
    bpy.ops.render.render(write_still=True)
