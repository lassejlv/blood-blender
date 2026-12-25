# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_nodetree.cc and rna_node_tree_interface.cc.
"""Node trees: nodes, sockets, links and the interface of a group."""
import json
import os

from _blood import call

from . import schema
from .data import new_block
from .rna import CollectionSource, block_of, class_of, function, getter, make, quoted, setter, sources, step, struct, to_python

NODES = schema._TABLE["nodes"]
#: How the types of sockets are called.
SOCKETS = {"VALUE": "NodeSocketFloat", "INT": "NodeSocketInt", "BOOLEAN": "NodeSocketBool", "VECTOR": "NodeSocketVector", "ROTATION": "NodeSocketRotation",
           "MATRIX": "NodeSocketMatrix", "STRING": "NodeSocketString", "RGBA": "NodeSocketColor", "SHADER": "NodeSocketShader", "OBJECT": "NodeSocketObject",
           "IMAGE": "NodeSocketImage", "GEOMETRY": "NodeSocketGeometry", "COLLECTION": "NodeSocketCollection", "TEXTURE": "NodeSocketTexture",
           "MATERIAL": "NodeSocketMaterial", "MENU": "NodeSocketMenu", "BUNDLE": "NodeSocketBundle", "CLOSURE": "NodeSocketClosure", "CUSTOM": "NodeSocketVirtual",
           "FONT": "NodeSocketFont", "SCENE": "NodeSocketScene", "TEXT": "NodeSocketText", "MASK": "NodeSocketMask", "SOUND": "NodeSocketSound", "INT_VECTOR": "NodeSocketIntVector"}
TYPES = {v: k for k, v in SOCKETS.items()}
SHADER_KINDS = {"MATERIAL": ("ShaderNodeBsdfPrincipled", "Principled BSDF", "BSDF", "ShaderNodeOutputMaterial", "Material Output"),
                "WORLD": ("ShaderNodeBackground", "Background", "Background", "ShaderNodeOutputWorld", "World Output"),
                "LIGHT": ("ShaderNodeEmission", "Emission", "Emission", "ShaderNodeOutputLight", "Light Output")}


def default_tree(kind):
    """The tree that a new material, world or light starts with."""
    tree = new_block("NODE_TREE", "World Nodetree" if kind == "WORLD" else "Shader Nodetree")
    first, name, socket, output, title = SHADER_KINDS[kind]
    a, b = describe(first, name, (-200.0, 100.0)), describe(output, title, (200.0, 100.0))
    call("node.add", tree, a)
    call("node.add", tree, b)
    call("doc.set_raw", tree, "links", [{"from_node": name, "from_socket": socket, "to_node": title, "to_socket": "Surface", "is_muted": False}])
    return tree


GROUPS = ("ShaderNodeGroup", "GeometryNodeGroup", "CompositorNodeGroup", "TextureNodeGroup")


def describe(idname, name, location=(0.0, 0.0)):
    """A new node as plain values."""
    made = call("node.make", idname, name)
    if made is not None:
        made["location"] = list(location)
        if idname in NODES:
            made["width"] = NODES[idname]["w"]
        for k in pointers(idname):
            made[k] = made.get(k) or None
        return made
    info = NODES.get(idname)
    if info is None:
        raise RuntimeError("Error: Node type %s undefined\n" % idname)

    def socket(k):
        return {"name": k[0], "identifier": k[1], "type": k[2], "default_value": k[3], "default_input": "VALUE", "attribute_domain": "POINT", "hide": False, "enabled": bool(k[5])}
    node = {"name": name, "label": "", "bl_idname": idname, "location": list(location), "width": info["w"], "mute": False, "hide": False, "parent": "",
            "inputs": [socket(k) for k in info["i"]], "outputs": [socket(k) for k in info["o"]]}
    node.update(info["p"])
    for k in pointers(idname):
        node.setdefault(k, None)
    return node


def pointers(idname):
    """The settings of a node that name a data-block. They are kept with it, also when they are empty."""
    if not schema.has(idname):
        return []
    return [p.identifier for p in struct(idname).load().values() if p.type == "POINTER" and p.fixed_type.is_id and not p.is_readonly] + ["node_tree"] * (idname in GROUPS)


