"""Isometric 3D city renderer (pure Pillow) — the 'Real View' of LIFEVERSE.
Draws the actual simulation state as a 3D-looking city: shaded buildings with
windows (lit at night), asphalt avenues, moving vehicles, trees, citizens,
day/night sky. Used by the demo film; the same view concept drives the Godot client."""
from __future__ import annotations
import math, random
from PIL import Image, ImageDraw, ImageFont

W, H = 1280, 720
STREETS = (50, 150, 250, 350, 450)
KIND_RGB = {"house": (176, 132, 84), "apartment": (188, 158, 104), "hospital": (216, 92, 92),
            "school": (86, 148, 214), "office": (128, 132, 226), "market": (222, 168, 62),
            "cafe": (216, 130, 178), "factory": (148, 148, 152), "cityhall": (208, 208, 212),
            "park": (52, 138, 66)}
STATE_RGB = {"sleep": (120, 140, 190), "work": (255, 178, 66), "eat": (255, 128, 128),
             "social": (128, 226, 146), "leisure": (128, 226, 146), "school": (128, 204, 255),
             "hospital": (255, 96, 96), "rest": (198, 198, 198), "idle": (230, 230, 230)}

def _font(sz, bold=False):
    p = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(p, sz)

def _shade(rgb, f):
    return tuple(max(0, min(255, int(c * f))) for c in rgb)

