# SPDX-License-Identifier: GPL-3.0-or-later
# Ports source/blender/makesrna/intern/rna_armature.cc and rna_armature_api.cc.
"""Armatures: bones, bones in edit mode, and bone collections.

The document has one list of bones, which edit mode changes. A bone in edit mode is known here by its name, and those
who hold it hear of a new one: the name is kept in a list that they share."""
from _blood import call
from mathutils._base import single

from .data import EVALUATED
from .rna import PUBLIC, CollectionSource, block_of, bpy_struct, class_of, function, getter, make, quoted, raw_getter, setter, sources, step, struct

SHARED = {}
_path = bpy_struct.__dict__["_path"]


def _get_path(self):
    return "bones" + quoted(_path.__get__(self)[0])


def _set_path(self, path):
    name = path[len('bones["'):-2].replace('\\"', '"').replace("\\\\", "\\")
    _path.__set__(self, SHARED.setdefault(self._id, {}).setdefault(name, [name, None]))


def finish():
    """Once the classes have their methods from Blender's Python files."""
    type.__setattr__(class_of(struct("EditBone")), "_path", property(_get_path, _set_path))


PUBLIC["EditBone"] = lambda self: "edit_bones" + quoted(self.name)
PUBLIC["Bone"] = lambda self: "bones" + quoted(self.name)


def edit_bone(arm, name):
    return make(class_of(struct("EditBone")), arm, "bones" + quoted(name))


def names(arm):
    return call("doc.column", arm, "bones", "name")


def in_edit_mode(arm):
    import bpy
    return any(o.mode == "EDIT" and o.data is not None and o.data._id == arm for o in bpy.data.objects if o.type == "ARMATURE")


getter("Armature.is_editmode")(lambda self: in_edit_mode(self._id))
sources["Armature.edit_bones"] = CollectionSource(
    lambda a: len(names(a._id)) if in_edit_mode(a._id) else 0, lambda a, i: edit_bone(a._id, names(a._id)[i]), lambda a: names(a._id) if in_edit_mode(a._id) else [])


def entry(self):
    return _path.__get__(self)


def shape(self):
    head, tail, roll = call("bone.shape", self._id, entry(self)[0])
    kept = entry(self)[1]
    # The document keeps a matrix. It gives the roll back with less precision, and none for a bone without length.
    if kept is not None and (head == tail or abs(kept - roll) < 1e-5):
        roll = kept
    return head, tail, roll


def set_shape(self, head, tail, roll):
    entry(self)[1] = roll
    call("bone.set_shape", self._id, entry(self)[0], list(head), list(tail), roll)


def follow(self):
    """`rna_Armature_editbone_transform_update`: what is connected stays so."""
    head, tail, _ = shape(self)
    up = self.parent
    if up is not None and self.use_connect:
        h, _, r = shape(up)
        set_shape(up, h, head, r)
        up.tail_radius = self.head_radius
    for b in connected(self):
        _, t, r = shape(b)
        set_shape(b, tail, t, r)
        b.head_radius = self.tail_radius


def connected(self):
    name = entry(self)[0]
    parents = call("doc.column", self._id, "bones", "parent")
    return [b for b in (edit_bone(self._id, n) for n, p in zip(names(self._id), parents) if p == name) if b.use_connect]


raw_getter("EditBone.head")(lambda self: shape(self)[0])
raw_getter("EditBone.tail")(lambda self: shape(self)[1])
getter("EditBone.roll")(lambda self: shape(self)[2])


@setter("EditBone.head")
def set_head(self, v):
    _, tail, roll = shape(self)
    set_shape(self, v, tail, roll)
    follow(self)


@setter("EditBone.tail")
def set_tail(self, v):
    head, _, roll = shape(self)
    set_shape(self, head, v, roll)
    follow(self)


@setter("EditBone.roll")
def set_roll(self, v):
    head, tail, _ = shape(self)
    set_shape(self, head, tail, v)
    follow(self)


@getter("EditBone.length")
def length(self):
    return single([(self.tail - self.head).length])[0]


@setter("EditBone.length")
def set_length(self, v):
    from mathutils import Vector
    head, along, roll = self.head, self.tail - self.head, self.roll
    if not along.length:
        along = Vector((0.0, 0.0, 1.0))
    set_shape(self, head, head + along.normalized() * v, roll)
    follow(self)


