"""LIFEVERSE street-level perspective renderer (pure Pillow) — 'GTA View'.

TRUE pinhole perspective (not isometric): the camera sits at eye level
(1.7 m) on a street of the real simulation city and looks down the avenue —
buildings rise on both sides, cars pass with headlights, people walk the
sidewalks, the sun sets and the windows light up. It renders the actual
simulation state (same world the engine ticks), just from street level.

The playable version of this viewpoint is the Godot 4 client (godot/);
this renderer exists so the street-level view can be filmed anywhere,
with nothing but Pillow.
"""
from __future__ import annotations
import math, random
from PIL import Image, ImageDraw
from .isoview import _font, _shade, KIND_RGB, STATE_RGB

W, H = 1280, 720
STREETS = (50, 150, 250, 350, 450)
EYE = 1.7            # camera height in world units (~metres)
FOCAL = 850.0        # pinhole focal length in px (~72 deg horizontal FOV)
ROAD_HALF = 8.0      # asphalt half-width (matches the Godot client's roads)
WALK_HALF = 11.5     # sidewalk outer edge
SIGN_KINDS = ("market", "cafe", "hospital", "school", "office", "factory", "cityhall")
SIGN_TEXT = {"market": "MARKET", "cafe": "CAFE", "hospital": "HOSPITAL", "school": "SCHOOL",
             "office": "OFFICES", "factory": "FACTORY", "cityhall": "CITY HALL"}


def _lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def _hex2rgb(hx):
    return tuple(int(hx[i:i + 2], 16) for i in (1, 3, 5))


