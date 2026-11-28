"""Simulation engine: tick loop, clock, weather/seasons, LOD, random life events."""
from __future__ import annotations
import math, random
from . import brain, economy

SEASONS = ["spring", "summer", "autumn", "winter"]
WEATHER_BY_SEASON = {
    "spring": ["sunny", "sunny", "cloudy", "rainy"],
    "summer": ["sunny", "sunny", "sunny", "storm"],
    "autumn": ["cloudy", "cloudy", "rainy", "sunny"],
    "winter": ["cloudy", "rainy", "storm", "sunny"],
}

class Engine:
    def __init__(self, world, seed: int = 7):
        self.world = world
        self.rng = random.Random(seed)

    # ---------- LOD ----------
    def _lod(self, c) -> int:
        d = math.hypot(c.x - self.world.focus_x, c.y - self.world.focus_y)
        return 0 if d <= 120 else 1 if d <= 300 else 2

    # ---------- traffic (runs in sub-steps so movement looks continuous) ----------
    def step_vehicles(self, steps: int = 1):
        from .worldgen import STREETS
        w = self.world
        for _ in range(steps):
            for v in w.vehicles.values():
                if not v.active: continue
                if v.stopped > 0:
                    v.stopped -= 1; continue
                # congestion: slow down if a vehicle is just ahead on the same road
                ahead = False
                for o in w.vehicles.values():
                    if o.id == v.id or o.axis != v.axis or not o.active: continue
                    if v.axis == "h" and abs(o.y - v.y) < 3 and 0 < (o.x - v.x) * v.direction < 14: ahead = True
                    if v.axis == "v" and abs(o.x - v.x) < 3 and 0 < (o.y - v.y) * v.direction < 14: ahead = True
                if ahead: continue
                if v.axis == "h": v.x += v.speed * v.direction
                else: v.y += v.speed * v.direction
                # buses stop now and then (passengers)
                if v.kind == "bus" and self.rng.random() < 0.03: v.stopped = 3
                # turn at intersections sometimes
                pos = v.x if v.axis == "h" else v.y
                for s in STREETS:
                    if abs(pos - s) < v.speed and self.rng.random() < 0.22:
                        if v.axis == "h": v.y = float(s); v.axis = "v"
                        else: v.x = float(s); v.axis = "h"
                        v.direction = self.rng.choice([1, -1])
                        break
                # loop around the city edge roads
                v.x = 5 if v.x > 495 else 495 if v.x < 5 else v.x
                v.y = 5 if v.y > 495 else 495 if v.y < 5 else v.y

    # ---------- main tick: 1 tick = 1 in-game hour ----------
    def tick(self):
        w = self.world
        w.tick += 1
        w.hour += 1
        if w.hour >= 24:
            w.hour = 0; w.day += 1; self._new_day()
        speed_weather = 0.6 if w.weather in ("rainy", "storm") else 1.0
        # traffic demand curve: quiet at night, packed at rush hour
        target = 10 if w.hour < 5 else 55 if w.hour in (7, 8, 16, 17) else 42 if 9 <= w.hour <= 15 else 30 if 18 <= w.hour <= 21 else 18
        ordered = sorted(w.vehicles.values(), key=lambda v: (v.kind == "car", v.id))
        for i, v in enumerate(ordered):
            v.active = i < target
        self.step_vehicles(10)
        # rush hour: more traffic talk in the event log, occasionally
        if w.hour in (8, 17) and self.rng.random() < 0.2:
            w.log(f"Rush hour — {len(w.vehicles)} vehicles crowd the avenues of {w.city_name}.")

        player = next((c for c in w.citizens.values() if c.is_player), None)
        if player: w.focus_x, w.focus_y = player.x, player.y

        for c in w.citizens.values():
            c.lod = self._lod(c)
            # natural need decay
            c.hunger -= 2.2; c.energy -= 1.5 if w.is_day else 0.8; c.social -= 1.2; c.fun -= 1.2
            if self.rng.random() < 0.004: c.health -= 15  # occasionally fall ill
            for k in ("hunger", "energy", "social", "health", "fun"):
                setattr(c, k, max(0, min(100, getattr(c, k))))

            if c.is_player:
                continue  # player is human-controlled (API/dashboard/Godot)
            if c.lod == 2:
                self._background_tick(c)
                continue
            state, target = brain.decide(w, c, self.rng)
            c.state, c.target_id = state, target
            bld = w.buildings.get(target)
            if bld is None: continue
            speed = (48 if c.lod == 0 else 80) * speed_weather
            if brain.move_toward(c, bld, speed):
                brain.act_at(w, c, self.rng)
        self._random_event()

    def _background_tick(self, c):
        """LOD-2: cheap aggregate life — schedule state + economy/social statistically."""
        w = self.world
        state, target = brain.scheduled_intent(w, c)
        c.state = state
        bld = w.buildings.get(target)
        if bld: c.x, c.y = bld.x, bld.y
        if state == "work" and w.hour == 16:
            economy.pay_wage(w, c)
        if state == "sleep": c.energy = min(100, c.energy + 20)
        if state == "eat": c.hunger = min(100, c.hunger + 40)
        if state in ("social", "leisure") and self.rng.random() < 0.4:
            others = list(w.citizens.values())
            o = self.rng.choice(others)
            if o.id != c.id:
                cur = c.relationships.get(str(o.id), 0)
                c.relationships[str(o.id)] = min(100, cur + self.rng.uniform(1, 4))

    # ---------- lifepath: compressed time, 1 day = 1 month (CS2-style) ----------
    JOB_BY_EDU = {"high": ["doctor", "engineer", "manager"], "good": ["teacher", "clerk", "officer", "nurse"],
                  "basic": ["shopkeeper", "cook", "worker"], "poor": ["worker", "waiter"], "uneducated": ["worker"]}
    KIND_FOR_JOB = {"doctor": "hospital", "nurse": "hospital", "teacher": "school", "clerk": "office",
                    "manager": "office", "shopkeeper": "market", "cook": "cafe", "waiter": "cafe",
                    "worker": "factory", "engineer": "factory", "officer": "cityhall"}

    def _assign_job(self, c):
        w = self.world
        job = self.rng.choice(self.JOB_BY_EDU.get(c.education, ["worker"]))
        kind = self.KIND_FOR_JOB[job]
        c.job = job
        c.workplace_id = next((b.id for b in w.buildings.values() if b.kind == kind), -1)

    def _lifecycle_day(self):
        w = self.world
        rng = self.rng
        # --- aging & milestones (birthday month) ---
        for c in list(w.citizens.values()):
            if c.is_player: continue
            if w.day % 12 == c.birthday:
                c.age += 1
                if c.age == 6:
                    c.job = "student"; c.workplace_id = next((b.id for b in w.buildings.values() if b.kind == "school"), -1)
                elif c.age == 13 and c.education == "uneducated": c.education = "poor"
                elif c.age == 16 and c.education == "poor": c.education = "basic"
                elif c.age == 18:
                    if rng.random() < 0.35:
                        c.job = "student"; c.remember(w.day, "Started university", 6)
                        w.log(f"{c.name} started university.")
                    else:
                        self._assign_job(c); c.remember(w.day, f"Graduated and started work as a {c.job}", 7)
                        w.log(f"{c.name} graduated and became a {c.job}.")
                elif c.age == 22 and c.job == "student":
                    c.education = "high"; self._assign_job(c)
                    c.remember(w.day, f"Finished university, now a {c.job}", 8)
                    w.log(f"{c.name} finished university and became a {c.job}.")
                elif c.age == 65 and c.job != "retired":
                    c.job = "retired"; c.workplace_id = -1
                    c.remember(w.day, "Retired after a lifetime of work", 5)
                    w.log(f"{c.name} retired at 65.")
            if c.job == "retired":
                c.money += 4  # daily pension trickle
            # --- death (seniors; health decline with age, CS2-style) ---
            if c.age >= 80 and rng.random() < (c.age - 79) * 0.03:
                w.deaths += 1
                w.log(f"{c.name} passed away at {c.age}. The city mourns.")
                for o in w.citizens.values():
                    if o.family_id == c.family_id and o.id != c.id:
                        o.remember(w.day, f"Lost {c.name}, a beloved family member", -9)
                del w.citizens[c.id]
        # --- marriage: strong bonds become spouses ---
        married_today = 0
        adults = [c for c in w.citizens.values() if 20 <= c.age <= 45 and c.spouse == -1 and not c.is_player]
        for c in adults:
            if married_today >= 2: break
            for oid, score in c.relationships.items():
                o = w.citizens.get(int(oid))
                if o and o.id != c.id and o.spouse == -1 and 20 <= o.age <= 45 and score >= 90 and o.family_id != c.family_id:
                    c.spouse, o.spouse = o.id, c.id
                    c.relationships[str(o.id)] = 100; o.relationships[str(c.id)] = 100
                    c.remember(w.day, f"Married {o.name}", 10); o.remember(w.day, f"Married {c.name}", 10)
                    w.log(f"💍 {c.name} and {o.name} got married!")
                    married_today += 1
                    break
        # --- births ---
        fams = {}
        for c in w.citizens.values(): fams.setdefault(c.family_id, []).append(c)
        for fam_id, members in fams.items():
            parents = [m for m in members if 24 <= m.age <= 38]
            if len(parents) >= 2 and rng.random() < 0.025:
                self._spawn_citizen(fam_id, parents[0].home_id, age=0)
                break
        # --- immigration keeps the city alive ---
        if len(w.citizens) < 96 and rng.random() < 0.3:
            home = rng.choice([b for b in w.buildings.values() if b.kind in ("house", "apartment")])
            fam_id = max(fams.keys(), default=0) + 1
            self._spawn_citizen(fam_id, home.id, age=rng.randint(22, 40))
            w.log("A new resident moved to Nova Town.")

    def _spawn_citizen(self, family_id, home_id, age):
        from .worldgen import FIRST_M, FIRST_F, LAST
        from .models import Citizen, PERSONALITY_KEYS
        w = self.world
        rng = self.rng
        nid = max(w.citizens.keys(), default=0) + 1
        gender = rng.choice("MF")
        name = f"{rng.choice(FIRST_M if gender == 'M' else FIRST_F)} {rng.choice(LAST)}"
        home = w.buildings[home_id]
        c = Citizen(id=nid, name=name, age=age, gender=gender, family_id=family_id,
                    home_id=home_id, x=home.x, y=home.y, money=round(rng.uniform(60, 400), 1),
                    personality={k: round(rng.uniform(0.1, 0.95), 2) for k in PERSONALITY_KEYS},
                    education="uneducated" if age < 12 else "basic", birthday=w.day % 12)
        if age == 0:
            c.job = "child"; w.births += 1
            w.log(f"👶 A baby, {name}, was born in Nova Town!")
        elif age >= 18:
            c.education = rng.choices(["basic", "good", "high"], weights=[4, 3, 2])[0]
            self._assign_job(c)
        elif age >= 6:
            c.job = "student"; c.workplace_id = next((b.id for b in w.buildings.values() if b.kind == "school"), -1)
        w.citizens[nid] = c
        return c

    def _new_day(self):
        w = self.world
        # compressed time: 1 day = 1 month, so a season lasts 3 days, a year 12
        season_idx = ((w.day - 1) // 3) % 4
        w.season = SEASONS[season_idx]
        w.weather = self.rng.choice(WEATHER_BY_SEASON[w.season])
        economy.daily_price_update(w)
        self._lifecycle_day()
        if w.day % 7 == 0:
            economy.weekly_rent(w)
        if self.rng.random() < 0.25:
            w.log(self.rng.choice([
                "A small festival fills Central Park with music.",
                "The market reports a busy trading day.",
                "Nova High School wins the regional science fair.",
                "Roadworks on the east road slow traffic today.",
                "A new family is rumoured to be moving to Nova Town soon.",
            ]))

    def _random_event(self):
        w = self.world
        if self.rng.random() > 0.02: return
        adults = [c for c in w.citizens.values() if c.age >= 18 and not c.is_player]
        if not adults: return
        c = self.rng.choice(adults)
        ev = self.rng.choice(["promotion", "bonus", "sick", "gift"])
        if ev == "promotion" and c.job != "unemployed":
            c.money += 150; w.log(f"{c.name} got a promotion bonus (+$150).")
            c.remember(w.day, "Got a promotion bonus at work", 8)
        elif ev == "sick":
            c.health = max(20, c.health - 25); w.log(f"{c.name} fell ill and may visit the hospital.")
        elif ev == "gift":
            c.money += 40; w.log(f"{c.name} received a gift of $40 from family.")

    def run(self, ticks: int):
        for _ in range(ticks):
            self.tick()