def tree_nodes(tree):
    return call("doc.get", tree._id, "nodes")


@function("Nodes.new")
def new_node(self, type):
    from .objects import unique_name
    tree = self._obj
    if type not in NODES and not schema.has(type):
        raise RuntimeError("Error: Node type %s undefined\n" % type)
    title = NODES[type]["n"] if type in NODES else struct(type).name
    name = unique_name(title.split(".")[0], self.keys())
    call("node.add", tree, describe(type, name))
    if type in ("NodeGroupInput", "NodeGroupOutput"):
        sync(tree._id)
    for n in self:
        n.select = n.select
    return self[name]


@function("Nodes.remove")
def remove_node(self, node):
    names = self.keys()
    if node is None or node._id != self._obj._id or node.name not in names:
        raise RuntimeError("Error: Unable to locate node '%s' in node tree\n" % getattr(node, "name", ""))
    call("node.remove", self._obj, names.index(node.name))


@function("Nodes.clear")
def clear_nodes(self):
    while len(self):
        call("node.remove", self._obj, len(self) - 1)


_active = {}


@getter("Nodes.active")
def active_node(self):
    return self.get(_active.get(self._obj._id, ""))


setter("Nodes.active")(lambda self, v: _active.__setitem__(self._obj._id, v.name if v else ""))


@getter("Node.type")
def node_type(self):
    info = NODES.get(self.bl_idname)
    return info["t"] if info else "CUSTOM"




@getter("Node.select")
def node_select(self):
    return (self._id, self._path) in _selected


@setter("Node.select")
def set_node_select(self, v):
    (_selected.add if v else _selected.discard)((self._id, self._path))


_selected = set()


@getter("Node.parent")
def node_parent(self):
    name = call("doc.get", self._id, self._path + ".parent")
    return block_of(self._id).nodes.get(name) if name else None


@setter("Node.parent")
def set_node_parent(self, v):
    call("doc.set_raw", self._id, self._path + ".parent", v.name if v else "")


# Sockets

def socket_place(self):
    """The node, `inputs` or `outputs`, and the number."""
    node, _, last = self._path.rpartition(".")
    side, _, i = last.partition("[")
    return node, side, int(i[:-1])


def extends(node, side):
    """Whether the last socket is the empty one that takes any link and makes a socket of the group from it."""
    return (call("doc.get", node._id, node._path + ".bl_idname"), side) in (("NodeGroupInput", "outputs"), ("NodeGroupOutput", "inputs"))


def side_source(side):
    def count(node):
        return call("doc.len", node._id, step(node._path, side))

    def names(node):
        return call("doc.column", node._id, step(node._path, side), "name") + [""] * extends(node, side)

    def item(node, i):
        if i == count(node):
            return make(class_of(struct("NodeSocketVirtual")), node._id, "%s.%s[%d]" % (node._path, side, i), {"name": "", "type": "CUSTOM", "enabled": True})
        type = call("doc.get", node._id, "%s.%s[%d].type" % (node._path, side, i))
        name = subtype(node, side, i) or SOCKETS.get(type, "NodeSocket")
        return make(class_of(struct(name if schema.has(name) else "NodeSocket")), node._id, "%s.%s[%d]" % (node._path, side, i))
    return CollectionSource(lambda node: count(node) + extends(node, side), item, names)


_subtypes = {}


def subtype(node, side, i):
    """The type of a socket that shows its number in a way of its own, such as a factor. `tools/sockets.py` asks Blender for them."""
    if not _subtypes:
        with open(os.path.join(os.path.dirname(__file__), "sockets.json"), encoding="utf-8") as f:
            _subtypes.update(json.load(f))
    known = _subtypes.get(call("doc.get", node._id, node._path + ".bl_idname"))
    if known is None:
        return None
    return known.get("%s.%s" % (side[:-1], call("doc.get", node._id, "%s.%s[%d].identifier" % (node._path, side, i))))


sources["Node.inputs"] = side_source("inputs")
sources["Node.outputs"] = side_source("outputs")


def socket_value(self):
    return call("doc.get", self._id, self._path + ".default_value")


