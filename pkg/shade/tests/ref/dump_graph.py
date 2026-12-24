# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes a Blender node tree in the text form `shade.Graph.parse` reads. Groups are expanded."""


def number(x):
    return "%.9g" % x


def values(v):
    return " ".join(number(x) for x in (list(v)[:3] if hasattr(v, "__len__") else [float(v)]))


def sample_curves(node, channels):
    """The tables blender/util.h (curvemapping_color_to_array) hands to Cycles."""
    m = node.mapping
    m.update()
    curves = list(m.curves)[: 4 if node.bl_idname == "ShaderNodeRGBCurve" else channels]
    xs = [p.location[0] for c in curves for p in c.points]
    lo, hi = min(xs), max(xs)
    t = [lo + i / 256 * (hi - lo) for i in range(257)]
    if len(curves) == 4:
        t = [m.evaluate(curves[3], x) for x in t]
    return lo, hi, [m.evaluate(curves[c], x) for c in range(channels) for x in t]


def dump(tree, prefix="", out=None, group=None):
    top = out is None
    out = [] if top else out
    links = []

    def name(node):
        return (prefix + node.name).replace("\t", " ")

    for n in tree.nodes:
        if n.bl_idname in ("NodeFrame", "NodeGroupInput", "NodeGroupOutput"):
            continue
        if n.bl_idname == "ShaderNodeGroup":
            for side, sockets in (("in", n.inputs), ("out", n.outputs)):
                for s in sockets:
                    if s.type != "CUSTOM":
                        r = "%s/%s/%s" % (name(n), side, s.identifier)
                        out.append("node\t%s\tNodeReroute" % r)
                        if side == "in" and hasattr(s, "default_value"):
                            out.append("in\t%s\tInput\t%s" % (r, values(s.default_value)))
            dump(n.node_tree, name(n) + "/", out, name(n))
            continue
        out.append("node\t%s\t%s" % (name(n), n.bl_idname))
        for s in n.inputs:
            if s.type == "STRING":
                out.append("option\t%s\t%s\t%s" % (name(n), s.identifier, s.default_value))
            if s.type in {"VALUE", "INT", "BOOLEAN", "RGBA", "VECTOR"} and hasattr(s, "default_value"):
                out.append("in\t%s\t%s\t%s" % (name(n), s.identifier, values(s.default_value)))
        for p in n.bl_rna.properties:
            if p.identifier in {x.identifier for x in type(n).__mro__[-3].bl_rna.properties} or p.type in {"POINTER", "COLLECTION"}:
                continue
            v = getattr(n, p.identifier)
            if p.type == "FLOAT" and p.is_array:
                v = " ".join(number(x) for x in v)
            out.append("option\t%s\t%s\t%s" % (name(n), p.identifier, number(v) if isinstance(v, float) else v))
        if n.bl_idname in ("ShaderNodeRGB", "ShaderNodeValue", "ShaderNodeNormal"):
            out.append("value\t%s\t%s" % (name(n), values(n.outputs[0].default_value)))
        for p in ("vector", "boolean", "integer"):
            if n.bl_idname == "FunctionNodeInput" + {"vector": "Vector", "boolean": "Bool", "integer": "Int"}[p]:
                out.append("value\t%s\t%s" % (name(n), values(getattr(n, p))))
        if n.bl_idname == "ShaderNodeValToRGB":
            r = n.color_ramp
            out.append("option\t%s\tinterpolation\t%s" % (name(n), r.interpolation))
            out.append("table\t%s\t%s" % (name(n), " ".join(number(x) for i in range(257) for x in r.evaluate(i / 256))))
        if n.bl_idname in ("ShaderNodeRGBCurve", "ShaderNodeVectorCurve", "ShaderNodeFloatCurve"):
            lo, hi, t = sample_curves(n, 1 if n.bl_idname == "ShaderNodeFloatCurve" else 3)
            out.append("option\t%s\textend\t%s" % (name(n), n.mapping.extend))
            out.append("option\t%s\tmin_x\t%s" % (name(n), number(lo)))
            out.append("option\t%s\tmax_x\t%s" % (name(n), number(hi)))
            out.append("table\t%s\t%s" % (name(n), " ".join(number(x) for x in t)))
        if n.bl_idname == "ShaderNodeTexCoord" and n.object:
            m = n.object.matrix_world.inverted()
            out.append("table\t%s\t%s" % (name(n), " ".join(number(x) for r in m[:3] for x in r)))

    for l in tree.links:
        a, b = (l.from_node, l.from_socket.identifier), (l.to_node, l.to_socket.identifier)
        f = (name(a[0]), a[1])
        t = (name(b[0]), b[1])
        if a[0].bl_idname == "NodeReroute":
            f = (name(a[0]), "Output")
        if b[0].bl_idname == "NodeReroute":
            t = (name(b[0]), "Input")
        if a[0].bl_idname == "ShaderNodeGroup":
            f = ("%s/out/%s" % f, "Output")
        if b[0].bl_idname == "ShaderNodeGroup":
            t = ("%s/in/%s" % t, "Input")
        if a[0].bl_idname == "NodeGroupInput":
            f = ("%s/in/%s" % (group, a[1]), "Output")
        if b[0].bl_idname == "NodeGroupOutput":
            t = ("%s/out/%s" % (group, b[1]), "Input")
        links.append("link\t%s\t%s\t%s\t%s" % (f + t))
    out.append(links)
    if top:
        # Links last: every node exists by then.
        lines = [x for x in out if isinstance(x, str)]
        return "\n".join(x.rstrip() for x in lines + [y for x in out if isinstance(x, list) for y in x]) + "\n"