@raw_getter("EditBone.matrix")
def matrix(self):
    head, tail, roll = shape(self)
    m = call("bone.matrix_of", [b - a for a, b in zip(head, tail)], roll)
    return [m[0], m[3], m[6], head[0], m[1], m[4], m[7], head[1], m[2], m[5], m[8], head[2], 0.0, 0.0, 0.0, 1.0]


@setter("EditBone.matrix")
def set_matrix(self, v):
    from mathutils import Matrix, Vector
    m = v if isinstance(v, Matrix) else Matrix([v[i:i + 4] for i in range(0, 16, 4)])
    head, n = m.to_translation(), self.length
    turn = m.to_3x3().normalized()
    axis = Vector(turn.col[1])
    roll = call("bone.roll_of", *(list(turn.col[i]) for i in range(3)), list(axis))
    set_shape(self, head, head + axis * n, roll)
    follow(self)


@getter("EditBone.name")
def edit_name(self):
    return entry(self)[0]


def rename(self, value):
    from .objects import unique_name
    old = self.name
    if value == old:
        return
    new = unique_name(value or "Bone", [n for n in names(self._id) if n != old])
    call("bone.rename", self._id, old, new)
    known = SHARED.get(self._id, {})
    if old in known:
        known[new] = known.pop(old)
        known[new][0] = new
    if self.bl_rna.identifier == "Bone" and '["' in self._path:
        self._path = "bones" + quoted(new)


setter("EditBone.name", "Bone.name")(rename)


@getter("EditBone.parent")
def edit_parent(self):
    up = call("doc.get", self._id, self._path + ".parent")
    return edit_bone(self._id, up) if up else None


@setter("EditBone.parent")
def set_edit_parent(self, v):
    was = self.parent
    if v is None:
        if was is not None and not was.select_head:
            was.select_tail = False
        call("doc.set_raw", self._id, self._path + ".parent", "")
        call("bone.set_connect", self._id, self.name, False)
        return
    up = v
    while up is not None:
        if up == self:
            return
        up = up.parent
    call("doc.set_raw", self._id, self._path + ".parent", v.name)
    check_connected(self)


def check_connected(self):
    up = self.parent
    if up is None:
        return
    if self.use_connect:
        _, tail, roll = shape(self)
        set_shape(self, shape(up)[1], tail, roll)
        if self.select_head:
            up.select_tail = True
    elif not up.select_head:
        up.select_tail = False


@setter("EditBone.use_connect")
def set_connect(self, v):
    call("bone.set_connect", self._id, self.name, bool(v))
    check_connected(self)


@function("EditBone.align_roll")
def align_roll(self, vector):
    """`ED_armature_ebone_roll_to_vector`"""
    from mathutils import Matrix, Vector
    along = (self.tail - self.head).normalized()
    to = Vector(vector).normalized()
    if not along.length or not to.length or abs(along.dot(to)) >= 1.0 - 1.1920929e-7:
        self.roll = 0.0
        return
    m = Matrix([call("bone.matrix_of", list(along), 0.0)[i:i + 3] for i in range(0, 9, 3)])
    x, z = m[0], m[2]
    flat = (to - along * to.dot(along)).normalized()
    from math import atan2
    self.roll = atan2(flat.dot(x), flat.dot(z))


@function("ArmatureEditBones.new")
def new_bone(self, name):
    from .objects import unique_name
    arm = self._obj
    if not in_edit_mode(arm._id):
        raise RuntimeError("Error: Armature '%s' not in edit mode, cannot add an editbone\n" % arm.name)
    new = unique_name(name or "Bone", names(arm._id))
    call("bone.add", arm._id, new)
    SHARED.get(arm._id, {}).pop(new, None)
    b = edit_bone(arm._id, new)
    entry(b)[1] = 0.0
    return b


@function("ArmatureEditBones.remove")
def remove_bone(self, bone):
    arm = self._obj
    if not in_edit_mode(arm._id):
        raise RuntimeError("Error: Armature '%s' not in edit mode, cannot remove an editbone\n" % arm.name)
    if bone._id != arm._id or bone.name not in names(arm._id):
        raise RuntimeError("Error: Armature '%s' does not contain bone '%s'\n" % (arm.name, bone.name))
    call("bone.remove", arm._id, bone.name)
    SHARED[arm._id].pop(bone.name, None)