for _s in list(schema._RAW):
    if _s.startswith("NodeSocket") and "default_value" in struct(_s).load():
        from .rna import raw_getters
        _p = struct(_s).find("default_value")
        if getattr(_p, "is_array", False):
            raw_getters[_s + ".default_value"] = lambda self: list(socket_value(self) or [0.0] * 4)
            getter(_s + ".default_value")(lambda self, p=_p: to_python(self, p, list(socket_value(self) or p.start())))
        else:
            getter(_s + ".default_value")(lambda self, p=_p: p.start() if socket_value(self) is None and p.type != "POINTER" else socket_value(self))
        setter(_s + ".default_value")(lambda self, v: call("doc.set_raw", self._id, self._path + ".default_value", v))


getter("NodeSocket.bl_idname")(lambda self: self.bl_rna.identifier)
getter("NodeSocket.is_output")(lambda self: socket_place(self)[1] == "outputs")
getter("NodeSocket.identifier")(lambda self: "__extend__" if self._data is not None else call("doc.get", self._id, self._path + ".identifier"))


@getter("NodeSocket.node")
def socket_node(self):
    from .rna import from_path
    return from_path(self._id, socket_place(self)[0], struct("Node"))


@getter("NodeSocket.is_linked")
def is_linked(self):
    node, side, _ = socket_place(self)
    name, identifier = call("doc.get", self._id, node + ".name"), self.identifier
    end = "from" if side == "outputs" else "to"
    return any(k[end + "_node"] == name and k[end + "_socket"] == identifier for k in call("doc.get", self._id, "links"))


getter("NodeSocket.is_multi_input")(lambda self: self.identifier in ("Geometry", "Strings", "Mesh_2") and self.node.bl_idname in ("GeometryNodeJoinGeometry", "GeometryNodeStringJoin", "GeometryNodeMeshBoolean", "GeometryNodeGeometryToInstance") and not self.is_output)
getter("NodeSocket.link_limit")(lambda self: 4095 if self.is_output or self.is_multi_input else 1)


# Links

def grown(tree, socket, other):
    """The socket that a link makes of the empty one: a new one of the group, like that on the other side."""
    if socket._data is None or other._data is not None:
        return socket
    made = tree.interface.new_socket(other.name, in_out="INPUT" if socket.is_output else "OUTPUT", socket_type=SOCKETS[other.type])
    node, side, _ = socket_place(socket)
    from .rna import from_path
    return next(s for s in getattr(from_path(tree._id, node, struct("Node")), side) if s.identifier == made.identifier)


@function("NodeLinks.new")
def new_link(self, input, output, verify_limits=True, handle_dynamic_sockets=False):
    a, b = input, output
    if not a.is_output:
        a, b = b, a
    if a.is_output == b.is_output:
        raise RuntimeError("Error: Same input/output direction of sockets\n")
    tree = self._obj._id
    if handle_dynamic_sockets:
        a, b = grown(self._obj, a, b), grown(self._obj, b, a)
    links = call("doc.get", tree, "links")
    new = {"from_node": a.node.name, "from_socket": a.identifier, "to_node": b.node.name, "to_socket": b.identifier, "is_muted": False}
    if verify_limits and not b.is_multi_input:
        links = [k for k in links if (k["to_node"], k["to_socket"]) != (new["to_node"], new["to_socket"])]
    if new in links:
        links.remove(new)
    call("doc.set_raw", tree, "links", links + [new])
    return self[len(links)]


@function("NodeLinks.remove")
def remove_link(self, link):
    links = call("doc.get", self._obj._id, "links")
    i = int(link._path.rpartition("[")[2][:-1])
    if link._id != self._obj._id or i >= len(links):
        raise RuntimeError("Error: Unable to locate link in node tree\n")
    del links[i]
    call("doc.set_raw", self._obj._id, "links", links)


@function("NodeLinks.clear")
def clear_links(self):
    call("doc.set_raw", self._obj._id, "links", [])


def link_end(self, end):
    name = call("doc.get", self._id, "%s.%s_node" % (self._path, end))
    return block_of(self._id).nodes.get(name)


