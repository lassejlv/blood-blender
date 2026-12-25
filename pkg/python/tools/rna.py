# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes lib/_bpy/rna.json.xz: what every type of bpy is called, is based on, and has. The values
come from the document of the port; this says how Blender names and types them.

    ~/blender/blender -b --factory-startup --python pkg/python/tools/rna.py
"""
import lzma
import os

import bpy, json, sys
def val(v):
    try:
        if isinstance(v,(bool,int,str)) or v is None: return v
        if isinstance(v,float): return v if v==v and abs(v)!=float('inf') else repr(v)
        if isinstance(v,(set,frozenset)): return sorted(v)
        return [val(x) for x in v]
    except Exception as e: return None
def prop(p):
    d={'id':p.identifier,'t':p.type,'n':p.name,'d':p.description}
    if p.subtype!='NONE': d['st']=p.subtype
    if p.unit!='NONE': d['u']=p.unit
    if p.is_readonly: d['ro']=1
    if p.type in('POINTER','COLLECTION'):
        d['f']=p.fixed_type.identifier
        if p.srna: d['s']=p.srna.identifier
    else:
        if getattr(p,'array_length',0): d['a']=p.array_length; dims=[x for x in p.array_dimensions if x]; d['ad']=dims if len(dims)>1 else None
        try: d['v']=val(p.default_array) if getattr(p,'is_array',False) else val(p.default)
        except Exception: pass
    if p.type in('INT','FLOAT'): d['l']=[p.hard_min,p.hard_max,p.soft_min,p.soft_max,p.step]+([p.precision] if p.type=='FLOAT' else [])
    if p.type=='STRING' and p.length_max: d['m']=p.length_max
    if p.type=='ENUM':
        d['e']=[[i.identifier,i.name,i.description,i.icon,i.value] for i in p.enum_items]
        if p.is_enum_flag: d['fl']=1; d['v']=sorted(p.default_flag)
    for k,a in (('h','is_hidden'),('r','is_required'),('o','is_output'),('an','is_animatable'),('nn','is_never_none')):
        if getattr(p,a,False): d[k]=1
    return {k:v for k,v in d.items() if v is not None and v!=''}
out={}
for n in dir(bpy.types):
    t=getattr(bpy.types,n,None); 
    b=getattr(t,'bl_rna',None)
    if b is None: continue
    if '_OT_' in n or '_MT_' in n or '_PT_' in n or '_UL_' in n or '_HT_' in n: continue
    base=b.base
    own=[p for p in b.properties if not base or p.identifier not in base.properties]
    fb=set(f.identifier for f in base.functions) if base else set()
    d={'n':b.name,'d':b.description}
    if base: d['b']=base.identifier
    if b.nested: d['ne']=b.nested.identifier
    np=b.name_property
    if np: d['np']=np.identifier
    d['p']=[prop(p) for p in own if p.identifier!='rna_type']
    fs=[]
    for f in b.functions:
        if f.identifier in fb: continue
        g={'id':f.identifier,'d':f.description,'p':[prop(q) for q in f.parameters]}
        if f.use_self is False: g['c']=1
        if f.is_registered: g['reg']=1
        if f.is_registered_optional: g['ro']=1
        fs.append(g)
    if fs: d['f']=fs
    out[b.identifier]=d


def kinds(collection, prop, owner):
    """The class of each kind of item, by making one of each."""
    found = {}
    for item in owner.bl_rna.functions["new"].parameters[prop].enum_items:
        try:
            made = collection.new(**({"name": "x"} if "name" in owner.bl_rna.functions["new"].parameters else {}), type=item.identifier)
        except Exception:
            continue
        if made:
            found[item.identifier] = type(made).__name__
            collection.remove(made)
    return found


ob = bpy.data.objects["Cube"]
refine = {}
for name in ("Cube",):
    refine["Modifier"] = kinds(ob.modifiers, "type", bpy.types.ObjectModifiers)
    refine["Constraint"] = kinds(ob.constraints, "type", bpy.types.ObjectConstraints)
for data in (bpy.data.hair_curves.new("c") if hasattr(bpy.data, "hair_curves") else None, bpy.data.grease_pencils.new("g")):
    if data:
        other = bpy.data.objects.new("o", data)
        refine["Modifier"].update(kinds(other.modifiers, "type", bpy.types.ObjectModifiers))
curve = None
refine["Light"] = {t: type(bpy.data.lights.new("l", t)).__name__ for t in ("POINT", "SUN", "SPOT", "AREA")}
refine["Curve"] = {t: type(bpy.data.curves.new("l", t)).__name__ for t in ("CURVE", "SURFACE", "FONT")}
refine["LightProbe"] = {t: type(bpy.data.lightprobes.new("l", t)).__name__ for t in ("SPHERE", "PLANE", "VOLUME")}
refine["Texture"] = {i.identifier: type(bpy.data.textures.new("l", i.identifier)).__name__ for i in bpy.types.Texture.bl_rna.properties["type"].enum_items}
refine["NodeTree"] = {"SHADER": "ShaderNodeTree", "GEOMETRY": "GeometryNodeTree", "COMPOSITING": "CompositorNodeTree", "TEXTURE": "TextureNodeTree"}


def socket(k):
    v = getattr(k, "default_value", None)
    return [k.name, k.identifier, k.type, val(v) if not isinstance(v, bpy.types.bpy_struct) else None, k.bl_idname, int(k.enabled), int(k.hide_value)]


nodes = {}
trees = [bpy.data.node_groups.new("t", t) for t in ("ShaderNodeTree", "GeometryNodeTree", "CompositorNodeTree", "TextureNodeTree")]
for name in dir(bpy.types):
    cls = getattr(bpy.types, name)
    if not isinstance(cls, type) or not issubclass(cls, bpy.types.Node):
        continue
    for tree in trees:
        try:
            n = tree.nodes.new(name)
        except RuntimeError:
            continue
        own = {}
        for p in n.bl_rna.properties:
            if p.identifier in bpy.types.Node.bl_rna.properties or p.type in ("POINTER", "COLLECTION") or p.is_readonly:
                continue
            own[p.identifier] = val(getattr(n, p.identifier))
        nodes[name] = {"n": n.name, "t": n.type, "w": n.width, "i": [socket(k) for k in n.inputs], "o": [socket(k) for k in n.outputs], "p": own}
        break
text = bpy.app.translations
contexts = {k: [getattr(text.contexts, k), c] for c, k in text.contexts_C_to_py.items()}
result = {"contexts": contexts, "nodes": nodes, "structs": out, "refine": refine, "version": bpy.app.version_string,
          "properties": sorted(set(p.identifier for p in bpy.types.Property.bl_rna.properties))}
at = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "_bpy", "rna.json.xz")
with lzma.open(at, "wt", encoding="utf-8", preset=9) as f:
    json.dump(result, f, separators=(",", ":"), ensure_ascii=False)
print(len(out), "types,", len(nodes), "nodes,", {k: len(v) for k, v in refine.items()})