@getter("ArmatureEditBones.active")
def active_edit_bone(self):
    n = call("bone.active", self._obj._id)
    return edit_bone(self._obj._id, n) if n is not None and in_edit_mode(self._obj._id) else None


@setter("ArmatureEditBones.active", "ArmatureBones.active")
def set_active_bone(self, v):
    if v is not None and v._id != self._obj._id and block_of(v._id).data != self._obj:
        print("ERROR: armature set active bone - new active does not come from this armature")
        return
    call("bone.set_active", self._obj._id, None if v is None else v.name)


@getter("ArmatureBones.active")
def active_bone(self):
    n = call("bone.active", self._obj._id)
    return None if n is None else self._obj.bones[n]


def custom_handle(name):
    field = name.rpartition(".")[2]

    @getter("EditBone." + field, "Bone." + field)
    def read(self):
        n = call("doc.get", self._id, "%s.%s" % (self._path, field))
        if not n or n not in names(self._id):
            return None
        return edit_bone(self._id, n) if self.bl_rna.identifier == "EditBone" else block_of(self._id).bones[n]

    @setter("EditBone." + field, "Bone." + field)
    def write(self, v):
        call("doc.set_raw", self._id, "%s.%s" % (self._path, field), "" if v is None else v.name)


custom_handle("bbone_custom_handle_start")
custom_handle("bbone_custom_handle_end")


def leaving():
    """Before edit mode ends."""
    import bpy
    for o in bpy.data.objects:
        if o.mode == "EDIT" and o.type == "ARMATURE":
            call("bone.lengthen", o.data._id)


# Bones at rest

def parents(arm):
    return call("doc.column", arm, "bones", "parent")


def bone(arm, name):
    return block_of(arm).bones[name] if name else None


getter("Bone.parent")(lambda self: bone(self._id, call("doc.get", self._id, self._path + ".parent")))


def bone_children(self):
    me = self.name
    return [n for n, p in zip(names(self._id), parents(self._id)) if p == me]


sources["Bone.children"] = CollectionSource(lambda s: len(bone_children(s)), lambda s, i: bone(s._id, bone_children(s)[i]), bone_children)


def within(self):
    """The matrix, head and tail of a bone in the space of its parent. `BKE_armature_where_is_bone`"""
    from mathutils import Vector
    head, tail, turn = self.head_local, self.tail_local, self.matrix_local.to_3x3()
    up = self.parent
    if up is None:
        return turn, head, tail
    back = up.matrix_local.to_3x3().inverted_safe()
    here = back @ (head - up.tail_local)
    turn = back @ turn
    return turn, here, here + Vector(turn.col[1]) * (tail - head).length


raw_getter("Bone.matrix")(lambda self: [x for row in within(self)[0] for x in row])
raw_getter("Bone.head")(lambda self: list(within(self)[1]))
raw_getter("Bone.tail")(lambda self: list(within(self)[2]))
getter("Bone.length")(lambda self: single([(self.tail_local - self.head_local).length])[0])


# Bones in a pose

def rig(self):
    return call("doc.get", self._id & ~EVALUATED, "data")


def pose_bone(ob, name):
    return ob.pose.bones[name] if name else None


getter("PoseBone.bone")(lambda self: rig(self).bones[self.name])


@getter("PoseBone.parent")
def pose_parent(self):
    up = self.bone.parent
    return None if up is None else self.id_data.pose.bones[up.name]


@getter("PoseBone.child")
def pose_child(self):
    """The first bone that is connected to this one."""
    me = self.name
    b = next((b for b in rig(self).bones if b.use_connect and b.parent is not None and b.parent.name == me), None)
    return None if b is None else self.id_data.pose.bones[b.name]


def posed(self, what, *args):
    return call("bone." + what, self._id & ~EVALUATED, self.name, *args)