def link_socket(self, end, side):
    node, identifier = link_end(self, end), call("doc.get", self._id, "%s.%s_socket" % (self._path, end))
    for s in getattr(node, side):
        if s.identifier == identifier:
            return s
    return None


getter("NodeLink.from_node")(lambda self: link_end(self, "from"))
getter("NodeLink.to_node")(lambda self: link_end(self, "to"))
getter("NodeLink.from_socket")(lambda self: link_socket(self, "from", "outputs"))
getter("NodeLink.to_socket")(lambda self: link_socket(self, "to", "inputs"))
getter("NodeLink.is_valid")(lambda self: "__extend__" not in (call("doc.get", self._id, self._path + ".from_socket"), call("doc.get", self._id, self._path + ".to_socket")))


# Trees

getter("NodeTree.type")(lambda self: call("doc.get", self._id, "kind"))
getter("NodeTree.bl_idname")(lambda self: schema.REFINE["NodeTree"][call("doc.get", self._id, "kind")])
for _n in ("Material.use_nodes", "World.use_nodes"):
    getter(_n)(lambda self: True)
    setter(_n)(lambda self, v: None)


@getter("Light.use_nodes")
def light_use_nodes(self):
    return True


@setter("Light.use_nodes")
def set_light_use_nodes(self, v):
    pass


@getter("Material.node_tree", "World.node_tree", "Light.node_tree")
def owned_tree(self):
    """Each of these has a tree in Blender. Here one without a tree looks like the tree it would start with, so it
    gets that one when a script looks at it."""
    tree = call("doc.get", self._id, "node_tree")
    if tree is None:
        kind = "MATERIAL" if self.bl_rna.identifier == "Material" else "WORLD" if self.bl_rna.identifier == "World" else "LIGHT"
        tree = default_tree(kind)
        call("doc.set_raw", self._id, "node_tree", tree)
        if kind == "WORLD":
            tree.nodes["Background"].inputs[0].default_value = tuple(self.color) + (1.0,)
    return tree


# The interface of a group: here it is only sockets, inputs and outputs apart.

@getter("NodeTree.interface")
def interface(self):
    return make(class_of(struct("NodeTreeInterface")), self._id, "interface")


def interface_items(self):
    n = self._id
    out = [("outputs", i) for i in range(call("doc.len", n, "outputs"))] + [("inputs", i) for i in range(call("doc.len", n, "inputs"))]
    return out


def interface_item(self, k):
    side, i = interface_items(self)[k]
    type = SOCKETS.get(call("doc.get", self._id, "%s[%d].type" % (side, i)), "NodeSocketFloat")
    name = type.replace("NodeSocket", "NodeTreeInterfaceSocket")
    return make(class_of(struct(name if schema.has(name) else "NodeTreeInterfaceSocket")), self._id, "%s[%d]" % (side, i))


sources["NodeTreeInterface.items_tree"] = CollectionSource(
    lambda s: len(interface_items(s)), interface_item, lambda s: [call("doc.get", s._id, "%s[%d].name" % x) for x in interface_items(s)])


def on_node(socket, had):
    """A socket of a node that stands for one of a group. What it was set to stays when its type does."""
    old = had.get(socket["identifier"])
    if old and old["type"] == socket["type"]:
        return {**old, "name": socket["name"]}
    return {"name": socket["name"], "identifier": socket["identifier"], "type": socket["type"], "default_value": socket["default_value"], "default_input": "VALUE", "attribute_domain": "POINT",
            "hide": False, "enabled": True}


