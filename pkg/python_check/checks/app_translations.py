# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy
T = bpy.app.translations
for name in ("mine", "a", "b", "c", "bad", "bad2"): T.unregister(name)
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
"""
TEXT = "f = T.%s; f('Cube'), f('Cube', 'Operator'), f(msgid='x', msgctxt=None), t(f), t(f, 3), t(f, 'a', 3), t(f, 'a', 'b', 'c'), f('')"
CASES = {n: TEXT % n for n in ("pgettext", "pgettext_data", "pgettext_iface", "pgettext_rpt", "pgettext_tip", "pgettext_n")}
CASES.update({
    "contexts": "type(T.contexts).__name__, T.contexts, [(n, getattr(T.contexts, n)) for n in dir(T.contexts) if n[0] != '_' and n not in ('count', 'index')], T.contexts.default",
    "contexts_C_to_py": "type(T.contexts_C_to_py).__name__, dict(T.contexts_C_to_py)",
    "locale": "T.locale, t(setattr, T, 'locale', 'x')",
    "locales": "T.locales, t(setattr, T, 'locales', 'x')",
    "locale_explode": "[T.locale_explode(x) for x in ('fr_FR', 'sr_RS@latin', 'fr', 'uz@cyrillic', '', 'zh_HANS', 'a_b_c')], t(T.locale_explode), t(T.locale_explode, 3), T.locale_explode(locale='de_DE')",
    "register": """
T.register("mine", {"fr_FR": {("*", "Hi"): "Salut"}}), t(T.register, "mine", {}), t(T.register, "b", 3), t(T.register, 3, {}), t(T.register), T.pgettext("Hi"); 
t(T.register, "bad", {"fr_FR": 3}), t(T.register, "bad2", {"fr_FR": {"x": "y"}}), t(T.register, module_name="c", translations_dict={})
""",
    "unregister": """
T.register("mine", {}), T.unregister("mine"), t(T.unregister, "mine"), t(T.unregister), t(T.unregister, 3)
""",
})
