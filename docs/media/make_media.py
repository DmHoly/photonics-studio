"""Capture README screenshots and the demo GIF from a running app.

    ukernel run --config soft.toml --port 8765 &
    python docs/media/make_media.py
"""
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).parent))
from scenes import FRAME_MS, SCENES, SIZE  # noqa: E402

BASE = "http://127.0.0.1:8765/#"
URL = BASE + "pwe"
OUT = Path(__file__).parent
frames: list[Image.Image] = []


def grab(pg):
    img = Image.open(BytesIO(pg.screenshot(clip={"x": 255, "y": 60, "width": 1425, "height": 1000}))).convert("RGB")
    frames.append(img.resize(SIZE, Image.LANCZOS))


with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1680, "height": 1060})
    pg.goto(URL); pg.wait_for_timeout(2500)
    for sc in SCENES:
        if "goto" in sc:
            pg.goto(BASE + sc["goto"]); pg.reload(); pg.wait_for_timeout(2500)
            for _ in range(sc.get("hold", 1)): grab(pg)
        elif "preset" in sc:
            pg.select_option("select >> nth=0", value=sc["preset"]); pg.wait_for_timeout(1800)
            for _ in range(sc.get("hold", 2)): grab(pg)
        elif "sweep" in sc:
            key, vals = sc["sweep"]
            for v in vals:
                pg.evaluate("""([v]) => { const l = [...document.querySelectorAll('.pwe label.field')].find(x => x.textContent.startsWith('Radius')); const r = l.querySelector('input[type=range]'); r.value = v; r.dispatchEvent(new Event('input', {bubbles: true})); }""", [v])
                pg.wait_for_timeout(1100)
                for _ in range(sc.get("hold", 1)): grab(pg)
        elif "click" in sc:
            box = pg.locator(sc.get("target", "svg.pwe-band")).first.bounding_box()
            for fx, fy in sc["click"]:
                pg.mouse.click(box["x"] + fx * box["width"], box["y"] + fy * box["height"]); pg.wait_for_timeout(1200); grab(pg)
        elif "tab" in sc:
            pg.click(f"button[data-key={sc['tab']}]"); pg.wait_for_timeout(sc.get("wait", 2000)); grab(pg)
        elif "pols" in sc:
            pg.click(f".pwe .seg button[data-v={sc['pols']}]"); pg.wait_for_timeout(800); grab(pg)
    # still screenshots
    pg.goto(URL); pg.wait_for_timeout(2500)
    pg.select_option("select >> nth=0", value="gan-holes-triangular"); pg.wait_for_timeout(2000)
    pg.screenshot(path=str(OUT / "screenshot-bands.png"), clip={"x": 255, "y": 60, "width": 1425, "height": 1000})
    pg.click("button[data-key=zone]"); pg.wait_for_timeout(4500)
    pg.screenshot(path=str(OUT / "screenshot-gaps.png"), clip={"x": 255, "y": 60, "width": 1425, "height": 1000})
    pg.goto(BASE + "rcwa"); pg.reload(); pg.wait_for_timeout(2500)
    pg.select_option("select >> nth=0", value="gan-grating-slab"); pg.wait_for_timeout(2500)
    box = pg.locator(".rc svg.chart").first.bounding_box()
    pg.mouse.click(box["x"] + 0.42 * box["width"], box["y"] + 0.5 * box["height"]); pg.wait_for_timeout(2500)
    pg.screenshot(path=str(OUT / "screenshot-rcwa.png"), clip={"x": 255, "y": 60, "width": 1425, "height": 1000})
    pg.goto(BASE + "nanopillars"); pg.reload(); pg.wait_for_timeout(2500)
    pg.select_option("select >> nth=0", value="gan-membrane-holes"); pg.wait_for_timeout(3500)
    pg.screenshot(path=str(OUT / "screenshot-nanopillars.png"), clip={"x": 255, "y": 60, "width": 1425, "height": 1000})
    pg.goto(BASE + "pwe3d"); pg.reload(); pg.wait_for_timeout(5000)
    pg.screenshot(path=str(OUT / "screenshot-pwe3d.png"), clip={"x": 255, "y": 60, "width": 1425, "height": 1000})
    b.close()

pal = [f.quantize(colors=128, method=Image.MEDIANCUT, dither=Image.NONE) for f in frames]
pal[0].save(OUT / "demo.gif", save_all=True, append_images=pal[1:], duration=FRAME_MS, loop=0, optimize=True)
print(len(frames), "frames")
