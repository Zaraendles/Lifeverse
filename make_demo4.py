"""LIFEVERSE v0.5 film — 'Street Level'. Built by studying Cities: Skylines II
gameplay videos on YouTube: wide city shots + street-level close-ups with
sidewalks, traffic lights, parked cars and shop signs.
Run: python3 make_demo4.py, then ffmpeg at 3fps with demo4_music.wav."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lifeverse import worldgen
from lifeverse.engine import Engine
from lifeverse.isoview import IsoView
from make_demo import make_music
from make_demo3 import card

OUT = os.path.join(os.path.dirname(__file__), "demo4_frames")
os.makedirs(OUT, exist_ok=True)

def main():
    frames = []
    for t, s in [("LIFEVERSE", "Where Virtual Life Never Stops"),
                 ("STREET LEVEL — v0.5", "Built by watching Cities: Skylines II gameplay.\nWide city views + street-level close-ups:\nsidewalks, traffic lights, parked cars, shop signs, real people.")]:
        frames += [card(t, s)] * 6
    world = worldgen.generate()
    eng = Engine(world)
    view = IsoView()

    def scene(n, step, **kw):
        for i in range(n):
            eng.run(step)
            frames.append(view.frame(world, i / max(1, n), **kw))

    scene(20, 1)                                        # wide: one full day
    scene(14, 1, focus=(370, 150), zoom=2.3)            # downtown close-up
    scene(14, 1, focus=(250, 250), zoom=2.3)            # market square close-up
    scene(10, 1, focus=(120, 380), zoom=2.3)            # neighbourhood close-up
    scene(24, 12)                                       # wide: seasons fly by (a year)
    frames += [card("The world keeps living.", "100+ citizens living full lives — birth to death.\nPython + SQLite + FastAPI + Godot 4 — free & open source")] * 9
    for i, f in enumerate(frames):
        f.save(os.path.join(OUT, f"f{i:04d}.png"))
    make_music(os.path.join(os.path.dirname(__file__), "demo4_music.wav"), len(frames) / 3.0)
    print(f"frames={len(frames)} seconds={len(frames)/3.0:.1f}")

if __name__ == "__main__":
    main()