raw_getter("PoseBone.matrix")(lambda self: posed(self, "pose", False))
raw_getter("PoseBone.matrix_channel")(lambda self: posed(self, "pose", True))
raw_getter("PoseBone.matrix_basis")(lambda self: posed(self, "basis"))
raw_getter("PoseBone.head")(lambda self: posed(self, "ends")[:3])
raw_getter("PoseBone.tail")(lambda self: posed(self, "ends")[3:])
getter("PoseBone.length")(lambda self: single([(self.tail - self.head).length])[0])


def by_columns(v):
    v = [x for row in v for x in row] if len(v) == 4 else list(v)
    return [float(v[r * 4 + c]) for c in range(4) for r in range(4)]


setter("PoseBone.matrix_basis")(lambda self, v: posed(self, "set_basis", by_columns(v)))
setter("PoseBone.matrix")(lambda self, v: posed(self, "set_basis", by_columns(posed(self, "to_local", by_columns(v)))))
MODES = {"QUATERNION": 0, "XYZ": 1, "XZY": 2, "YXZ": 3, "YZX": 4, "ZXY": 5, "ZYX": 6, "AXIS_ANGLE": -1}


@setter("PoseBone.rotation_mode", "Object.rotation_mode")
def set_rotation_mode(self, v):
    """The rotation stays when the way to write it changes."""
    if self.bl_rna.identifier == "Object":
        call("bone.turn", self._id, "", MODES[v], MODES[self.rotation_mode])
    else:
        call("bone.turn", self._id, self.name, MODES[v])
    call("doc.set_raw", self._id, step(self._path, "rotation_mode"), v)


@function("Object.convert_space")
def convert_space(self, pose_bone=None, matrix=None, from_space="WORLD", to_space="WORLD"):
    """`BKE_constraint_mat_convertspace`"""
    from mathutils import Matrix
    m = Matrix() if matrix is None else Matrix([list(matrix)[i:i + 4] for i in range(0, 16, 4)]) if len(matrix) == 16 else Matrix(matrix)
    for name, space in (("from_space", from_space), ("to_space", to_space)):
        if pose_bone is None and space in ("POSE", "LOCAL_WITH_PARENT"):
            raise RuntimeError("Error: '%s' '%s' is invalid when no pose bone is given!\n" % (name, space))
    for name, space in (("from_space", from_space), ("to_space", to_space)):
        if space == "CUSTOM":
            raise RuntimeError("Error: '%s' 'CUSTOM' is invalid when no custom space is given!\n" % name)
    if from_space == to_space:
        return m
    world = self.matrix_world
    if pose_bone is None:
        around = self.parent.matrix_world @ self.matrix_parent_inverse if self.parent else self.matrix_basis.to_3x3().normalized().to_4x4()
        return around @ m if from_space == "LOCAL" else around.inverted_safe() @ m

    def made(v):
        return Matrix([v[i:i + 4] for i in range(0, 16, 4)])
    rest = pose_bone.bone.matrix_local
    m = {"WORLD": lambda: world.inverted_safe() @ m, "POSE": lambda: m, "LOCAL_WITH_PARENT": lambda: rest @ m, "LOCAL": lambda: made(posed(pose_bone, "to_pose", by_columns(m)))}[from_space]()
    return {"WORLD": lambda: world @ m, "POSE": lambda: m, "LOCAL_WITH_PARENT": lambda: rest.inverted_safe() @ m, "LOCAL": lambda: made(posed(pose_bone, "to_local", by_columns(m)))}[to_space]()

@function("Bone.MatrixFromAxisRoll")
def matrix_from(cls, axis, roll):
    from mathutils import Matrix
    m = call("bone.matrix_of", [float(x) for x in axis], roll)
    return Matrix([m[i::3] for i in range(3)])


@function("Bone.AxisRollFromMatrix")
def axis_from(cls, matrix, axis=(0.0, 0.0, 0.0)):
    from mathutils import Matrix, Vector
    m = matrix if isinstance(matrix, Matrix) else Matrix([matrix[i:i + 3] for i in range(0, 9, 3)])
    along = Vector(axis) if any(axis) else Vector(m.to_3x3().col[1])
    return along, call("bone.roll_of", *(list(m.to_3x3().col[i]) for i in range(3)), list(along))


# Collections

FIELDS = ("name", "parent", "is_expanded", "is_visible", "is_solo", "bones")


