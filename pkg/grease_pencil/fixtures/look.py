# SPDX-License-Identifier: GPL-3.0-or-later
"""Draws two sheets of strokes and has the real Blender render them: strokes.blend and layers.blend, each with a PNG.
The first has thickness, caps, corners, softness, opacity, colours, fills, dots and squares. The second has blend modes, masks,
holdout, strokes over themselves, a moved and tinted layer, and an object whose strokes hide each other by depth.

    cd pkg/grease_pencil/fixtures && xvfb-run -a ~/blender/blender -b --factory-startup -P look.py
"""
import math
import os

import bpy

def mat(n,c,f=None,**k):
    m=D.materials.new(n); D.materials.create_gpencil_data(m); g=m.grease_pencil
    g.color=c
    if f: g.fill_color=f
    for a,b in k.items(): setattr(g,a,b)
    return m
circ=lambda cx,cz,r,n,y=0:[(cx+r*math.cos(2*math.pi*i/n),y,cz+r*math.sin(2*math.pi*i/n)) for i in range(n)]
def stroke(l,pts,mi=0,r=0.05,op=None,cyclic=False,fill=0,hide=False,**cu):
    d=l.frames[0].drawing if len(l.frames) else l.frames.new(1).drawing
    n0=len(d.strokes); d.add_strokes([len(pts)])
    st=d.strokes[n0]
    for i,p in enumerate(st.points):
        p.position=pts[i]; p.radius=r(i/(len(pts)-1)) if callable(r) else r; p.opacity=op(i/(len(pts)-1)) if op else 1
        if "col" in cu: p.vertex_color=cu["col"](i/(len(pts)-1))
    a=d.attributes
    def seta(n,t,v,dom="CURVE"):
        x=a.get(n) or a.new(n,t,dom); x.data[n0].value=v
    seta("material_index","INT",mi); seta("cyclic","BOOLEAN",cyclic); seta("fill_id","INT",fill); seta("hide_stroke","BOOLEAN",hide)
    seta("softness","FLOAT",cu.get("soft",0)); seta("start_cap","INT8",cu.get("cap",0)); seta("end_cap","INT8",cu.get("cap",0))
    if "miter" in cu:
        x=a.get("miter_angle") or a.new("miter_angle","FLOAT","POINT"); o=d.curve_offsets[n0].value
        for i in range(len(pts)): x.data[o+i].value=cu["miter"]
    return st


def start():
    global C, D, s, cam, gp, ob
    bpy.ops.wm.read_factory_settings(use_empty=True)
    C,D=bpy.context,bpy.data
    s=C.scene
    cam=D.objects.new("Cam",D.cameras.new("Cam")); s.collection.objects.link(cam); s.camera=cam
    cam.location=(0,-6,0); cam.rotation_euler=(math.pi/2,0,0)
    s.render.resolution_x,s.render.resolution_y=480,360
    gp=D.grease_pencils.new("G"); ob=D.objects.new("G",gp); s.collection.objects.link(ob)
    for m in (mat("ink",(0.02,0.03,0.1,1)), mat("sun",(0.8,0.2,0.02,1),(1,0.6,0.05,1)), mat("wash",(0.1,0.4,0.5,0.5),(0.1,0.5,0.7,0.5)), mat("dots",(0.6,0.02,0.2,1),mode="DOTS",placement_radius_spacing=120), mat("box",(0.1,0.5,0.1,1),mode="BOX",placement_radius_spacing=150)): gp.materials.append(m)


def finish(name):
    s.world = D.worlds.new("W")
    s.world.color = (1, 1, 1)
    s.view_settings.view_transform = "Standard"
    s.render.engine = "BLENDER_WORKBENCH"
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y = 240, 180
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_depth = "16"  # what pkg/pixels reads
    s.render.filepath = os.path.join(os.getcwd(), name + ".png")
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.getcwd(), name + ".blend"), compress=True)
    bpy.ops.render.render(write_still=True)
    print("DONE", name)


