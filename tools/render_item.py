"""Render one model in several textures, front and back.  blender -b -P render_item.py -- <obj> <normal png> <out png> <front angle> <texture png> ..."""
import bpy,sys,math
from mathutils import Vector
def gpu(S):
    """graphics card when there is one"""
    try:
        q=bpy.context.preferences.addons["cycles"].preferences
        for k in("OPTIX","CUDA"):
            try: q.compute_device_type=k
            except TypeError: continue
            q.get_devices(); on=[setattr(d,"use",d.type==k) or d.type==k for d in q.devices]
            if any(on): S.cycles.device="GPU"; S.cycles.denoiser="OPTIX" if k=="OPTIX" else S.cycles.denoiser; print("graphics card:",k); return
    except Exception as e: print("no graphics card:",e)
obj,nrm,out,ang=sys.argv[sys.argv.index("--")+1:][:4]; tex=sys.argv[sys.argv.index("--")+5:]
bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene
bpy.ops.wm.obj_import(filepath=obj,forward_axis='Y',up_axis='Z'); base=[o for o in S.objects if o.type=="MESH"][0]
bpy.context.view_layer.objects.active=base; base.select_set(True)
c=[base.matrix_world@Vector(b) for b in base.bound_box]; lo=Vector(min(v[i] for v in c) for i in range(3)); hi=Vector(max(v[i] for v in c) for i in range(3)); mid=(lo+hi)/2
base.data.transform(base.matrix_world); base.matrix_world.identity(); 
from mathutils import Matrix
base.data.transform(Matrix.Translation(-mid)); H=hi.z-lo.z; W=.46
def mat(t):
    m=bpy.data.materials.new(t); m.use_nodes=True; n=m.node_tree; b=next(x for x in n.nodes if x.type=="BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value=.82
    i=n.nodes.new("ShaderNodeTexImage"); i.image=bpy.data.images.load(t); i.image.alpha_mode="CHANNEL_PACKED"; n.links.new(i.outputs["Color"],b.inputs["Base Color"])
    k=n.nodes.new("ShaderNodeTexImage"); k.image=bpy.data.images.load(nrm); k.image.colorspace_settings.name="Non-Color"; u=n.nodes.new("ShaderNodeNormalMap"); n.links.new(k.outputs["Color"],u.inputs["Color"]); n.links.new(u.outputs["Normal"],b.inputs["Normal"]); m.use_backface_culling=False
    return m
for j,t in enumerate(tex):
    m=mat(t)
    for r in(0,1):
        o=base.copy(); o.data=base.data.copy(); o.data.materials.clear(); o.data.materials.append(m); S.collection.objects.link(o)
        o.location=((j-(len(tex)-1)/2)*W,0,(r-.5)*(H+.09)); o.rotation_euler=(0,0,math.radians(float(ang)+(0 if r==0 else 180)))
bpy.data.objects.remove(base)
w=bpy.data.worlds.new("w"); S.world=w; w.use_nodes=True; bg=next(x for x in w.node_tree.nodes if x.type=="BACKGROUND"); bg.inputs[0].default_value=(.62,.65,.7,1); bg.inputs[1].default_value=.75
for e,a,z in((3.2,.25,(55,0,-35)),(1.2,.5,(65,0,50))):
    l=bpy.data.lights.new("s","SUN"); l.energy=e; l.angle=a; q=bpy.data.objects.new("s",l); q.rotation_euler=[math.radians(x) for x in z]; S.collection.objects.link(q)
cam=bpy.data.cameras.new("c"); cam.type="ORTHO"; q=bpy.data.objects.new("c",cam); q.location=(0,-5,.35); q.rotation_euler=(math.radians(86),0,0); S.collection.objects.link(q); S.camera=q
wd,ht=len(tex)*W+.05,2*(H+.09)+.08; S.render.resolution_x=1920; S.render.resolution_y=int(1920*ht/wd); cam.ortho_scale=max(wd,ht)
S.render.engine="CYCLES"; S.cycles.samples=64; S.cycles.use_denoising=True; gpu(S); S.view_settings.view_transform="Standard"; S.render.filepath=out; bpy.ops.render.render(write_still=True)
