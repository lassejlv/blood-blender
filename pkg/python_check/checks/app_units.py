# SPDX-License-Identifier: GPL-3.0-or-later
STORY = True
SETUP = """
import bpy
from bpy.utils import units as U
def t(f, *a, **k):
    try: return f(*a, **k)
    except Exception as e: return type(e).__name__, str(e)
VALUES = (0, 1, .5, -2.25, 1234.5678, .00012, 1e-7, 1e6, 12.3456789, .3048, 1.6093)
"""
CASES = {
    "systems": "U.systems, len(U.systems), type(U.systems).__name__, U.systems.METRIC",
    "categories": "U.categories, len(U.categories), type(U.categories).__name__, U.categories.LENGTH",
    "to_string": """
[(s, c, [t(U.to_string, s, c, v) for v in VALUES]) for s in U.systems for c in U.categories]
[(p, [t(U.to_string, s, c, v, precision=p) for s in ("METRIC", "IMPERIAL") for c in ("LENGTH", "AREA", "VOLUME", "MASS", "ROTATION", "TIME") for v in VALUES]) for p in (0, 1, 6)]
[t(U.to_string, s, c, v, split_unit=True) for s in U.systems for c in U.categories for v in VALUES]
[t(U.to_string, s, c, v, split_unit=True, precision=6, compatible_unit=True) for s in U.systems for c in U.categories if s != "NONE" and c != "NONE" for v in VALUES]
[t(U.to_string, s, c, v, compatible_unit=True) for s in U.systems for c in U.categories if s != "NONE" and c != "NONE" for v in VALUES]
t(U.to_string, "X", "LENGTH", 1), t(U.to_string, "METRIC", "X", 1), t(U.to_string, "METRIC", "LENGTH", 1, precision=-1), t(U.to_string, "METRIC", "LENGTH", 1, 99), t(U.to_string, unit_system="METRIC", unit_category="LENGTH", value=2), t(U.to_string, "METRIC")
""",
    "to_value": """
[(s, x, t(U.to_value, s, "LENGTH", x)) for s in U.systems for x in ("1", "2.5", "10 cm", "10cm", "1m 20cm", "1 m, 3 cm", "1'2\\"", "3 ft 4 in", "2 km + 3 m", "2*3m", "1mi", "7 um", "7µm", "-4m", "(1+2)m", "5thou", "3 yd", "2 furlongs", "1.5.2", "", "abc", "3 chain", "10 centimeters", "4 inches", "1e3mm", "2e-3")]
[(c, x, t(U.to_value, "METRIC", c, x)) for c, x in (("AREA", "3 m2"), ("AREA", "4 cm²"), ("AREA", "2 ha"), ("VOLUME", "2 L"), ("VOLUME", "3 cm3"), ("MASS", "5 kg"), ("MASS", "3 g"), ("MASS", "2 tonne"), ("ROTATION", "90"), ("ROTATION", "90d"), ("ROTATION", "1r"), ("ROTATION", "30'"), ("TIME", "2 min"), ("TIME", "3 s"), ("TIME", "1 hr"), ("VELOCITY", "3 m/s"), ("VELOCITY", "10 km/h"), ("ACCELERATION", "9.8 m/s2"), ("CAMERA", "35 mm"), ("CAMERA", "1 in"), ("POWER", "100 W"), ("POWER", "2 kW"), ("TEMPERATURE", "300 K"), ("TEMPERATURE", "20 C"), ("WAVELENGTH", "500 nm"), ("COLOR_TEMPERATURE", "6500 K"), ("FREQUENCY", "440 Hz"), ("FREQUENCY", "2 kHz"), ("TIME_ABSOLUTE", "5 s"), ("NONE", "4"))]
t(U.to_value, "METRIC", "LENGTH", "3", str_ref_unit="cm"), t(U.to_value, "METRIC", "LENGTH", "3", str_ref_unit="mm"), t(U.to_value, "IMPERIAL", "LENGTH", "3", str_ref_unit="in"), t(U.to_value, "X", "LENGTH", "3"), t(U.to_value, "METRIC", "X", "3"), t(U.to_value, "METRIC", "LENGTH", 3), t(U.to_value, "METRIC", "LENGTH", "2 bananas")
""",
}
