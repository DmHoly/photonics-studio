"""Scenes of the README demo GIF. Add a dict to SCENES to add a scene; then run `python docs/media/make_media.py`.

Scene kinds
  {"goto": "pwe" | "rcwa", "hold": n}          open an app page
  {"preset": id, "hold": n}                     select a preset from presets.json (n frames)
  {"sweep": ("radius", [values]), "hold": n}    drive a slider through values (1 frame each)
  {"click": [(fx, fy), ...]}                    click the band diagram at fractions of its box
  {"tab": "convergence" | "gapmap" | "zone" | "bands", "wait": ms}
  {"pols": "TE" | "TM" | "both"}
"""
SCENES = [
    {"preset": "gan-pillars-square", "hold": 3},
    {"click": [(0.35, 0.62), (0.62, 0.45)]},
    {"sweep": ("radius", [0.1, 0.15, 0.2, 0.25, 0.3, 0.35]), "hold": 1},
    {"preset": "gan-holes-triangular", "hold": 3},
    {"click": [(0.5, 0.55)]},
    {"tab": "gapmap", "wait": 3500},
    {"tab": "zone", "wait": 4500},
    {"tab": "convergence", "wait": 3500},
    {"tab": "bands", "wait": 800},
    {"preset": "si-holes-triangular", "hold": 3},
    {"goto": "rcwa", "hold": 3},
    {"preset": "gan-grating-slab", "hold": 3},
    {"click": [(0.42, 0.5), (0.7, 0.4)], "target": ".rc svg.chart"},
    {"preset": "bragg-mirror", "hold": 3},
    {"preset": "sin-grating-silica", "hold": 3},
    {"goto": "nanopillars", "hold": 3},
    {"preset": "gan-pillars-hex", "hold": 3},
    {"preset": "gan-membrane-holes", "hold": 3},
    {"click": [(0.3, 0.5)], "target": ".np svg.chart"},
    {"goto": "pwe3d", "hold": 4},
    {"goto": "pwe", "hold": 2},
]
SIZE = (1100, 800)       # output frame size
FRAME_MS = 900
