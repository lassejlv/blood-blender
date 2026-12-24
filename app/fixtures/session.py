# SPDX-License-Identifier: GPL-3.0-or-later
"""An agent's session with the program over standard input and output, driven by the official MCP
client for Python and written down for app/session_tests.blood.

    blood build app.main -o out/blood-blender && pip install mcp==2.4.1 && python app/fixtures/session.py

Each line that went to the program is in session.jsonl after "> ", and each answer after "< ".
"""
import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "session.jsonl")
PROGRAM = os.path.join(HERE, "..", "..", "out", "blood-blender")


def relay():
    """Stands between the client and the program and writes down both sides."""
    import subprocess
    import threading
    program = subprocess.Popen([PROGRAM, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    lock = threading.Lock()
    log = open(LOG, "w")

    def copy(source, target, mark):
        for line in source:
            with lock:
                log.write(mark + line.decode())
                log.flush()
            target.write(line)
            target.flush()
        target.close()

    back = threading.Thread(target=copy, args=(program.stdout, sys.stdout.buffer, "< "))
    back.start()
    copy(sys.stdin.buffer, program.stdin, "> ")
    back.join()


async def session():
    async with stdio_client(StdioServerParameters(command=sys.executable, args=[__file__, "relay"])) as (read, write):
        async with ClientSession(read, write) as client:
            hello = await client.initialize()
            print(hello.server_info, hello.protocol_version)
            print([t.name for t in (await client.list_tools()).tools])

            async def use(name, wrong=False, **args):
                r = await client.call_tool(name, args)
                print("\n==", name, args, "\n" + r.content[0].text)
                assert bool(r.is_error) == wrong, name
                return r.content[0].text

            assert "Cube, Mesh/Cube 8 verts" in await use("scene")
            assert "primitive_uv_sphere_add" in await use("find", words="add uv sphere", limit=1)
            assert "segments: int = 32" in await use("describe", id="mesh.primitive_uv_sphere_add")
            await use("run", op="mesh.primitive_uv_sphere_add", args={"segments": 12, "ring_count": 8, "location": [0, 0, 2]})
            await use("run", label="Snowman's hat", steps=[
                {"op": "mesh.primitive_cone_add", "args": {"vertices": 8, "location": [0, 0, 3.5]}},
                {"op": "data.new", "args": {"kind": "MATERIAL", "name": "Red"}},
                {"op": "data.set", "args": {"values": {"name": "Hat", "scale": [0.5, 0.5, 1], "parent": "Sphere"}}},
                {"op": "data.set", "args": {"on": "Mesh/Cone", "values": {"materials": ["Red"]}}},
            ])
            assert "Hat" in await use("scene")
            assert '"parent": "Sphere"' in await use("read", on="Hat", paths=["parent", "scale", "location"])
            assert '"count": 9' in await use("read", on="Mesh/Cone", paths="positions", count=2)
            await use("run", op="data.new_mesh", args={"name": "Lid", "vertices": [[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], "faces": [[0, 1, 2, 3]]})
            assert "4 edges with a face on one side only" in await use("check")
            assert "undo: New Mesh" in await use("history", action="undo")
            assert "undo: Snowman's hat" in await use("history", action="undo")
            assert "Hat" not in await use("scene")
            assert "Hat" in await use("history", action="redo")
            # Mistakes say what to do, and change nothing.
            await use("run", wrong=True, op="mesh.primitive_cubes_add")
            await use("run", wrong=True, op="mesh.primitive_cube_add", args={"sizes": 3})
            await use("run", wrong=True, steps=[{"op": "mesh.primitive_plane_add"}, {"op": "data.set", "args": {"on": "Nobody", "values": {}}}])
            await use("read", wrong=True, on="Hat", paths="locatoin")
            await use("look", wrong=True, on="Nobody")
            await use("look", wrong=True, **{"from": "above"})
            assert "Plane" not in await use("scene")


if __name__ == "__main__":
    relay() if "relay" in sys.argv[1:] else asyncio.run(session())
