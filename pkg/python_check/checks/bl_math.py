# SPDX-License-Identifier: GPL-3.0-or-later
SETUP = "import bl_math as M"
CASES = {
    "clamp": """
M.clamp(2.5), M.clamp(-1), M.clamp(0.3)
M.clamp(7, 1, 5), M.clamp(0, 1, 5), M.clamp(3, 5, 1)
M.clamp("a")
""",
    "lerp": """
M.lerp(1, 5, 0.3), M.lerp(-2.5, 9, 1.7)
M.lerp("a", 1, 2)
""",
    "smoothstep": """
M.smoothstep(0, 10, 3), M.smoothstep(5, 1, 2.5), M.smoothstep(0, 1, 7), M.smoothstep(0, 1, -7)
M.smoothstep(2, 2, 3), M.smoothstep(2, 2, 1)
""",
}