def raw(arm):
    return [[c.get(k) for k in FIELDS] for c in call("doc.get", arm, "collections")]


def put(arm, all, active=None):
    """The active collection stays the same one wherever it moves to."""
    if active is None:
        active = call("doc.get", arm, "active_collection_index")
        before = [c[0] for c in ordered(raw(arm))]
        after = [c[0] for c in ordered(all)]
        if 0 <= active < len(before) and before[active] in after:
            active = after.index(before[active])
    call("bone.set_collections", arm, all, active)


def ordered(all):
    """In the order that Blender keeps them: those without a parent, then the children of each."""
    out = [c for c in all if not c[1]]
    for c in out:
        out.extend(x for x in all if x[1] == c[0])
    return out


def collection(arm, name):
    return make(class_of(struct("BoneCollection")), arm, "collections" + quoted(name))


PUBLIC["BoneCollection"] = lambda self: "collections_all" + quoted(self.name)


sources["Armature.collections_all"] = CollectionSource(lambda a: len(raw(a._id)), lambda a, i: collection(a._id, ordered(raw(a._id))[i][0]), lambda a: [c[0] for c in ordered(raw(a._id))])
sources["Armature.collections"] = CollectionSource(
    lambda a: len([c for c in raw(a._id) if not c[1]]), lambda a, i: collection(a._id, ordered(raw(a._id))[i][0]), lambda a: [c[0] for c in raw(a._id) if not c[1]])


def about(self):
    return next(c for c in raw(self._id) if c[0] == self.name)


def children(self):
    return [c[0] for c in raw(self._id) if c[1] == self.name]


sources["BoneCollection.children"] = CollectionSource(lambda s: len(children(s)), lambda s, i: collection(s._id, children(s)[i]), children)
sources["BoneCollection.bones"] = CollectionSource(
    lambda s: len(members(s)), lambda s, i: block_of(s._id).bones[members(s)[i]], lambda s: members(s))


def members(self):
    has = about(self)[5]
    return [] if in_edit_mode(self._id) else [n for n in has if n in names(self._id)]


@getter("BoneCollection.parent")
def collection_parent(self):
    up = about(self)[1]
    return collection(self._id, up) if up else None


@setter("BoneCollection.name")
def rename_collection(self, v):
    from .objects import unique_name
    old = self.name
    all = raw(self._id)
    new = unique_name(v or "Bones", [c[0] for c in all if c[0] != old])
    for c in all:
        c[0] = new if c[0] == old else c[0]
        c[1] = new if c[1] == old else c[1]
    put(self._id, all)
    self._path = "collections" + quoted(new)


@setter("BoneCollection.parent")
def set_collection_parent(self, v):
    up = v
    while up is not None:
        if up == self:
            raise RuntimeError("Error: Cannot make a bone collection a descendant of itself\n")
        up = up.parent
    all = raw(self._id)
    me = next(c for c in all if c[0] == self.name)
    all.remove(me)
    me[1] = v.name if v is not None else ""
    put(self._id, all + [me])


getter("BoneCollection.index")(lambda self: [c[0] for c in ordered(raw(self._id))].index(self.name))
getter("BoneCollection.child_number")(lambda self: [c[0] for c in raw(self._id) if c[1] == about(self)[1]].index(self.name))
getter("BoneCollection.is_editable")(lambda self: True)
getter("BoneCollection.is_local_override")(lambda self: False)


@setter("BoneCollection.child_number")
def set_child_number(self, v):
    all = raw(self._id)
    me = next(c for c in all if c[0] == self.name)
    among = [c for c in all if c[1] == me[1]]
    v = min(v, len(among) - 1)
    if v < 0:
        return
    among.remove(me)
    among.insert(v, me)
    it = iter(among)
    put(self._id, [next(it) if c[1] == me[1] else c for c in all])


@getter("BoneCollection.is_visible_ancestors")
def visible_above(self):
    up = self.parent
    while up is not None:
        if not up.is_visible:
            return False
        up = up.parent
    return True


@getter("BoneCollection.is_visible_effectively")
def visible_really(self):
    if any(c[4] for c in raw(self._id)):
        return self.is_solo
    return self.is_visible and self.is_visible_ancestors


