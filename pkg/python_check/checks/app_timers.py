# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy, functools
T = bpy.app.timers
def f(): return None
def g(a): return 1.0
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
"""
CASES = {
    "is_registered": "T.is_registered(f), t(T.is_registered), t(T.is_registered, 3), t(T.is_registered, f, f)",
    "register": """
T.register(f), T.is_registered(f), T.register(f, first_interval=5), T.register(f, first_interval=1, persistent=True), T.is_registered(f)
p = functools.partial(g, 3); T.register(p), T.is_registered(p), T.is_registered(functools.partial(g, 3)), T.is_registered(g)
t(T.register), t(T.register, 3), t(T.register, f, 5), t(T.register, f, first_interval=-1), t(T.register, f, first_interval="x"), t(T.register, f, persistent=3), t(T.register, function=f)
""",
    "unregister": """
T.register(f); T.unregister(f), T.is_registered(f), t(T.unregister, f), t(T.unregister, 3), t(T.unregister)
""",
}
