# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay examples/orrery.jsonl in Blender 5.3.1. Pass the PNG path after --."""
import json
from pathlib import Path
import sys

import bpy


def socket(sockets, identifier):
    return next(s for s in sockets if s.identifier == identifier)


def shader(owner, spec):
    tree = owner.node_tree
    tree.nodes.clear()
    nodes = {}
    for name, row in spec["nodes"].items():
        n = nodes[name] = tree.nodes.new(row["type"])
        n.name = name
        for key, value in row.get("settings", {}).items():
            if key == "sun_direction":
                value = tuple(map(float, value.split()))
            setattr(n, key, value)
        for key, value in row.get("inputs", {}).items():
            socket(n.inputs, key).default_value = value
    for a, output, b, input_id in spec["links"]:
        tree.links.new(socket(nodes[a].outputs, output), socket(nodes[b].inputs, input_id))


def lookup(block):
    kind, name = block.split("/", 1) if "/" in block else ("Object", block)
    return getattr(bpy.data, kind.lower() + "s")[name]


def apply(target, values):
    for key, value in values.items():
        parent, _, attr = key.rpartition(".")
        dest = target.path_resolve(parent) if parent else target
        if attr in {"world", "material"}:
            value = lookup(value)
        setattr(dest, attr, value)
        if attr == "type" and isinstance(target, bpy.types.Light):
            target = bpy.data.lights[target.name]


def run(commands, output):
    bpy.ops.wm.read_factory_settings(use_empty=False)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.view_settings.view_transform = "Standard"
    s.render.dither_intensity = 0
    s.cycles.device = "CPU"
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.cycles.sampling_pattern = "BLUE_NOISE"
    s.cycles.blur_glossy = 1
    trees = {}
    for command in commands:
        op = command["op"]
        args = command.get("args", {})
        if op == "data.new_shader":
            trees[args["name"]] = args
        elif op == "data.new":
            blocks = getattr(bpy.data, args["kind"].lower() + "s")
            owner = blocks.new(args["name"])
            shader(owner, trees[args["values"]["node_tree"].split("/", 1)[1]])
            if args["kind"] == "WORLD":
                owner.cycles.sampling_method = "MANUAL"
                owner.cycles.sample_map_resolution = 512
        elif op == "data.set":
            apply(lookup(args["on"]) if "on" in args else bpy.context.object, args["values"])
        elif op == "render.render":
            s.cycles.samples = args["samples"]
            s.cycles.seed = args["seed"]
            s.render.filepath = str(output.resolve())
            bpy.ops.render.render(write_still=True)
        else:
            category, name = op.split(".")
            getattr(getattr(bpy.ops, category), name)(**args)


if __name__ == "__main__":
    script = Path(__file__).resolve().parents[1] / "examples/orrery.jsonl"
    run(map(json.loads, script.read_text().splitlines()), Path(sys.argv[sys.argv.index("--") + 1]))
