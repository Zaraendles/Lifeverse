"""LIFEVERSE demo video renderer: runs the REAL simulation and films it.
Frames = live simulation state (citizen positions/states/stats), drawn with Pillow,
encoded with FFmpeg + a soft synth music bed (stdlib wave). Watermark included."""
import math, os, sys, wave, struct
sys.path.insert(0, os.path.dirname(__file__))
from PIL import Image, ImageDraw, ImageFont
from lifeverse import worldgen
from lifeverse.engine import Engine

W, H = 1280, 720
MAP = 660            # map is MAP x MAP px at left
OX, OY = 30, 30
OUT = os.path.join(os.path.dirname(__file__), "demo_frames")
os.makedirs(OUT, exist_ok=True)

def font(sz, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz)

KIND_COLOR = {"house": (160,120,70), "apartment": (180,150,95), "hospital": (224,82,82),
              "school": (74,144,217), "office": (122,122,240), "market": (224,165,46),
              "cafe": (224,122,176), "factory": (140,140,140), "cityhall": (205,205,205), "park": (63,158,77)}
STATE_COLOR = {"sleep": (110,130,180), "work": (255,176,58), "eat": (255,120,120),
               "social": (122,224,138), "leisure": (122,224,138), "school": (120,200,255),
               "hospital": (255,90,90), "rest": (190,190,190), "travel": (230,230,230)}

INTRO = [
    ("LIFEVERSE", "Where Virtual Life Never Stops"),
    ("Not a game. A living world.", "No levels. No scores. No winning.\nJust a real city, living its own life."),
    ("100 citizens. 35 vehicles. One city.", "People wake, work, eat, remember.\nCars and buses crowd the avenues."),
]