start()
l=gp.layers.new("Back")
stroke(l,circ(-1.2,0.8,0.7,40),1,0.04,cyclic=True,fill=1)
stroke(l,circ(-1.2,0.8,0.3,30),1,0.02,cyclic=True,fill=1)
stroke(l,circ(0.9,-0.6,0.8,40),2,0.05,cyclic=True,fill=2)
l2=gp.layers.new("Front")
stroke(l2,[(-2+4*i/40,0,-1+0.3*math.sin(i/3)) for i in range(41)],0,lambda t:0.01+0.08*math.sin(math.pi*t))
stroke(l2,[(-2,0,-0.3),(-1.4,0,0.1),(-0.9,0,-0.4),(-0.3,0,0.2)],0,0.08,cap=1)
stroke(l2,[(0.1,0,1.4),(0.5,0,0.7),(0.9,0,1.4),(1.3,0,0.7)],0,0.07,miter=0.35)
stroke(l2,[(1.5,0,1.4),(1.8,0,0.5),(2.1,0,1.4)],0,0.09,miter=math.pi)
stroke(l2,[(-2,0,-1.5),(-0.5,0,-1.5)],0,0.12,soft=0.6)
stroke(l2,[(0,0,-1.5),(1.8,0,-1.4)],0,0.06,op=lambda t:1-t,col=lambda t:(1,0,0,t))
stroke(l2,[(0,0,0),(0.4,0,0.35),(1.2,0,0.4),(2,0,0.1)],3,lambda t:0.03+0.06*t)
stroke(l2,[(-0.6,0,1.6),(-0.4,0,1.0),(-0.3,0,0.4)],4,0.05)
stroke(l2,[(2.1,0,-0.9)],0,0.08)
l2.opacity=0.9
finish("strokes")
start()
base=gp.layers.new("Base")
stroke(base,[(-2.2,0,-1.6),(2.2,0,-1.6),(2.2,0,1.6),(-2.2,0,1.6)],1,0.03,cyclic=True,fill=1)
for i,m in enumerate(("REGULAR","HARDLIGHT","ADD","SUBTRACT","MULTIPLY","DIVIDE")):
    l=gp.layers.new(m); l.blend_mode=m; l.opacity=0.8
    stroke(l,circ(-1.8+0.72*i,1.1,0.33,24),2 if i%2 else 0,0.03,cyclic=True,fill=1)
shape=gp.layers.new("Shape")
stroke(shape,circ(-1.4,0,0.45,30),0,0.02,cyclic=True,fill=1)
hole=gp.layers.new("Hole")
stroke(hole,circ(0.2,0,0.3,30),0,0.02,cyclic=True,fill=1)
for name,mask,inv,cx in (("In","Shape",False,-1.2),("Out","Hole",True,0.2)):
    l=gp.layers.new(name)
    stroke(l,[(cx-0.7+1.4*i/20,0,0.35*math.sin(i*1.1)) for i in range(21)],3,0.06)
    stroke(l,[(cx-0.7,0,0.1),(cx+0.7,0,-0.1)],4,0.1)
    C.view_layer.objects.active=ob; gp.layers.active=l
    bpy.ops.grease_pencil.layer_mask_add(name=mask)
    l.use_masks=True
    if inv: l.mask_layers[0].invert=True
gp.layers["Hole"].opacity=0.3
h=gp.layers.new("Holdout"); gp.materials.append(mat("cut",(0,0,0,1),use_stroke_holdout=True,)); gp.materials.append(mat("self",(0.1,0.1,0.8,0.5),use_overlap_strokes=True))
stroke(h,[(1.1,0,-0.5),(1.4,0,0.5)],5,0.08)
stroke(h,[(1.5,0,-0.4),(2.0,0,0.4),(2.1,0,-0.4),(1.6,0,0.4)],6,0.1)
t=gp.layers.new("Moved"); stroke(t,[(0,0,0),(1,0,0),(1,0,0.4),(0,0,0.4)],0,0.04,cyclic=True); t.translation=(-1.5,0,-1); t.rotation=(0,0.3,0); t.scale=(1.2,1,0.5); t.radius_offset=0.01; t.tint_color=(1,0,1); t.tint_factor=0.6
o2=D.objects.new("H",D.grease_pencils.new("H")); s.collection.objects.link(o2)
g1,ob1=gp,ob; gp,ob=o2.data,o2
gp.stroke_depth_order="3D"
for m in g1.materials: gp.materials.append(m)
l=gp.layers.new("Deep")
stroke(l,[(0,-0.5,-1.4),(1.8,0.5,-0.8)],0,0.08)
stroke(l,[(0,0.5,-0.8),(1.8,-0.5,-1.4)],3,0.08)
stroke(l,[(0.2,0,-1.45),(1.6,0,-0.75)],4,0.05)
o2.scale=(1,1,1.1); o2.location=(0,-0.6,0)
l2=l
finish("layers")
