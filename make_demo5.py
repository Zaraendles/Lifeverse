"""LIFEVERSE demo v2 cut — opens ON the street, not on title cards.
First seconds: downtown rush-hour close-up with a camera push-in.
Run: python3 make_demo5.py, then ffmpeg at 3fps with demo5_music.wav."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lifeverse import worldgen
from lifeverse.engine import Engine
from lifeverse.isoview import IsoView
from make_demo import make_music
from make_demo3 import card

OUT = os.path.join(os.path.dirname(__file__), "demo5_frames")
os.makedirs(OUT, exist_ok=True)

def main():
    frames = [card("LIFEVERSE — STREET LEVEL", "No menus. No scores. Just a city, living.")] * 3
    world = worldgen.generate()
    eng = Engine(world)
    view = IsoView()

    def close(n, focus, z0, z1, step=1):
        for i in range(n):
            eng.run(step)
            frames.append(view.frame(world, i / max(1, n), focus=focus, zoom=z0 + (z1 - z0) * i / max(1, n - 1)))

    def wide(n, step=1):
        for i in range(n):
            eng.run(step)
            frames.append(view.frame(world, i / max(1, n)))

    eng.run(1)                       # 08:00 — straight into the morning rush
    close(16, (370, 150), 2.0, 2.7)  # downtown push-in
    close(14, (250, 250), 2.6, 2.2)  # market square
    wide(12)                         # pull back: the whole living city
    close(10, (120, 380), 2.2, 2.6)  # quiet neighbourhood streets
    wide(16, 12)                     # seasons fly by
    frames += [card("LIFEVERSE", "A living world — not a game.\ngithub.com/Zaraendles/Lifeverse")] * 6
    for i, f in enumerate(frames):
        f.save(os.path.join(OUT, f"f{i:04d}.png"))
    make_music(os.path.join(os.path.dirname(__file__), "demo5_music.wav"), len(frames) / 3.0)
    print(f"frames={len(frames)} seconds={len(frames)/3.0:.1f}")

if __name__ == "__main__":
    main()