class StreetView:
    """Camera state + one-frame renderer. Set the camera, call frame(world)."""

    def __init__(self):
        self.cam_x, self.cam_y = 250.0, 470.0
        self.yaw = 0.0               # radians; 0 faces -y (north), +pi/2 faces +x (east)
        self.pitch = -0.045          # slight downward look
        self.bob = 0.0               # extra eye height (walking/driving sway)
        self.hour_f = 12.0           # smooth clock for lighting (fractional hours)
        rng = random.Random(4242)
        self._stars = [(rng.uniform(0, W), rng.uniform(0, H * 0.55), rng.uniform(0.4, 1.0))
                       for _ in range(130)]
        # streetlight poles: along every avenue, alternating sides, plus intersections
        self._lights = []
        for s in STREETS:
            for t in range(28, 500, 52):
                side = 1 if (t // 52) % 2 == 0 else -1
                self._lights.append((s + side * (WALK_HALF - 0.8), float(t)))
                self._lights.append((float(t), s - side * (WALK_HALF - 0.8)))
            for t in STREETS:
                self._lights.append((s + WALK_HALF - 0.8, t + WALK_HALF - 0.8))

    def set_camera(self, x, y, yaw_deg, hour_f=None, bob=0.0):
        self.cam_x, self.cam_y = float(x), float(y)
        self.yaw = math.radians(yaw_deg)
        self.bob = bob
        if hour_f is not None:
            self.hour_f = float(hour_f)

    # ---------- lighting model ----------
    def _light(self):
        h = self.hour_f % 24.0
        if 7.5 <= h < 16.0:
            day = 1.0
        elif 16.0 <= h < 19.5:
            day = 1.0 - (h - 16.0) / 3.5
        elif 5.5 <= h < 7.5:
            day = (h - 5.5) / 2.0
        else:
            day = 0.0
        dusk = max(0.0, 1.0 - abs(h - 18.4) / 1.7)
        dawn = max(0.0, 1.0 - abs(h - 6.4) / 1.4) * 0.7
        warm = max(dusk, dawn)
        return day, warm

    # ---------- projection ----------
    def _basis(self):
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        F = (sy * cp, -cy * cp, sp)          # forward
        R = (cy, sy, 0.0)                    # right
        U = (F[1] * R[2] - F[2] * R[1],      # up = F x R
             F[2] * R[0] - F[0] * R[2],
             F[0] * R[1] - F[1] * R[0])
        return F, R, U

    def _proj(self, F, R, U, C, p):
        dx, dy, dz = p[0] - C[0], p[1] - C[1], p[2] - C[2]
        depth = dx * F[0] + dy * F[1] + dz * F[2]
        if depth < 0.7:
            return None
        sx = W / 2 + FOCAL * (dx * R[0] + dy * R[1] + dz * R[2]) / depth
        sy = H / 2 - FOCAL * (dx * U[0] + dy * U[1] + dz * U[2]) / depth
        return sx, sy, depth

    def _poly(self, d, F, R, U, C, pts, fill, outline=None):
        # transform to camera space, clip against the near plane (z >= 0.7)
        # so polygons crossing the camera still draw instead of vanishing
        cam = []
        for p in pts:
            dx, dy, dz = p[0] - C[0], p[1] - C[1], p[2] - C[2]
            cam.append((dx * R[0] + dy * R[1] + dz * R[2],
                        dx * U[0] + dy * U[1] + dz * U[2],
                        dx * F[0] + dy * F[1] + dz * F[2]))
        clipped = []
        for i in range(len(cam)):
            a, b = cam[i - 1], cam[i]
            da, db = a[2] - 0.7, b[2] - 0.7
            if db >= 0:
                if da < 0:
                    t = da / (da - db)
                    clipped.append((a[0] + (b[0] - a[0]) * t,
                                    a[1] + (b[1] - a[1]) * t, 0.7))
                clipped.append(b)
            elif da >= 0:
                t = da / (da - db)
                clipped.append((a[0] + (b[0] - a[0]) * t,
                                a[1] + (b[1] - a[1]) * t, 0.7))
        if len(clipped) < 3:
            return
        sp = [(W / 2 + FOCAL * x / z, H / 2 - FOCAL * y / z) for x, y, z in clipped]
        d.polygon(sp, fill=fill, outline=outline)

    # ---------- frame ----------
    def frame(self, world) -> Image.Image:
        day_f, warm_f = self._light()
        night_f = 1.0 - day_f
        F, R, U = self._basis()
        C = (self.cam_x, self.cam_y, EYE + self.bob)
        # --- sky: vertical gradient, night -> dusk -> day ---
        sky_top = _lerp(_lerp((6, 10, 26), (52, 62, 118), warm_f), (58, 116, 196), day_f)
        sky_hor = _lerp(_lerp((18, 28, 52), (255, 148, 76), warm_f), (172, 206, 236), day_f)
        img = Image.new("RGB", (W, H), sky_top)
        d = ImageDraw.Draw(img, "RGBA")
        horizon = self._proj(F, R, U, C, (C[0] + F[0] * 900, C[1] + F[1] * 900, C[2]))
        hy = horizon[1] if horizon else H * 0.5
        for i in range(28):
            t = i / 27
            d.rectangle([0, hy - 190 + t * 190, W, hy - 190 + (t + 1) * 192],
                        fill=_lerp(sky_top, sky_hor, t))
        if night_f > 0.55:  # stars
            for sx, sy, b in self._stars:
                if sy < hy - 8:
                    a = int(190 * b * (night_f - 0.4))
                    d.ellipse([sx, sy, sx + 2, sy + 2], fill=(235, 240, 255, a))
        # --- sun / moon disc ---
        h = self.hour_f % 24.0
        if 5.8 < h < 19.6:  # sun path across the sky
            t = (h - 5.8) / 13.8
            sun_dir = (math.sin(t * math.pi * 0.9 - 2.4), -math.cos(t * math.pi * 0.9 - 2.4),
                       math.sin(t * math.pi) * 0.85 + 0.04)
            q = self._proj(F, R, U, C, (C[0] + sun_dir[0] * 800, C[1] + sun_dir[1] * 800,
                                        C[2] + sun_dir[2] * 800))
            if q:
                r = 30
                d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r],
                          fill=(255, 196, 92) if warm_f > 0.4 else (255, 224, 130))
        elif night_f > 0.5:  # moon
            q = self._proj(F, R, U, C, (C[0] - F[0] * -700 + 260, C[1] - 700, C[2] + 330))
            if q:
                d.ellipse([q[0] - 20, q[1] - 20, q[0] + 20, q[1] + 20], fill=(228, 234, 246))
                d.ellipse([q[0] - 30, q[1] - 26, q[0] + 4, q[1] + 6], fill=sky_top)
        # --- ground base (fills anything the tiles miss) ---
        grass = _lerp(_lerp((10, 22, 16), (52, 66, 40), warm_f * 0.5), (44, 96, 52), day_f)
        if getattr(world, "season", "") == "winter":
            grass = _lerp(grass, (216, 226, 238), 0.75 * max(day_f, 0.25))
        d.rectangle([0, hy, W, H], fill=grass)
        self._ground(d, F, R, U, C, day_f, warm_f, world)
        # --- 3D drawables, far to near ---
        items = []
        for b in world.buildings.values():
            items.append((math.hypot(b.x - C[0], b.y - C[1]), "b", b))
        for v in world.vehicles.values():
            items.append((math.hypot(v.x - C[0], v.y - C[1]), "v", v))
        for c in world.citizens.values():
            items.append((math.hypot(c.x - C[0], c.y - C[1]), "c", c))
        for lx, ly in self._lights:
            items.append((math.hypot(lx - C[0], ly - C[1]), "l", (lx, ly)))
        items = [it for it in items if it[0] < 240]
        items.sort(key=lambda t: -t[0])
        glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        for dist, kind, o in items:
            if kind == "b":
                self._building(d, F, R, U, C, o, day_f, warm_f, dist)
            elif kind == "v":
                self._vehicle(d, gd, F, R, U, C, o, day_f, night_f, dist)
            elif kind == "c":
                if dist < 95:
                    self._citizen(d, F, R, U, C, o, dist)
            else:
                if dist < 175:
                    self._streetlight(d, gd, F, R, U, C, o, day_f, night_f, dist)
        if night_f > 0.12:
            img = Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB")
            d = ImageDraw.Draw(img, "RGBA")
        self._hud(d, world, day_f)
        return img

    # ---------- ground: roads, sidewalks, park lawns, dashes ----------
    def _ground(self, d, F, R, U, C, day_f, warm_f, world):
        walk = _lerp((52, 52, 58), (168, 168, 172), day_f)
        asph = _lerp((30, 30, 38), (52, 52, 60), day_f)
        quads = []  # (depth, pts, fill) — sidewalks under asphalt
        for s in STREETS:
            for a in range(0, 500, 25):
                for vert in (True, False):
                    cx, cy = (s, a + 12.5) if vert else (a + 12.5, s)
                    depth = (cx - C[0]) * F[0] + (cy - C[1]) * F[1]
                    if depth < -6 or math.hypot(cx - C[0], cy - C[1]) > 250:
                        continue
                    if vert:
                        wq = [(s - WALK_HALF, a, 0), (s + WALK_HALF, a, 0),
                              (s + WALK_HALF, a + 25, 0), (s - WALK_HALF, a + 25, 0)]
                        aq = [(s - ROAD_HALF, a, 0.02), (s + ROAD_HALF, a, 0.02),
                              (s + ROAD_HALF, a + 25, 0.02), (s - ROAD_HALF, a + 25, 0.02)]
                    else:
                        wq = [(a, s - WALK_HALF, 0), (a + 25, s - WALK_HALF, 0),
                              (a + 25, s + WALK_HALF, 0), (a, s + WALK_HALF, 0)]
                        aq = [(a, s - ROAD_HALF, 0.02), (a + 25, s - ROAD_HALF, 0.02),
                              (a + 25, s + ROAD_HALF, 0.02), (a, s + ROAD_HALF, 0.02)]
                    quads.append((depth, wq, walk))
                    quads.append((depth - 0.01, aq, asph))
        for b in world.buildings.values():
            if b.kind == "park":
                depth = (b.x - C[0]) * F[0] + (b.y - C[1]) * F[1]
                if depth > -6:
                    lawn = _lerp((14, 40, 20), (40, 116, 56), day_f)
                    quads.append((depth, [(b.x - 24, b.y - 24, 0.01), (b.x + 24, b.y - 24, 0.01),
                                          (b.x + 24, b.y + 24, 0.01), (b.x - 24, b.y + 24, 0.01)], lawn))
        quads.sort(key=lambda t: -t[0])
        for _, pts, fill in quads:
            self._poly(d, F, R, U, C, pts, fill)
        # centre dashes (drawn after asphalt, still far-to-near enough visually)
        dash_col = _lerp((120, 100, 50), (240, 212, 110), max(day_f, 0.35))
        for s in STREETS:
            for a in range(8, 500, 26):
                for vert in (True, False):
                    cx, cy = (s, a + 5) if vert else (a + 5, s)
                    if (cx - C[0]) * F[0] + (cy - C[1]) * F[1] < 2:
                        continue
                    if math.hypot(cx - C[0], cy - C[1]) > 190:
                        continue
                    pts = ([(s - 0.35, a, 0.05), (s + 0.35, a, 0.05), (s + 0.35, a + 10, 0.05),
                            (s - 0.35, a + 10, 0.05)] if vert else
                           [(a, s - 0.35, 0.05), (a + 10, s - 0.35, 0.05), (a + 10, s + 0.35, 0.05),
                            (a, s + 0.35, 0.05)])
                    self._poly(d, F, R, U, C, pts, dash_col)

    # ---------- buildings ----------
    def _building(self, d, F, R, U, C, b, day_f, warm_f, dist):
        if b.kind == "park":
            rng = random.Random(7)
            for i in range(16):
                tx = b.x + rng.uniform(-20, 20)
                ty = b.y + rng.uniform(-20, 20)
                td = math.hypot(tx - C[0], ty - C[1])
                if td > dist + 30 or td < 5:
                    continue
                base = self._proj(F, R, U, C, (tx, ty, 0))
                top = self._proj(F, R, U, C, (tx, ty, 4.6))
                if not base or not top:
                    continue
                wdt = max(1, int(FOCAL * 0.32 / base[2]))
                d.line([base[0], base[1], top[0], top[1]], fill=(96, 70, 44), width=wdt)
                r = max(3, int(FOCAL * 2.1 / base[2]))
                leaf = _lerp((16, 44, 22), (46, 132, 60), day_f)
                d.ellipse([top[0] - r, top[1] - r, top[0] + r, top[1] + r * 0.8], fill=leaf)
            return
        h = max(5.0, float(getattr(b, "height", 8) or 8))
        fp = min(13.0, 6.5 + h * 0.09)
        base_col = KIND_RGB.get(b.kind, (190, 190, 190))
        dim = 0.30 + 0.70 * day_f
        faces = [  # (outward normal, corner offsets) for the 4 walls
            ((0, -1), [(-fp, -fp), (fp, -fp)]),   # north wall
            ((0, 1), [(fp, fp), (-fp, fp)]),      # south wall
            ((-1, 0), [(-fp, fp), (-fp, -fp)]),   # west wall
            ((1, 0), [(fp, -fp), (fp, fp)]),      # east wall
        ]
        face_shade = {(0, -1): 0.86, (0, 1): 1.02, (-1, 0): 0.68, (1, 0): 0.94}
        lit_ratio = 0.16 + 0.5 * (1.0 - day_f)     # more windows lit after dark
        # the sign goes only on the wall that faces the camera most directly
        best_fi, best_dot = -1, 0.0
        for fi, (n, _) in enumerate(faces):
            fc = (b.x + n[0] * fp, b.y + n[1] * fp)
            dot = (C[0] - fc[0]) * n[0] + (C[1] - fc[1]) * n[1]
            if dot > best_dot:
                best_fi, best_dot = fi, dot
        for fi, (n, (o1, o2)) in enumerate(faces):
            fc = (b.x + n[0] * fp, b.y + n[1] * fp)
            if (C[0] - fc[0]) * n[0] + (C[1] - fc[1]) * n[1] <= 0:
                continue  # back face
            col = _shade(base_col, face_shade[n] * dim)
            if warm_f > 0.25 and day_f > 0.05:
                col = _lerp(col, (col[0], int(col[1] * 0.82), int(col[2] * 0.66)), warm_f * 0.5)
            pts = [(b.x + o1[0], b.y + o1[1], 0), (b.x + o2[0], b.y + o2[1], 0),
                   (b.x + o2[0], b.y + o2[1], h), (b.x + o1[0], b.y + o1[1], h)]
            self._poly(d, F, R, U, C, pts, col)
            # windows
            if dist < 135:
                rng = random.Random(b.id * 131 + fi * 17 + 5)
                cols = max(2, min(7, int(fp * 2 / 3.4)))
                rows = max(1, min(13, int(h / 3.4)))
                for r in range(rows):
                    for cix in range(cols):
                        rv = rng.random()
                        if rv < 0.18:
                            continue
                        u = (cix + 0.5) / cols
                        v = (r + 0.5) / rows
                        wx = b.x + o1[0] + (o2[0] - o1[0]) * u
                        wy = b.y + o1[1] + (o2[1] - o1[1]) * u
                        wz = 1.1 + v * (h - 1.9)
                        # window quad lies on the wall plane, 1.3 x 1.7 units
                        tx, ty = (o2[0] - o1[0]), (o2[1] - o1[1])
                        tl = math.hypot(tx, ty) or 1.0
                        tx, ty = tx / tl * 0.65, ty / tl * 0.65
                        nx, ny = n[0] * 0.06, n[1] * 0.06
                        wpts = [(wx - tx + nx, wy - ty + ny, wz - 0.85),
                                (wx + tx + nx, wy + ty + ny, wz - 0.85),
                                (wx + tx + nx, wy + ty + ny, wz + 0.85),
                                (wx - tx + nx, wy - ty + ny, wz + 0.85)]
                        if rv < 0.18 + lit_ratio:
                            wc = (255, 198, 96) if day_f < 0.6 else (214, 226, 240)
                        else:
                            wc = _lerp((30, 36, 52), (150, 178, 205), day_f)
                        self._poly(d, F, R, U, C, wpts, wc)
            # shop sign on the ground floor of commercial buildings (best face only)
            if fi == best_fi and b.kind in SIGN_KINDS and dist < 88:
                sc = (b.x + n[0] * (fp + 0.15), b.y + n[1] * (fp + 0.15))
                q = self._proj(F, R, U, C, (sc[0], sc[1], 4.4))
                if q:
                    fs = max(11, min(46, int(2400 / q[2])))
                    txt = SIGN_TEXT[b.kind]
                    fnt = _font(fs, True)
                    tw = d.textlength(txt, font=fnt)
                    pad = fs * 0.45
                    d.rounded_rectangle([q[0] - tw / 2 - pad, q[1] - fs * 0.75,
                                         q[0] + tw / 2 + pad, q[1] + fs * 0.75],
                                        radius=6, fill=(16, 16, 24, 235))
                    d.text((q[0], q[1]), txt, font=fnt, fill=(255, 214, 92), anchor="mm")
        # roof slab
        top_col = _shade(base_col, 0.5 * dim)
        self._poly(d, F, R, U, C, [(b.x - fp, b.y - fp, h), (b.x + fp, b.y - fp, h),
                                   (b.x + fp, b.y + fp, h), (b.x - fp, b.y + fp, h)], top_col)

    # ---------- vehicles ----------
    def _vehicle(self, d, gd, F, R, U, C, v, day_f, night_f, dist):
        col = _hex2rgb(v.color)
        parked = not v.active
        vx, vy = v.x, v.y
        if parked:  # inactive vehicles line the kerb, like in the v0.5 close-ups
            if v.axis == "h":
                vy += 8.6
            else:
                vx += 8.6
            if dist > 120:
                return
        hd = (v.direction, 0) if v.axis == "h" else (0, v.direction)   # heading
        pd = (0, 1) if v.axis == "h" else (1, 0)                      # perpendicular
        hl = 5.0 if v.kind in ("bus", "truck") else 3.2
        hw = 1.9 if v.kind in ("bus", "truck") else 1.65
        z0 = 0.35
        bh = 2.9 if v.kind == "bus" else 2.5 if v.kind == "truck" else 1.5
        corners = []
        for sgn_l, sgn_w in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.append((vx + hd[0] * hl * sgn_l + pd[0] * hw * sgn_w,
                            vy + hd[1] * hl * sgn_l + pd[1] * hw * sgn_w))
        dim = 0.35 + 0.65 * day_f
        body = _shade(col, dim)
        # sides (only faces turned toward the camera) + top
        for i in range(4):
            a, bb = corners[i], corners[(i + 1) % 4]
            mx, my = (a[0] + bb[0]) / 2 - vx, (a[1] + bb[1]) / 2 - vy
            if (C[0] - vx) * mx + (C[1] - vy) * my <= 0:
                continue
            self._poly(d, F, R, U, C, [(a[0], a[1], z0), (bb[0], bb[1], z0),
                                       (bb[0], bb[1], z0 + bh), (a[0], a[1], z0 + bh)],
                       _shade(body, 0.85 if i % 2 else 1.0))
        self._poly(d, F, R, U, C, [(x, y, z0 + bh) for x, y in corners], _shade(body, 1.1))
        if v.kind == "car" and not parked:  # cabin glass
            chl, chw = hl * 0.52, hw * 0.82
            cc = [(vx + hd[0] * chl * sl + pd[0] * chw * sw - hd[0] * 0.4,
                   vy + hd[1] * chl * sl + pd[1] * chw * sw - hd[1] * 0.4)
                  for sl, sw in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            glass = _lerp((18, 24, 36), (120, 156, 190), day_f)
            self._poly(d, F, R, U, C, [(x, y, z0 + bh + 0.75) for x, y in cc], glass)
            for i in range(4):
                a, bb = cc[i], cc[(i + 1) % 4]
                mx, my = (a[0] + bb[0]) / 2 - vx, (a[1] + bb[1]) / 2 - vy
                if (C[0] - vx) * mx + (C[1] - vy) * my <= 0:
                    continue
                self._poly(d, F, R, U, C, [(a[0], a[1], z0 + bh), (bb[0], bb[1], z0 + bh),
                                           (bb[0], bb[1], z0 + bh + 0.75), (a[0], a[1], z0 + bh + 0.75)], glass)
        if night_f > 0.25 and not parked:
            # headlights: bright lamps + glow + a pool of light on the road ahead
            fx, fy = vx + hd[0] * (hl + 0.1), vy + hd[1] * (hl + 0.1)
            for sgn in (-0.55, 0.55):
                lx, ly = fx + pd[0] * hw * sgn, fy + pd[1] * hw * sgn
                q = self._proj(F, R, U, C, (lx, ly, 0.85))
                if q:
                    r = max(2, int(FOCAL * 0.34 / q[2]))
                    d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=(255, 244, 200))
                    gr = r * 5
                    gd.ellipse([q[0] - gr, q[1] - gr, q[0] + gr, q[1] + gr], fill=(255, 226, 150, 46))
            pool = [(fx + hd[0] * 2 + pd[0] * hw, fy + hd[1] * 2 + pd[1] * hw, 0.06),
                    (fx + hd[0] * 15 + pd[0] * hw * 1.5, fy + hd[1] * 15 + pd[1] * hw * 1.5, 0.06),
                    (fx + hd[0] * 15 - pd[0] * hw * 1.5, fy + hd[1] * 15 - pd[1] * hw * 1.5, 0.06),
                    (fx + hd[0] * 2 - pd[0] * hw, fy + hd[1] * 2 - pd[1] * hw, 0.06)]
            sp = []
            ok = True
            for p in pool:
                q = self._proj(F, R, U, C, p)
                if q is None:
                    ok = False
                    break
                sp.append((q[0], q[1]))
            if ok:
                gd.polygon(sp, fill=(255, 226, 150, 34))
            # taillights
            bx, by = vx - hd[0] * (hl + 0.1), vy - hd[1] * (hl + 0.1)
            for sgn in (-0.55, 0.55):
                q = self._proj(F, R, U, C, (bx + pd[0] * hw * sgn, by + pd[1] * hw * sgn, 0.9))
                if q:
                    r = max(1, int(FOCAL * 0.22 / q[2]))
                    d.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], fill=(238, 60, 60))

    # ---------- citizens & streetlights ----------
    def _citizen(self, d, F, R, U, C, c, dist):
        feet = self._proj(F, R, U, C, (c.x, c.y, 0))
        head = self._proj(F, R, U, C, (c.x, c.y, 1.78))
        if not feet or not head:
            return
        col = (255, 222, 60) if c.is_player else STATE_RGB.get(c.state, (220, 220, 220))
        wdt = max(2, int(FOCAL * 0.34 / feet[2]))
        d.line([feet[0], feet[1], head[0], head[1]], fill=col, width=wdt)
        r = max(2, int(FOCAL * 0.17 / feet[2]))
        hy = head[1] - r
        d.ellipse([head[0] - r, hy - r, head[0] + r, hy + r], fill=(238, 200, 160))
        if c.is_player:
            d.ellipse([feet[0] - r * 2.4, feet[1] - r * 0.8, feet[0] + r * 2.4, feet[1] + r * 0.8],
                      outline=(255, 222, 60), width=2)

    def _streetlight(self, d, gd, F, R, U, C, pos, day_f, night_f, dist):
        lx, ly = pos
        base = self._proj(F, R, U, C, (lx, ly, 0))
        top = self._proj(F, R, U, C, (lx, ly, 6.4))
        if not base or not top:
            return
        wdt = max(1, int(FOCAL * 0.16 / base[2]))
        d.line([base[0], base[1], top[0], top[1]], fill=_lerp((24, 24, 30), (90, 90, 98), day_f),
               width=wdt)
        r = max(1, int(FOCAL * 0.3 / base[2]))
        if night_f > 0.2:
            d.ellipse([top[0] - r, top[1] - r, top[0] + r, top[1] + r], fill=(255, 232, 170))
            gr = r * 7
            gd.ellipse([top[0] - gr, top[1] - gr, top[0] + gr, top[1] + gr], fill=(255, 220, 140, 40))
            pr = max(3, int(FOCAL * 2.2 / base[2]))
            gd.ellipse([base[0] - pr, base[1] - pr * 0.28, base[0] + pr, base[1] + pr * 0.28],
                       fill=(255, 220, 140, 14))
        else:
            d.ellipse([top[0] - r, top[1] - r, top[0] + r, top[1] + r], fill=(200, 200, 190))

    # ---------- HUD ----------
    def _hud(self, d, world, day_f):
        d.rounded_rectangle([18, 16, 452, 104], radius=12, fill=(8, 12, 24, 190))
        d.text((34, 26), "LIFEVERSE — GTA VIEW", font=_font(23, True), fill=(255, 222, 60))
        d.text((34, 58), f"Nova Town · Day {world.day} · {world.hour:02d}:00 · {world.season} · street level",
               font=_font(17), fill=(225, 232, 246))
        d.rounded_rectangle([18, H - 58, 560, H - 14], radius=10, fill=(8, 12, 24, 170))
        d.text((32, H - 48), "Street-level preview render — the playable 3D is the Godot client",
               font=_font(15), fill=(170, 190, 220))
        d.text((W - 16, H - 24), "LIFEVERSE — by Louris", font=_font(17, True),
               fill=(200, 210, 230), anchor="ra")
