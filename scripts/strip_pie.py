"""Remove the language pie chart from the 3D contribution SVGs.

The private work (C#) is not visible to the generator, so the pie would only show Python.
The pie is the <g transform="translate(40, ...)"> group at the top level of each SVG.
"""
import glob
import re
import sys

for path in glob.glob("profile-3d-contrib/*.svg"):
    svg = open(path, encoding="utf-8").read()
    m = re.search(r'<g transform="translate\(40, [^"]*\)">', svg)
    if not m:
        continue
    depth, i = 0, m.start()
    for tag in re.finditer(r"<(/?)g\b[^>]*?(/?)>", svg[i:]):
        if tag.group(2):  # self-closing <g/>
            continue
        depth += -1 if tag.group(1) else 1
        if depth == 0:
            end = i + tag.end()
            break
    else:
        sys.exit(f"unbalanced <g> in {path}")
    open(path, "w", encoding="utf-8").write(svg[:i] + svg[end:])
    print(f"pie removed: {path}")

# Stable copies under new names, so no cached image with the old pie is ever shown.
import shutil
for src, dst in [("profile-night-rainbow.svg", "graph-3d-dark.svg"), ("profile-season.svg", "graph-3d-light.svg")]:
    shutil.copyfile(f"profile-3d-contrib/{src}", f"profile-3d-contrib/{dst}")
    print(f"copied {src} -> {dst}")
