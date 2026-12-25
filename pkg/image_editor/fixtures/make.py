# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes the cases of this folder: python3 pkg/image_editor/fixtures/make.py [NAME ..]

box.json is the one of pkg/uv_edit/fixtures.
"""
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
r = lambda x: round(x, 6)


def editor(rng):
    s = {"zoom": rng.choice((1.0, 0.25, 3.0, r(rng.uniform(0.05, 9)))), "offset": [r(rng.uniform(-400, 400)), r(rng.uniform(-400, 400))],
         "cursor": [r(rng.uniform(-1, 2)), r(rng.uniform(-1, 2))], "tiles": rng.choice(([1, 1], [3, 2]))}
    if rng.random() < 0.6:
        s["image"] = [*rng.choice(((512, 512), (4096, 1000), (64, 2000), (9000, 7000))), *rng.choice(((1, 1), (1, 1), (1, 2), (4, 3)))]
    return s


def box(rng, case):
    x, y = rng.uniform(-1, 0.5), rng.uniform(-1, 0.5)
    size = rng.uniform(0.3, 2)
    case["space"]["view"] = [r(x), r(x + size), r(y), r(y + size * 0.6)]
    a, b = sorted(rng.sample(range(1500), 2)), sorted(rng.sample(range(900), 2))
    return {"xmin": a[0], "xmax": a[1] + 5, "ymin": b[0], "ymax": b[1] + 5, "wait_for_input": False, "zoom_out": rng.random() < 0.4}


def to(rng, case):
    case["space"]["to_mouse"] = rng.random() < 0.7
    return {"location": [r(rng.uniform(-0.5, 1.5)), r(rng.uniform(-0.5, 1.5))]}


def selected(rng, case):
    case["mesh"] = rng.choice(("fixture:suzanne_uv", "./fixtures/box.json"))
    return {}


SETS = {
    "view_all": lambda rng, case: {"fit_view": rng.random() < 0.5},
    "view_cursor_center": lambda rng, case: {**selected(rng, case), "fit_view": rng.random() < 0.5},
    "view_center_cursor": selected,
    "view_selected": selected,
    "view_pan": lambda rng, case: {"offset": [r(rng.uniform(-90, 90)), r(rng.uniform(-90, 90))]},
    "view_zoom": lambda rng, case: {"factor": rng.choice((0.5, 1.1, 40.0, 0.001, 2000.0))},
    "view_zoom_in": to,
    "view_zoom_out": to,
    "view_zoom_ratio": lambda rng, case: {"ratio": rng.choice((0.125, 1.0, 8.0, 0.0001, 100000.0))},
    "view_zoom_border": box,
    "change_frame": lambda rng, case: {"frame": rng.randrange(-20, 400)},
}


def subject(rng, case, small=1):
    case["pixels"] = {"size": [rng.choice((small, 2, 3, 17, 64, 130)), rng.choice((small, 2, 5, 31, 64, 90))], "float": rng.random() < 0.4}
    if rng.random() < 0.3:
        tiled(rng, case)


def tiled(rng, case):
    n = rng.randint(1, 3)
    case["pixels"].update(tiles=[x for number in sorted(rng.sample(range(1002, 1025), n)) for x in (number, rng.randint(1, 90), rng.randint(1, 90))],
                          active=rng.randint(0, n))


def tile(rng, case):
    subject(rng, case)
    tiled(rng, case)
    return {"width": rng.randint(1, 150), "height": rng.randint(1, 150), "color": [r(rng.random()) for _ in range(4)], "alpha": rng.random() < 0.6,
            "generated_type": rng.choice(("BLANK", "UV_GRID", "COLOR_GRID")), "float": rng.random() < 0.4}


def tile_add(rng, case):
    props = tile(rng, case)
    return {**props, "number": rng.randint(1002, 1025), "count": rng.choice((1, 1, 2, 5)), "label": rng.choice(("", "Arm")), "fill": True}


def tile_remove(rng, case):
    tile(rng, case)
    return {}


def new(rng, case):
    case["pixels"] = {}
    kind = rng.choice(("BLANK", "UV_GRID", "UV_GRID", "COLOR_GRID", "COLOR_GRID", "COLOR_GRID"))
    # The last sizes have every letter and digit of the color grid.
    size = rng.choice(((1, 1), (7, 40), (300, 200), (511, 130), (1000, 256), (4700, 60), (128, 4700)))
    color = [r(rng.uniform(0, 1.2)) for _ in range(4)]
    return {"name": rng.choice(("Untitled", "Skin")), "width": size[0], "height": size[1], "color": color,
            "alpha": rng.random() < 0.6, "generated_type": kind, "float": rng.random() < 0.4, "tiled": rng.random() < 0.3}


def flip(rng, case):
    subject(rng, case)
    return dict(zip(("use_flip_x", "use_flip_y"), rng.choice(((True, False), (False, True), (True, True), (False, False)))))


def turn(rng, case):
    subject(rng, case)
    return {"degrees": rng.choice(("90", "180", "270"))}


def invert(rng, case):
    subject(rng, case)
    return {"invert_" + c: rng.random() < 0.5 for c in "rgba"}


def resize(rng, case):
    subject(rng, case)
    x, y = case["pixels"]["size"]
    return {"all_udims": rng.random() < 0.5, "size": rng.choice(([x, y], [x * 2, y * 3], [max(x // 2, 1), max(y // 2, 1)], [rng.randint(1, 200), rng.randint(1, 200)], [x, rng.randint(1, 99)]))}


def rendered(rng, case):
    a, b, c, d = (r(rng.uniform(0, 0.4)), r(rng.uniform(0.6, 1)), r(rng.uniform(0, 0.4)), r(rng.uniform(0.6, 1)))
    case["render"] = {"size": [rng.randint(20, 60), rng.randint(20, 60), rng.choice((100, 100, 50))], "into": [0, *rng.sample(range(1, 8), rng.choice((0, 0, 1, 3)))],
                      "active": rng.choice((0, 0, 1, 7, rng.randrange(8)))}
    if rng.random() < 0.5:
        case["render"].update(border=[a, b, c, d], crop=rng.random() < 0.6)
    x, y = rng.uniform(-0.4, 0.2), rng.uniform(-0.4, 0.2)
    case["space"] = {"view": [r(x), r(x + rng.uniform(0.5, 1.6)), r(y), r(y + rng.uniform(0.5, 1.6))]}
    return {}


def region(rng, case):
    rendered(rng, case)
    a, b = sorted(rng.sample(range(1500), 2)), sorted(rng.sample(range(900), 2))
    if rng.random() < 0.2:
        a, b, case["space"]["view"] = (0, 1577), (0, 955), [-0.1, 1.1, -0.2, 1.2]
    return {"xmin": a[0], "xmax": a[1], "ymin": b[0], "ymax": b[1], "wait_for_input": False}


FILES = ("clear.png", "solid.png", "deep.png", "photo.jpg", "old.tga", "raw.tga", "page.bmp", "print.tif", "light.exr", "sky.hdr")


def folder(rng, case, start=("open", "open", "new")):
    """Two files, with one open or a new image in the editor."""
    names = rng.sample(FILES, 2)
    case["files"] = ["./fixtures/files/" + n for n in names]
    if rng.choice(start) == "new":
        steps = [["image.new", {"name": "Made", "width": 9, "height": 5, "generated_type": "UV_GRID", "color": [0.2, 0.5, 0.9, 0.6], "alpha": rng.random() < 0.6, "float": rng.random() < 0.4}]]
    else:
        steps = [["image.open", {"filepath": names[0]}]]
    case["steps"] = steps
    return names


def paint(rng, case):
    if rng.random() < 0.7:
        case["steps"].append(["image.invert", {"invert_r": True, "invert_a": rng.random() < 0.3}])


def on_files(last):
    """Cases for an operator that works with files: `last` adds it to the steps."""
    def make(rng, case):
        names = folder(rng, case)
        last(rng, case, names)
        return None
    return make


def opened(rng, case, names):
    case["steps"] = [["image.open", {"filepath": names[0]}]]
    if rng.random() < 0.4:
        paint(rng, case)
        case["steps"].append(["image.open", {"filepath": rng.choice(names)}])


def reloaded(rng, case, names):
    paint(rng, case)
    if rng.random() < 0.3 and case["steps"][0][0] == "image.open":
        case["steps"].append(["image.pack", {}])
        if rng.random() < 0.5:
            case["steps"].append(["remove", {}])
    case["steps"].append(["image.reload", {}])


def packed(rng, case, names):
    paint(rng, case)
    case["steps"].append(["image.pack", {}])
    case["may_fail"] = True


def unpacked(rng, case, names):
    case["steps"] = [["image.open", {"filepath": names[0]}]]
    paint(rng, case)
    # "//" is the folder of the blend file.
    case["blend"] = True
    case["steps"] += [["image.pack", {}], ["image.unpack", {"method": rng.choice(("REMOVE", "USE_ORIGINAL", "WRITE_ORIGINAL", "WRITE_LOCAL", "USE_LOCAL"))}]]


def saved(rng, case, names):
    case["steps"] = [["image.open", {"filepath": names[0]}]]
    paint(rng, case)
    if rng.random() < 0.2:
        case["steps"].append(["image.pack", {}])
    case["steps"].append(["image.save", {}])


def saved_as(rng, case, names):
    paint(rng, case)
    case["steps"].append(["image.save_as", {"filepath": rng.choice(("other.png", "other", names[1])), "copy": rng.random() < 0.4, "save_as_render": rng.random() < 0.2}])


def saved_all(rng, case, names):
    case["steps"].append(["image.invert", {"invert_g": True}])
    case["steps"] += [["image.open", {"filepath": names[1]}], ["image.invert", {"invert_b": True}], ["image.save_all_modified", {}]]


def many(rng, case):
    """A folder with files that are tiles or frames, and some that are neither."""
    kind = rng.choice(("udim", "udim", "uv", "walk", "walk"))
    pick = lambda: "./fixtures/files/" + rng.choice(FILES[:3])
    if kind == "udim":
        names = ["skin.%d.png" % n for n in rng.sample((1001, 1002, 1003, 1011, 1012, 1021, 1040), rng.randint(1, 4))]
    elif kind == "uv":
        names = ["skin_u%d_v%d.png" % rng.choice(((1, 1), (2, 1), (1, 2))) for _ in range(1)] + ["skin_u3_v2.png"]
    else:
        start, pad = rng.choice((0, 1, 5, 98)), rng.choice((1, 4))
        names = ["walk" + str(start + i).zfill(pad) + ".png" for i in rng.sample(range(5), rng.randint(2, 5))]
    names = list(dict.fromkeys(names))
    case["files"], case["names"] = [pick() for _ in names], list(names)
    if rng.random() < 0.6:
        props = {"filepath": names[0], "directory": "", "files": names}
    else:
        props = {"filepath": names[0]}
    if rng.random() < 0.2:
        props["use_udim_detecting"] = False
    if rng.random() < 0.2:
        props["use_sequence_detection"] = False
    case["steps"] = [["image.open", props]]
    return kind, names


def painted(rng, case):
    if rng.random() < 0.7:
        case["steps"].append(["image.invert", {"invert_g": True}])


def many_opened(rng, case):
    many(rng, case)
    if rng.random() < 0.3:
        painted(rng, case)
        case["steps"].append(case["steps"][0])


def then(op, props=lambda rng, kind: {}, only=("udim", "uv")):
    def make(rng, case):
        kind, _ = many(rng, case)
        while kind not in only or "false" in json.dumps(case["steps"]):
            kind, _ = many(rng, case)
        painted(rng, case)
        case["may_fail"] = True
        case["blend"] = op == "unpack"
        if op == "unpack" or op in ("save", "reload", "save_all_modified") and rng.random() < 0.3 and kind != "walk":
            case["steps"].append(["image.pack", {}])
        case["steps"].append(["image." + op, props(rng, kind)])
    return make


def images_opened(rng, case):
    kind, names = many(rng, case)
    del case["steps"][:]
    case["files"].append("./fixtures/files/photo.jpg")
    case["names"].append("photo.jpg")
    names.append("photo.jpg")
    rng.shuffle(names)
    case["steps"].append(["image.open_images", {"directory": "", "files": names, "use_sequence_detection": rng.random() < 0.8, "use_udim_detection": rng.random() < 0.8}])


def sequence_saved(rng, case):
    then("save_sequence", only=("walk",))(rng, case)
    # Blender writes linear numbers into a PNG of 16 bits here, as if they were sRGB. The port does not.
    case["files"] = [f.replace("deep", "clear") for f in case["files"]]


def lined(rng, case):
    subject(rng, case)
    if rng.random() < 0.4:
        tiled(rng, case)
    x, y = rng.uniform(-0.4, 0.2), rng.uniform(-0.4, 0.2)
    case["space"] = {"view": [r(x), r(x + rng.uniform(0.5, 2.6)), r(y), r(y + rng.uniform(0.5, 2.6))]}
    return {"xstart": rng.randrange(1578), "xend": rng.randrange(1578), "ystart": rng.randrange(956), "yend": rng.randrange(956)}


def framed(rng, case):
    then("change_frame", lambda rng, kind: {"frame": rng.choice((0, 1, 2, 3, 4, 9))}, ("walk",))(rng, case)
    # A frame that was painted on stays on show here, so these are only looked at.
    case["steps"] = [s for s in case["steps"] if s[0] != "image.invert"]


# More cases for some, of images with many files.
MORE = {"open": many_opened, "open_images": images_opened, "reload": then("reload", only=("udim", "uv", "walk")), "pack": then("pack"), "save": then("save", only=("udim", "uv", "walk")),
        "unpack": then("unpack", lambda rng, kind: {"method": rng.choice(("REMOVE", "USE_ORIGINAL", "WRITE_ORIGINAL", "WRITE_LOCAL", "USE_LOCAL"))}),
        "save_as": then("save_as", lambda rng, kind: {"filepath": rng.choice(("other.<UDIM>.png", "other_<UVTILE>.png", "other.png")), "copy": rng.random() < 0.3}),
        "save_all_modified": then("save_all_modified"), "save_sequence": sequence_saved, "change_frame": framed}

OTHERS = {"sample_line": lined, "file_browse": on_files(lambda rng, case, names: case["steps"].append(["image.file_browse", {"filepath": names[1]}])), "new": new, "flip": flip, "rotate_orthogonal": turn, "invert": invert, "resize": resize, "tile_add": tile_add, "open": on_files(opened), "reload": on_files(reloaded),
          "replace": on_files(lambda rng, case, names: case["steps"].append(["image.replace", {"filepath": names[1]}])), "pack": on_files(packed), "unpack": on_files(unpacked),
          "save": on_files(saved), "save_as": on_files(saved_as), "save_all_modified": on_files(saved_all), "tile_remove": tile_remove, "tile_fill": tile,
          "cycle_render_slot": lambda rng, case: {**rendered(rng, case), "reverse": rng.random() < 0.5}, "clear_render_slot": rendered,
          "add_render_slot": rendered, "remove_render_slot": rendered, "render_border": region, "clear_render_border": rendered}

if __name__ == "__main__":
    for name in sys.argv[1:] or dict.fromkeys((*SETS, *OTHERS, *MORE)):
        rng = random.Random(name)
        lines = []
        for _ in range(30 if name in SETS or name in OTHERS else 0):
            case = {} if name in OTHERS else {"space": editor(rng)}
            case["props"] = {**SETS, **OTHERS}[name](rng, case)
            if case["props"] is None:
                # Of the steps the last one is the operator that the case is for.
                case["props"] = case["steps"][-1][1]
            lines.append(json.dumps(case, separators=(",", ":")))
        for _ in range(24 if name in MORE else 0):
            case = {}
            MORE[name](rng, case)
            case["props"] = case["steps"][-1][1]
            lines.append(json.dumps(case, separators=(",", ":")))
        with open(os.path.join(HERE, name + ".jsonl"), "w") as f:
            f.write("\n".join(lines) + "\n")
