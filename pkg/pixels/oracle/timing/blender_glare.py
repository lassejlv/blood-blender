# SPDX-License-Identifier: GPL-3.0-or-later
import bpy,time,numpy as np
s=bpy.context.scene; s.render.compositor_device="CPU"; s.render.compositor_precision="FULL"
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=1920,1080,100
s.render.threads_mode='FIXED'; s.render.threads=4
def img(w,h):
    a=((np.arange(w*h*4,dtype=np.int64)*7919%1009)/500).astype(np.float32)
    i=bpy.data.images.new("i",w,h,float_buffer=True,alpha=True); i.pixels.foreach_set(a); i.update(); return i
A,K=img(1920,1080),img(256,256)
def run(kind,q):
    t=bpy.data.node_groups.new("t","CompositorNodeTree"); s.compositing_node_group=t
    t.interface.new_socket("Image",in_out="OUTPUT",socket_type="NodeSocketColor")
    n=t.nodes.new("CompositorNodeImage"); n.image=A; o=n.outputs[0]
    k=t.nodes.new("CompositorNodeImage"); k.image=K
    if kind=="CONVOLVE":
        g=t.nodes.new("CompositorNodeConvolve"); t.links.new(o,g.inputs[0]); t.links.new(k.outputs[0],g.inputs[2]); o=g.outputs[0]
    elif kind:
        g=t.nodes.new("CompositorNodeGlare"); g.inputs["Type"].default_value=kind; g.inputs["Quality"].default_value=q; t.links.new(o,g.inputs[0])
        if kind=="Kernel": t.links.new(k.outputs[0],next(x for x in g.inputs if x.identifier=="Float Kernel"))
        o=g.outputs[0]
    e=t.nodes.new("NodeGroupOutput"); t.links.new(o,e.inputs[0])
    b=9e9
    for _ in range(3):
        t0=time.perf_counter(); bpy.ops.render.render(); b=min(b,time.perf_counter()-t0)
    return b*1000
base=run(None,None); print("T base %.0f ms"%base)
for k in("Bloom","Ghosts","Streaks","Fog Glow","Simple Star","Sun Beams","Kernel"):
    print("T %s high %.0f ms, medium %.0f ms"%(k,run(k,"High")-base,run(k,"Medium")-base),flush=True)
print("T CONVOLVE %.0f ms"%(run("CONVOLVE",None)-base))