def base_frame(title, sub, day=False):
    img = Image.new("RGB", (W, H), (13, 18, 32))
    d = ImageDraw.Draw(img)
    d.text((W//2, 270), title, font=font(64, True), fill=(255, 223, 58), anchor="mm")
    for i, line in enumerate(sub.split("\n")):
        d.text((W//2, 350 + i*38), line, font=font(28), fill=(220, 228, 245), anchor="mm")
    d.text((W-16, H-14), "LIFEVERSE — by Louris", font=font(18, True), fill=(130, 145, 175), anchor="ra")
    return img

def sim_frame(world):
    night = not world.is_day
    img = Image.new("RGB", (W, H), (13, 18, 32))
    d = ImageDraw.Draw(img)
    # map background: day grass / night dark blue
    bg = (26, 46, 30) if not night else (13, 20, 42)
    d.rectangle([OX, OY, OX+MAP, OY+MAP], fill=bg)
    s = MAP / 500.0
    # roads: asphalt strips + dashed centre lines on the street grid
    for st in (50, 150, 250, 350, 450):
        p = st * s
        d.rectangle([OX+p-9, OY, OX+p+9, OY+MAP], fill=(38, 38, 46))
        d.rectangle([OX, OY+p-9, OX+MAP, OY+p+9], fill=(38, 38, 46))
        for dash in range(6, 500, 26):
            q = dash * s
            d.line([OX+p, OY+q, OX+p, OY+q+11], fill=(240, 210, 110), width=2)
            d.line([OX+q, OY+p, OX+q+11, OY+p], fill=(240, 210, 110), width=2)
    # buildings: footprint grows with height (downtown towers look big)
    for b in world.buildings.values():
        x, y = OX + b.x*s, OY + b.y*s
        if b.kind == "park":
            d.rectangle([x-30, y-30, x+30, y+30], fill=(34, 92, 44))
            import random as _r
            trng = _r.Random(7)
            for _ in range(16):
                tx, ty = x + trng.uniform(-26, 26), y + trng.uniform(-26, 26)
                d.ellipse([tx-4, ty-4, tx+4, ty+4], fill=(46, 140, 60))
            continue
        sz = max(8, min(20, (getattr(b, "height", 8) or 8) * 0.55))
        col = KIND_COLOR.get(b.kind, (200, 200, 200))
        d.rectangle([x-sz, y-sz, x+sz, y+sz], fill=col, outline=(20, 20, 26))
        d.rectangle([x-sz, y-sz, x+sz, y-sz+3], fill=(255, 255, 255))  # rooftop edge light
    # vehicles on the roads
    for v in world.vehicles.values():
        x, y = OX + v.x*s, OY + v.y*s
        col = tuple(int(v.color[i:i+2], 16) for i in (1, 3, 5))
        L = 11 if v.kind in ("bus", "truck") else 8
        if v.axis == "h": d.rectangle([x-L, y-3, x+L, y+3], fill=col, outline=(15, 15, 18))
        else: d.rectangle([x-3, y-L, x+3, y+L], fill=col, outline=(15, 15, 18))
    # citizens
    for c in world.citizens.values():
        x, y = OX + c.x*s, OY + c.y*s
        if c.is_player:
            d.ellipse([x-8, y-8, x+8, y+8], fill=(255, 223, 58), outline=(255,255,255), width=2)
        else:
            col = STATE_COLOR.get(c.state, (200,200,200))
            d.ellipse([x-4, y-4, x+4, y+4], fill=col)
    # side panel
    px = OX + MAP + 36
    summ = world.to_summary()
    d.text((px, 36), "LIFEVERSE — LIVE SIMULATION", font=font(25, True), fill=(255, 223, 58))
    d.text((px, 82), f"Nova Town — Day {world.day}", font=font(30, True), fill=(255,255,255))
    d.text((px, 122), f"{world.hour:02d}:00   {world.season}   {world.weather}   {'DAY' if not night else 'NIGHT'}",
           font=font(23), fill=(170, 195, 235))
    counts = {}
    for c in world.citizens.values(): counts[c.state] = counts.get(c.state, 0) + 1
    y = 176
    d.text((px, y), "Citizens right now:", font=font(22, True), fill=(220,228,245)); y += 34
    label = {"sleep":"sleeping","work":"working","eat":"eating","social":"socialising","leisure":"relaxing",
             "school":"at school","hospital":"at hospital","rest":"resting at home"}
    for st, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        col = STATE_COLOR.get(st, (200,200,200))
        d.ellipse([px+2, y+5, px+14, y+17], fill=col)
        d.text((px+24, y), f"{label.get(st, st)}: {n}", font=font(21), fill=(220,228,245)); y += 30
    y += 8
    d.text((px, y), f"Avg happiness: {summ['avg_happiness']}", font=font(21), fill=(170,235,180)); y += 30
    d.text((px, y), f"Avg money: ${summ['avg_money']}", font=font(21), fill=(170,235,180)); y += 30
    d.text((px, y), f"Business cash: ${summ['total_business_cash']}", font=font(21), fill=(170,235,180)); y += 30
    d.text((px, y), f"Vehicles on road: {summ.get('vehicles_on_road', 0)}", font=font(21), fill=(170,235,180)); y += 44
    d.text((px, y), "Latest events:", font=font(22, True), fill=(220,228,245)); y += 32
    for e in world.events[-4:]:
        txt = e if len(e) <= 46 else e[:43] + "..."
        d.text((px, y), txt, font=font(16), fill=(165, 178, 205)); y += 24
    # sun / moon
    d.text((OX+MAP-14, OY+8), "MOON" if night else "SUN", font=font(18, True),
           fill=(170,195,235) if night else (255,210,80), anchor="ra")
    d.text((W-16, H-14), "LIFEVERSE — by Louris", font=font(18, True), fill=(130, 145, 175), anchor="ra")
    return img

def make_music(path, seconds):
    """Soft ambient chord pad, pure stdlib."""
    sr = 22050
    chords = [(261.6, 329.6, 392.0), (220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 392.0)]
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        total = int(sr * seconds)
        for i in range(total):
            t = i / sr
            chord = chords[int(t // 4) % len(chords)]
            env = min(1.0, t / 1.5, (seconds - t) / 2.0)
            v = sum(math.sin(2 * math.pi * f * t) for f in chord) / len(chord)
            v += 0.3 * math.sin(2 * math.pi * chord[0] / 2 * t)
            sample = int(9000 * env * v)
            wf.writeframes(struct.pack("<h", max(-32767, min(32767, sample))))

def main():
    frames = []
    for title, sub in INTRO:
        img = base_frame(title, sub)
        frames += [img] * 6          # 2s each at 3fps
    world = worldgen.generate()
    eng = Engine(world)
    for day in range(2):             # film 2 in-game days; 2 frames/hour so traffic flows
        for _ in range(24):
            eng.tick()
            frames.append(sim_frame(world))
            eng.step_vehicles(6)     # extra traffic movement between hour frames
            frames.append(sim_frame(world))
    outro = base_frame("The world keeps living.", "100 citizens - jobs, families, economy, memories.\nBuilt with Python + SQLite + FastAPI + Godot 4.\nRun it yourself: python -m lifeverse.cli run")
    frames += [outro] * 9
    for i, f in enumerate(frames):
        f.save(os.path.join(OUT, f"f{i:04d}.png"))
    seconds = len(frames) / 3.0
    make_music(os.path.join(os.path.dirname(__file__), "demo_music.wav"), seconds)
    print(f"frames={len(frames)} seconds={seconds:.1f}")

if __name__ == "__main__":
    main()