def sync(tree):
    """Brings the sockets of nodes in line with the interface of the group: in it, and wherever it is used."""
    own = {side: call("doc.get", tree, side) for side in ("inputs", "outputs")}

    def put(n, node, side, wanted):
        had = {s["identifier"]: s for s in node[side]}
        new = [on_node(s, had) for s in wanted]
        if new != node[side]:
            call("node.sockets", n, node["name"], side == "outputs", new)
            here, there = ("to_node", "to_socket") if side == "inputs" else ("from_node", "from_socket")
            links = call("doc.get", n, "links")
            kept = [k for k in links if k[here] != node["name"] or k[there] in [s["identifier"] for s in new] + ["__extend__"]]
            if len(kept) < len(links):
                call("doc.set_raw", n, "links", kept)
    for node in call("doc.get", tree, "nodes"):
        if node["bl_idname"] == "NodeGroupInput":
            put(tree, node, "outputs", own["inputs"])
        elif node["bl_idname"] == "NodeGroupOutput":
            put(tree, node, "inputs", own["outputs"])
    import bpy
    from .data import embedded
    for n in [t._id for t in bpy.data.node_groups] + list(embedded()):
        for node in call("doc.get", n, "nodes"):
            used = node.get("node_tree")
            if used is not None and used._id == tree:
                put(n, node, "inputs", own["inputs"])
                put(n, node, "outputs", own["outputs"])


def set_group(self, v):
    call("doc.set_raw", self._id, self._path + ".node_tree", v)
    name = self.name
    if v is None:
        call("node.sockets", self._id, name, False, [])
        call("node.sockets", self._id, name, True, [])
    else:
        sync(v._id)


for _n in GROUPS:
    setter(_n + ".node_tree")(set_group)


#: The number of the next socket of a group, by tree.
NEXT = {}


@function("NodeTreeInterface.new_socket")
def new_interface_socket(self, name, description="", in_out="INPUT", socket_type="NodeSocketFloat", parent=None):
    if socket_type == "DEFAULT":
        socket_type = "NodeSocketFloat"
    if socket_type not in TYPES:
        raise RuntimeError("Error: Type '%s' is not supported\n" % socket_type)
    side = "inputs" if in_out == "INPUT" else "outputs"
    have = call("doc.get", self._id, side)
    used = {s["identifier"] for w in ("inputs", "outputs") for s in call("doc.get", self._id, w)}
    # Numbers are never used twice, also when their socket is gone.
    k = max([NEXT.get(self._id, 0)] + [int(u[7:]) + 1 for u in used if u.startswith("Socket_") and u[7:].isdigit()])
    NEXT[self._id] = k + 1
    value = {"VALUE": 0.0, "INT": 0, "BOOLEAN": False, "VECTOR": [0.0] * 3, "ROTATION": [0.0] * 3, "RGBA": [0.0, 0.0, 0.0, 1.0], "STRING": ""}.get(TYPES[socket_type])
    new = {"name": name, "identifier": "Socket_%d" % k, "type": TYPES[socket_type], "default_value": value}
    call("node.sockets", self._id, "", side == "outputs", have + [new])
    sync(self._id)
    i = interface_items(self).index((side, len(have)))
    return interface_item(self, i)


@function("NodeTreeInterface.clear")
def clear_interface(self):
    for side in ("inputs", "outputs"):
        call("node.sockets", self._id, "", side == "outputs", [])
    sync(self._id)


@function("NodeTreeInterface.remove")
def remove_interface(self, item, move_content_to_parent=True):
    side, _, i = item._path.partition("[")
    have = call("doc.get", self._id, side)
    del have[int(i[:-1])]
    call("node.sockets", self._id, "", side == "outputs", have)
    sync(self._id)


getter("NodeTreeInterfaceItem.item_type")(lambda self: "SOCKET")
getter("NodeTreeInterfaceItem.index")(lambda self: interface_items(block_of(self._id).interface).index((self._path.partition("[")[0], int(self._path.partition("[")[2][:-1]))))
getter("NodeTreeInterfaceSocket.in_out")(lambda self: "INPUT" if self._path.startswith("inputs") else "OUTPUT")
getter("NodeTreeInterfaceSocket.name")(lambda self: call("doc.get", self._id, self._path + ".name"))


@setter("NodeTreeInterfaceSocket.name")
def set_interface_name(self, v):
    call("doc.set_raw", self._id, self._path + ".name", v)
    sync(self._id)



getter("NodeTreeInterfaceSocket.identifier")(lambda self: call("doc.get", self._id, self._path + ".identifier"))
getter("NodeTreeInterfaceSocket.socket_type", "NodeTreeInterfaceSocket.bl_socket_idname")(lambda self: SOCKETS[call("doc.get", self._id, self._path + ".type")])