def bone_name(collection, bone):
    if bone.bl_rna.identifier == "PoseBone":
        if block_of(bone._id).data._id != collection._id:
            raise RuntimeError("Error: Cannot (un)assign bone from another armature\n")
    return bone.name


@function("BoneCollection.assign")
def assign(self, bone):
    all = raw(self._id)
    me = next(c for c in all if c[0] == self.name)
    n = bone_name(self, bone)
    if n in me[5]:
        return False
    me[5].append(n)
    put(self._id, all)
    return True


@function("BoneCollection.unassign")
def unassign(self, bone):
    all = raw(self._id)
    me = next(c for c in all if c[0] == self.name)
    n = bone_name(self, bone)
    if n not in me[5]:
        return False
    me[5].remove(n)
    put(self._id, all)
    return True


@function("BoneCollections.new")
def new_collection(self, name, parent=None):
    from .objects import unique_name
    arm = self._obj
    all = raw(arm._id)
    if parent is not None and (parent._id != arm._id or parent.name not in [c[0] for c in all]):
        raise RuntimeError("Error: Bone collection '%s' not found in Armature '%s'\n" % (parent.name, arm.name))
    new = unique_name(name or "Bones", [c[0] for c in all])
    put(arm._id, all + [[new, parent.name if parent is not None else "", False, True, False, []]], None if all else -1)
    return collection(arm._id, new)


@function("BoneCollections.remove")
def remove_collection(self, bone_collection):
    arm = self._obj
    all = raw(arm._id)
    me = next((c for c in all if c[0] == bone_collection.name), None)
    active = self.active_index
    # The children take the place of what goes.
    at = all.index(me)
    kids = [c for c in all if c[1] == me[0]]
    for c in kids:
        c[1] = me[1]
    put(arm._id, all[:at] + kids + [c for c in all[at + 1:] if c not in kids])
    left = ordered(raw(arm._id))

    def beside(i):
        return 0 <= i < len(left) and left[i][1] == me[1]
    if active >= 0:
        active = active if beside(active) else active - 1 if active and beside(active - 1) else next((i for i, c in enumerate(left) if c[0] == me[1]), -1)
        call("doc.set_raw", arm._id, "active_collection_index", active)


@function("BoneCollections.move")
def move_collection(self, from_index, to_index):
    c = collection(self._obj._id, ordered(raw(self._obj._id))[from_index][0])
    other = collection(self._obj._id, ordered(raw(self._obj._id))[to_index][0])
    if about(c)[1] != about(other)[1]:
        raise RuntimeError("Error: Cannot move collection from index '%d' to '%d'\n" % (from_index, to_index))
    set_child_number(c, other.child_number)


@getter("BoneCollections.active_index")
def active_index(self):
    return call("doc.get", self._obj._id, "active_collection_index")


getter("BoneCollections.active_name")(lambda self: ordered(raw(self._obj._id))[self.active_index][0] if 0 <= self.active_index < len(raw(self._obj._id)) else "")
getter("BoneCollections.active")(lambda self: collection(self._obj._id, self.active_name) if self.active_name else None)
getter("BoneCollections.is_solo_active")(lambda self: any(c[4] for c in raw(self._obj._id)))
setter("BoneCollections.active_index")(lambda self, v: call("doc.set_raw", self._obj._id, "active_collection_index", v if 0 <= v < len(raw(self._obj._id)) else -1))
setter("BoneCollections.active_name")(lambda self, v: setattr(self, "active_index", next((i for i, c in enumerate(ordered(raw(self._obj._id))) if c[0] == v), -1)))
setter("BoneCollections.active")(lambda self, v: setattr(self, "active_name", "" if v is None else v.name))


def memberships(self):
    return [c[0] for c in ordered(raw(self._id)) if self.name in c[5]]


sources["Bone.collections"] = sources["EditBone.collections"] = CollectionSource(
    lambda s: len(memberships(s)), lambda s, i: collection(s._id, memberships(s)[i]), memberships)


@function("BoneCollectionMemberships.clear")
def clear_memberships(self):
    all = raw(self._obj._id)
    for c in all:
        if self._obj.name in c[5]:
            c[5].remove(self._obj.name)
    put(self._obj._id, all)
