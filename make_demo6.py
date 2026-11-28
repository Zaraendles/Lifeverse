"""LIFEVERSE v0.6 film — 'GTA View'. TRUE perspective, street level: the camera
drives down the x=150 avenue, turns east onto y=150 and cruises through the
downtown canyon while afternoon fades to sunset and night — lit windows,
streetlights, headlights, shop signs, people on the sidewalks.

This is a Python preview render (lifeverse/streetview.py) of the viewpoint;
the playable street-level 3D is the Godot client (Walk / Drive / Fly modes).
Run: python3 make_demo6.py, then encode:
  ffmpeg -framerate 6 -i demo6_frames/f%04d.png -i demo6_music.wav \
         -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest lifeverse-demo.mp4
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from lifeverse import worldgen
from lifeverse.engine import Engine
from lifeverse.streetview import StreetView
from make_demo import make_music
from make_demo3 import card

OUT = os.path.join(os.path.dirname(__file__), "demo6_frames")
os.makedirs(OUT, exist_ok=True)

FPS = 6
STREET_FRAMES = 276            # 46 s of driving
START_HOUR, END_HOUR = 15, 23  # afternoon -> night over the drive


def _bezier(p0, p1, p2, t):
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def camera_path(i, n):
    """(x, y, yaw_deg) for street frame i of n. Route: north up the x=150
    avenue (right lane x=153), a smooth right turn at the y=150 crossing,
    then east along y=150 (right lane y=153) through downtown."""
    leg1, turn, leg2 = 0.44, 0.11, 0.45
    t = i / max(1, n - 1)
    sway = 1.6 * math.sin(i * 0.045)
    if t < leg1:
        u = t / leg1
        return 153.0, 462.0 - 300.0 * u, 0.0 + sway
    if t < leg1 + turn:
        u = (t - leg1) / turn
        u = u * u * (3 - 2 * u)  # smoothstep through the corner
        x, y = _bezier((153.0, 162.0), (162.0, 162.0), (162.0, 153.0), u)
        return x, y, 90.0 * u + sway * (1 - u)
    u = (t - leg1 - turn) / leg2
    return 162.0 + 266.0 * u, 153.0, 90.0 + sway


def main():
    frames = []
    for t, s in [("LIFEVERSE", "Where Virtual Life Never Stops"),
                 ("GTA VIEW — v0.6", "Street level. Eye level. Inside the city.\nDrive the avenue as day turns to night.\nPlayable in the Godot client: Walk / Drive / Fly.")]:
        frames += [card(t, s)] * 15

    world = worldgen.generate()
    eng = Engine(world)
    eng.run(START_HOUR - world.hour)          # fast-forward to 15:00
    view = StreetView()
    ticks_per_frame = (END_HOUR - START_HOUR) / STREET_FRAMES
    tick_acc = 0.0
    for i in range(STREET_FRAMES):
        tick_acc += ticks_per_frame
        while tick_acc >= 1.0:
            eng.run(1)                        # one in-game hour passes
            tick_acc -= 1.0
        eng.step_vehicles(2)                  # smooth traffic between hour ticks
        x, y, yaw = camera_path(i, STREET_FRAMES)
        hour_f = START_HOUR + (END_HOUR - START_HOUR) * (i / STREET_FRAMES)
        view.set_camera(x, y, yaw, hour_f=hour_f, bob=0.045 * math.sin(i * 0.85))
        frames.append(view.frame(world))

    frames += [card("The world keeps living.",
                    "100+ citizens living full lives — birth to death.\nPython + SQLite + FastAPI + Godot 4 — free & open source")] * 21
    for i, f in enumerate(frames):
        f.save(os.path.join(OUT, f"f{i:04d}.png"))
    make_music(os.path.join(os.path.dirname(__file__), "demo6_music.wav"), len(frames) / FPS)
    print(f"frames={len(frames)} seconds={len(frames) / FPS:.1f}")


if __name__ == "__main__":
    main()
