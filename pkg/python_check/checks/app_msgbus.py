# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy
B = bpy.msgbus; D = bpy.data; C = bpy.context; o = D.objects.new("Cube", None); own = object(); seen = []
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
def hear(*a): seen.append(a)
def flush(): r = list(seen); del seen[:]; return r
"""
CASES = {
    "subscribe_rna": """
B.subscribe_rna(key=(bpy.types.Object, "location"), owner=own, args=(1, 2), notify=hear), B.subscribe_rna(key=o.path_resolve("name", False), owner=own, args=(), notify=hear), B.subscribe_rna(key=bpy.types.Material, owner=own, args=(3,), notify=hear), B.subscribe_rna(key=o, owner=own, args=(4,), notify=hear, options={"PERSISTENT"})
t(B.subscribe_rna), t(B.subscribe_rna, key=3, owner=own, args=(), notify=hear), t(B.subscribe_rna, key=(bpy.types.Object, "nope"), owner=own, args=(), notify=hear), t(B.subscribe_rna, key=(bpy.types.Object,), owner=own, args=(), notify=hear), t(B.subscribe_rna, key=(3, "x"), owner=own, args=(), notify=hear), t(B.subscribe_rna, key=o, owner=own, args=3, notify=hear), t(B.subscribe_rna, key=o, owner=own, args=(), notify=3), t(B.subscribe_rna, key=o, owner=own, args=(), notify=hear, options={"X"}), t(B.subscribe_rna, o, own, (), hear), t(B.subscribe_rna, key=o, args=(), notify=hear)
""",
    "publish_rna": """
B.publish_rna(key=(bpy.types.Object, "location")), B.publish_rna(key=o), t(B.publish_rna), t(B.publish_rna, key=3), t(B.publish_rna, o), t(B.publish_rna, key=(bpy.types.Object, "nope")), flush()
""",
    "clear_by_owner": """
B.clear_by_owner(own), B.clear_by_owner(3), t(B.clear_by_owner), t(B.clear_by_owner, own, 1)
""",
}