class IsoView:
    def __init__(self):
        self.cx = 565.0
        self.cy = 78.0
        self.s = 1.0

    def proj(self, x, y, z=0.0):
        return (self.cx + (x - y) * 0.866 * self.s,
                self.cy + (x + y) * 0.5 * self.s - z * 2.0 * self.s)

    def frame(self, world, t_frac: float = 0.0, focus=None, zoom: float = 1.0) -> Image.Image:
        hour = world.hour
        day_f = 1.0 if 7 <= hour < 17 else 0.55 if hour in (6, 17, 18) else 0.0  # daylight factor
        night = day_f == 0.0
        # camera: wide city view, or a street-level close-up when focus+zoom are given
        if focus:
            self.s = zoom
            fx, fy = focus
            self.cx = W / 2 - (fx - fy) * 0.866 * self.s
            self.cy = 330 - (fx + fy) * 0.5 * self.s
        else:
            self.cx = 565 + 26 * math.sin(t_frac * math.pi * 2)
            self.s = 1.0 + 0.07 * t_frac
        sky = (10, 14, 30) if night else (86, 138, 190) if day_f == 1 else (208, 152, 106)
        img = Image.new("RGB", (W, H), sky)
        d = ImageDraw.Draw(img, "RGBA")
        # sun / moon
        sx, sy = 1120, 84
        if night:
            d.ellipse([sx-20, sy-20, sx+20, sy+20], fill=(226, 232, 244))
            d.ellipse([sx-32, sy-26, sx+2, sy+8], fill=sky)
        else:
            d.ellipse([sx-24, sy-24, sx+24, sy+24], fill=(255, 214, 92))
        self._season = world.season
        season_grass = {"spring": (34, 88, 46), "summer": (30, 74, 40),
                        "autumn": (110, 88, 48), "winter": (228, 236, 244)}
        grass = season_grass.get(world.season, (30, 74, 40)) if not night else (13, 30, 26)
        if night and world.season == "winter": grass = (90, 100, 118)
        ground = [self.proj(0, 0), self.proj(500, 0), self.proj(500, 500), self.proj(0, 500)]
        d.polygon(ground, fill=grass)
        # roads (close-ups get sidewalks, like real streets in the gameplay videos)
        asphalt = (40, 40, 48) if not night else (26, 26, 34)
        close = self.s > 1.5
        for st in STREETS:
            if close:
                walk = (168, 168, 172) if not night else (70, 70, 80)
                d.polygon([self.proj(st-8, 0), self.proj(st+8, 0), self.proj(st+8, 500), self.proj(st-8, 500)], fill=walk)
                d.polygon([self.proj(0, st-8), self.proj(500, st-8), self.proj(500, st+8), self.proj(0, st+8)], fill=walk)
            d.polygon([self.proj(st-5, 0), self.proj(st+5, 0), self.proj(st+5, 500), self.proj(st-5, 500)], fill=asphalt)
            d.polygon([self.proj(0, st-5), self.proj(500, st-5), self.proj(500, st+5), self.proj(0, st+5)], fill=asphalt)
            for dash in range(8, 500, 26):
                a = self.proj(st, dash); b = self.proj(st, dash + 11)
                d.line([a, b], fill=(238, 208, 108), width=2)
                a = self.proj(dash, st); b = self.proj(dash + 11, st)
                d.line([a, b], fill=(238, 208, 108), width=2)
        # drawables sorted back-to-front
        items = []
        for b in world.buildings.values(): items.append((b.x + b.y, "b", b))
        for v in world.vehicles.values():
            if v.active: items.append((v.x + v.y + 0.5, "v", v))
            elif close: items.append((v.x + v.y + 0.4, "p", v))  # parked cars line the streets
        for c in world.citizens.values(): items.append((c.x + c.y + 1.0, "c", c))
        items.sort(key=lambda t: t[0])
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for _, kind, o in items:
            if kind == "b": self._building(d, o, day_f, night)
            elif kind == "v": self._vehicle(d, gd, o, night)
            elif kind == "p": self._vehicle(d, gd, o, night, parked=True)
            else: self._citizen(d, o)
        if close:  # traffic lights at the intersections, cycling with time
            for sx in STREETS:
                for sy in STREETS:
                    lx, ly = self.proj(sx + 8, sy + 8)
                    if -20 < lx < W + 20 and -20 < ly < H + 20:
                        green_ns = (world.tick // 3) % 2 == 0
                        d.rectangle([lx-2, ly-13, lx+2, ly], fill=(30, 30, 34))
                        d.ellipse([lx-3, ly-16, lx+3, ly-10], fill=(64, 230, 110) if green_ns else (238, 70, 60))
        if night:
            img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
            d = ImageDraw.Draw(img, "RGBA")
        # weather: rain streaks / snow fall, seeded by tick so it animates frame to frame
        if world.weather in ("rainy", "storm"):
            wrng = random.Random(world.tick * 13 + int(t_frac * 10))
            for _ in range(150 if world.weather == "rainy" else 240):
                rx, ry = wrng.uniform(0, W), wrng.uniform(0, H)
                d.line([rx, ry, rx - 5, ry + 13], fill=(170, 200, 240, 130), width=1)
        if world.season == "winter" and world.weather != "storm":
            wrng = random.Random(world.tick * 7 + int(t_frac * 10))
            for _ in range(90):
                rx, ry = wrng.uniform(0, W), wrng.uniform(0, H)
                d.ellipse([rx, ry, rx + 3, ry + 3], fill=(255, 255, 255, 170))
        self._hud(d, world, night)
        return img

    def _building(self, d, b, day_f, night):
        if b.kind == "park":
            x0, y0 = self.proj(b.x - 24, b.y - 24); x1, y1 = self.proj(b.x + 24, b.y - 24)
            x2, y2 = self.proj(b.x + 24, b.y + 24); x3, y3 = self.proj(b.x - 24, b.y + 24)
            d.polygon([(x0, y0), (x1, y1), (x2, y2), (x3, y3)], fill=(38, 108, 52) if not night else (18, 52, 30))
            rng = random.Random(7)
            pts = sorted([(b.x + rng.uniform(-20, 20), b.y + rng.uniform(-20, 20)) for _ in range(16)], key=lambda p: p[0] + p[1])
            for tx, ty in pts:
                gx, gy = self.proj(tx, ty)
                d.line([gx, gy, gx, gy - 7], fill=(96, 70, 44), width=2)
                d.ellipse([gx-6, gy-16, gx+6, gy-4], fill=(44, 128, 58) if not night else (22, 66, 32))
            return
        h = max(5.0, float(getattr(b, "height", 8) or 8))
        fp = min(13.0, 6.5 + h * 0.09)
        base = KIND_RGB.get(b.kind, (190, 190, 190))
        dim = 0.45 + 0.55 * max(day_f, 0.25)
        top = _shade(base, 1.18 * dim); left = _shade(base, 0.88 * dim); right = _shade(base, 0.6 * dim)
        if getattr(self, "_season", "") == "winter":
            top = tuple(int(tc * 0.35 + 235 * 0.65) for tc in top)  # snow-covered roofs
        c00 = self.proj(b.x - fp, b.y - fp); c10 = self.proj(b.x + fp, b.y - fp)
        c11 = self.proj(b.x + fp, b.y + fp); c01 = self.proj(b.x - fp, b.y + fp)
        t00 = self.proj(b.x - fp, b.y - fp, h); t10 = self.proj(b.x + fp, b.y - fp, h)
        t11 = self.proj(b.x + fp, b.y + fp, h); t01 = self.proj(b.x - fp, b.y + fp, h)
        d.polygon([c01, c11, t11, t01], fill=left)    # south-west face (toward +y)
        d.polygon([c10, c11, t11, t10], fill=right)   # south-east face (toward +x)
        d.polygon([t00, t10, t11, t01], fill=top)
        if self.s > 1.5 and b.kind in ("market", "cafe", "hospital", "school", "office", "factory"):
            tcx = (t00[0] + t11[0]) / 2; tcy = (t00[1] + t11[1]) / 2
            d.text((tcx, tcy - 16), b.kind.upper(), font=_font(12, True), fill=(255, 255, 255), anchor="mm",
                   stroke_width=2, stroke_fill=(20, 20, 26))
        # windows on the two visible faces
        rng = random.Random(b.id * 31 + 5)
        rows = max(1, int(h / 7)); cols = max(2, int(fp / 3.4))
        for face, (ca, cb) in enumerate(((c01, c11), (c10, c11))):
            for r in range(rows):
                for col in range(cols):
                    if rng.random() < 0.22: continue
                    u = (col + 0.5) / cols; vfrac = (r + 0.5) / rows
                    gx = ca[0] + (cb[0] - ca[0]) * u
                    gy = ca[1] + (cb[1] - ca[1]) * u - vfrac * h * 2.0 * self.s
                    lit = rng.random() < 0.5
                    if night:
                        wc = (255, 196, 92) if lit else (38, 46, 66)
                    else:
                        wc = (168, 198, 226) if lit else (92, 108, 134)
                    d.rectangle([gx-1.6, gy-2.2, gx+1.6, gy+2.2], fill=wc)

    def _vehicle(self, d, gd, v, night, parked=False):
        col = tuple(int(v.color[i:i+2], 16) for i in (1, 3, 5))
        L = 10.0 if v.kind in ("bus", "truck") else 6.5
        Wd = 3.4
        ox, oy = (0, 8) if parked and v.axis == "h" else (8, 0) if parked else (0, 0)
        vx, vy = v.x + ox, v.y + oy
        if v.axis == "h":
            corners = [(vx - L/2, vy - Wd/2), (vx + L/2, vy - Wd/2), (vx + L/2, vy + Wd/2), (vx - L/2, vy + Wd/2)]
            front = self.proj(vx + v.direction * L/2, vy)
        else:
            corners = [(vx - Wd/2, vy - L/2), (vx + Wd/2, vy - L/2), (vx + Wd/2, vy + L/2), (vx - Wd/2, vy + L/2)]
            front = self.proj(vx, vy + v.direction * L/2)
        if parked: night = False
        pts = [self.proj(x, y) for x, y in corners]
        tpts = [self.proj(x, y, 2.2) for x, y in corners]
        d.polygon([pts[3], pts[2], tpts[2], tpts[3]], fill=_shade(col, 0.75))
        d.polygon([pts[1], pts[2], tpts[2], tpts[1]], fill=_shade(col, 0.55))
        d.polygon(tpts, fill=_shade(col, 1.05))
        if night:
            gd.ellipse([front[0]-9, front[1]-5, front[0]+9, front[1]+5], fill=(255, 226, 150, 110))

    def _citizen(self, d, c):
        x, y = self.proj(c.x, c.y)
        k = min(2.1, max(1.0, self.s * 0.95))  # people grow in street-level close-ups
        col = (255, 222, 60) if c.is_player else STATE_RGB.get(c.state, (220, 220, 220))
        d.ellipse([x-3*k, y-1, x+3*k, y+1.6*k], fill=(0, 0, 0, 70))
        d.line([x, y, x, y-5*k], fill=col, width=max(2, int(2*k)))
        d.ellipse([x-1.7*k, y-8.4*k, x+1.7*k, y-5*k], fill=(238, 200, 160))
        if c.is_player:
            d.ellipse([x-6*k, y-11*k, x+6*k, y+3*k], outline=(255, 222, 60), width=2)

    def _hud(self, d, world, night):
        panel = (8, 12, 24, 205)
        d.rounded_rectangle([18, 16, 470, 118], radius=12, fill=panel)
        d.text((36, 28), "LIFEVERSE — REAL VIEW", font=_font(24, True), fill=(255, 222, 60))
        d.text((36, 62), f"Nova Town · Day {world.day} · {world.hour:02d}:00 · {world.season} · {world.weather}",
               font=_font(19), fill=(225, 232, 246))
        d.text((36, 88), "Not a game — a living world.", font=_font(16), fill=(160, 178, 205))
        counts = {}
        for c in world.citizens.values(): counts[c.state] = counts.get(c.state, 0) + 1
        top = sorted(counts.items(), key=lambda kv: -kv[1])[:3]
        summ = world.to_summary()
        txt = " · ".join(f"{k} {v}" for k, v in top)
        d.rounded_rectangle([18, H-76, 780, H-14], radius=12, fill=panel)
        d.text((36, H-64), f"{txt}   |   happiness {summ['avg_happiness']}   |   vehicles {summ.get('vehicles_on_road', 0)}",
               font=_font(18), fill=(205, 240, 210))
        ev = world.events[-1] if world.events else ""
        d.text((36, H-38), ev[:88], font=_font(14), fill=(160, 178, 205))
        d.text((W-16, H-24), "LIFEVERSE — by Louris", font=_font(17, True), fill=(200, 210, 230), anchor="ra")
