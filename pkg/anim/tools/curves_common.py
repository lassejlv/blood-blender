# SPDX-License-Identifier: GPL-3.0-or-later
"""F-curves and their modifiers as plain numbers, in the order `curve_tests.blood` reads them."""


def enum(owner, prop, name):
    return owner.bl_rna.properties[prop].enum_items[name].value


INTERP = ["CONSTANT", "LINEAR", "BEZIER", "BACK", "BOUNCE", "CIRC", "CUBIC", "ELASTIC", "EXPO", "QUAD", "QUART", "QUINT", "SINE"]
EASING = ["AUTO", "EASE_IN", "EASE_OUT", "EASE_IN_OUT"]
HANDLE = ["FREE", "AUTO", "VECTOR", "ALIGNED", "AUTO_CLAMPED"]
KEYTYPE = ["KEYFRAME", "EXTREME", "BREAKDOWN", "JITTER", "MOVING_HOLD", "GENERATED"]


def key(k):
    return [*k.handle_left, *k.co, *k.handle_right, float(k.back), float(k.amplitude), float(k.period),
            enum(k, "interpolation", k.interpolation), enum(k, "easing", k.easing),
            HANDLE.index(k.handle_left_type), HANDLE.index(k.handle_right_type), KEYTYPE.index(k.type),
            int(k.select_left_handle), int(k.select_control_point), int(k.select_right_handle)]


def keys(fc):
    return [key(k) for k in fc.keyframe_points]


def modifier(m):
    d = {"type": m.type, "mute": m.mute, "use_range": m.use_restricted_range, "use_influence": m.use_influence,
         "f": [m.frame_start, m.frame_end, m.blend_in, m.blend_out, m.influence], "p": [], "i": []}
    if m.type == "GENERATOR":
        d["i"] = [int(m.mode == "POLYNOMIAL_FACTORISED"), int(m.use_additive)]
        d["p"] = list(m.coefficients)
    elif m.type == "FNGENERATOR":
        d["i"] = [enum(m, "function_type", m.function_type), int(m.use_additive)]
        d["p"] = [m.amplitude, m.phase_multiplier, m.phase_offset, m.value_offset]
    elif m.type == "ENVELOPE":
        d["p"] = [m.reference_value, m.default_min, m.default_max]
        for c in m.control_points:
            d["p"] += [c.min, c.max, c.frame]
    elif m.type == "CYCLES":
        d["i"] = [enum(m, "mode_before", m.mode_before), enum(m, "mode_after", m.mode_after), m.cycles_before, m.cycles_after]
    elif m.type == "NOISE":
        d["i"] = [enum(m, "blend_type", m.blend_type), m.depth, int(m.use_legacy_noise)]
        d["p"] = [m.scale, m.strength, m.phase, m.offset, m.lacunarity, m.roughness]
    elif m.type == "LIMITS":
        d["i"] = [int(m.use_min_x), int(m.use_max_x), int(m.use_min_y), int(m.use_max_y)]
        d["p"] = [m.min_x, m.max_x, m.min_y, m.max_y]
    elif m.type == "STEPPED":
        d["i"] = [int(m.use_frame_start), int(m.use_frame_end)]
        d["p"] = [m.frame_step, m.frame_offset, m.frame_start, m.frame_end]
    elif m.type == "SMOOTH":
        d["i"] = [m.filter_width]
        d["p"] = [m.sigma]
    return d
