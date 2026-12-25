#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""What the gate has to run for a change. Writes to out/gate:

  packages   the folders of the packages to test, without those that have no test: a batch of only
             those makes `blood test` end with an error
  entries    the programs to build

usage: .github/affected.py [BASE]

Without BASE, or when something changed that everything rests on, that is all of them. Otherwise it
is the packages with a changed file and those that depend on one, directly or not. Run it after
tools/wire/wire, which says what pkg/wired depends on.
"""
import glob
import json
import os
import re
import subprocess
import sys

EVERYTHING = re.compile(r"package\.lock|workspace\.blood|\.github/(affected\.py|setup-ui\.sh|workflows/gate\.yml)|tools/wire/.*")

folders, uses, entries = {}, {}, {}
for path in glob.glob("app/package.blood") + glob.glob("pkg/*/package.blood") + glob.glob("tools/*/package.blood"):
    text = re.sub(r"//[^\n]*", "", open(path).read())
    folder = os.path.dirname(path)
    name = re.search(r'\bname: *"([^"]+)"', text).group(1)
    folders[folder] = name
    uses[name] = set(re.findall(r'Dep \{ *name: *"([^"]+)"', text))
    entries[name] = set(re.findall(r'\bentry: *"([^"]+)"', text))
for path in subprocess.run(["git", "ls-files", "parity.json", "**/parity.json"], check=True, capture_output=True, text=True).stdout.split():
    checks = json.load(open(path))
    for port in [checks.get("port")] + [c.get("port") for c in checks.get("checks", [])]:
        if port and port.get("entry"):
            # The program can belong to another package than the checks.
            entry = port["entry"]
            owner = max((n for n in uses if entry.startswith(n + ".")), key=len)
            entries[owner].add(entry)

hit = set(uses)
if len(sys.argv) > 1:
    changed = subprocess.run(["git", "diff", "--name-only", sys.argv[1], "HEAD"], check=True, capture_output=True, text=True).stdout.split("\n")
    if not any(EVERYTHING.fullmatch(f) for f in changed):
        hit = {name for folder, name in folders.items() if any(f.startswith(folder + "/") and not f.endswith(".md") for f in changed)}
        while more := {n for n in uses if n not in hit and uses[n] & hit}:
            hit |= more

TEST = re.compile(r'^\s*(?:@.*\s)?test "', re.M)
tested = {f for f in folders if any(TEST.search(open(p, encoding="utf-8").read()) for p in glob.glob(f + "/**/*.blood", recursive=True))}

os.makedirs("out/gate", exist_ok=True)
for name, lines in ("packages", [f for f, n in folders.items() if n in hit and f in tested]), ("entries", [e for n in hit for e in entries[n]]):
    with open("out/gate/" + name, "w") as f:
        f.writelines(line + "\n" for line in sorted(lines))
    print(len(lines), name + ":", " ".join(sorted(lines)))
