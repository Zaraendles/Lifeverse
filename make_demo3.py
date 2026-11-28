"""LIFEVERSE v0.3 demo film — the REAL simulation in isometric 3D 'Real View'.
Run: python3 make_demo3.py  -> frames + music (encode with ffmpeg, see README)."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image, ImageDraw
from lifeverse import worldgen
from lifeverse.engine import Engine
from lifeverse.isoview import IsoView, _font
from make_demo import make_music

OUT = os.path.join(os.path.dirname(__file__), "demo3_frames")
os.makedirs(OUT, exist_ok=True)
W, H = 1280, 720

def card(title, sub):
    img = Image.new("RGB", (W, H), (10, 14, 26))
    d = ImageDraw.Draw(img)
    d.text((W//2, 268), title, font=_font(62, True), fill=(255, 222, 60), anchor="mm")
    for i, line in enumerate(sub.split("\n")):
        d.text((W//2, 350 + i*38), line, font=_font(27), fill=(220, 228, 245), anchor="mm")
    d.text((W-16, H-14), "LIFEVERSE — by Louris", font=_font(18, True), fill=(130, 145, 175), anchor="ra")
    return img

def main():
    frames = []
    for t, s in [("LIFEVERSE", "Where Virtual Life Never Stops"),
                 ("REAL VIEW — v0.4", "Modelled on Cities: Skylines II's citizen simulation.\nFull lifepath: birth - school - job - marriage - retirement - death.\nCompressed time: 1 day = 1 month. This film covers ONE YEAR.")]:
        frames += [card(t, s)] * 6
    world = worldgen.generate()
    eng = Engine(world)
    view = IsoView()
    total = 144  # 12 days = 1 full year: all four seasons pass
    for i in range(total):
        eng.run(2)
        frames.append(view.frame(world, i / total))
    frames += [card("The world keeps living.", "Births, graduations, marriages, retirements — life goes on.\nPython + SQLite + FastAPI + Godot 4 — free & open source")] * 9
    for i, f in enumerate(frames):
        f.save(os.path.join(OUT, f"f{i:04d}.png"))
    make_music(os.path.join(os.path.dirname(__file__), "demo3_music.wav"), len(frames) / 3.0)
    print(f"frames={len(frames)} seconds={len(frames)/3.0:.1f}")

if __name__ == "__main__":
    main()
