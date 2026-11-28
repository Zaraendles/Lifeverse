"""Citizen brain: schedule + needs + personality -> action. Utility AI, no LLM needed."""
from __future__ import annotations
import math, random
from . import economy

def scheduled_intent(world, c) -> tuple[str, int]:
    """(state, building_id) the schedule suggests right now."""
    h = world.hour
    home = c.home_id
    if h < 6 or h >= 23:
        return "sleep", home
    if c.age < 6:
        return "rest", home
    if c.age < 18:
        if 8 <= h < 14: return "school", c.workplace_id
        if h >= 20: return "rest", home
        return "leisure", _leisure_id(world)
    if h in (7, 13, 19):
        return "eat", _kind_id(world, "market" if h != 19 else "cafe")
    if c.job not in ("unemployed", "retired", "child"):
        if 9 <= h < 17: return "work", c.workplace_id
    if 17 <= h < 21:
        # personality-driven evening
        if c.personality.get("sociability", .5) > 0.55:
            return "social", _kind_id(world, "cafe")
        return "leisure", _leisure_id(world)
    return "rest", home

def _leisure_id(world):
    """CS2-style weather sense: rain/storm -> indoor leisure (cafe), else the park."""
    if world.weather in ("rainy", "storm"):
        return _kind_id(world, "cafe")
    return _kind_id(world, "park")

def _kind_id(world, kind):
    for b in world.buildings.values():
        if b.kind == kind: return b.id
    return -1

def _nearest_kind(world, c, kind):
    best, bd = -1, 1e9
    for b in world.buildings.values():
        if b.kind == kind:
            d = math.hypot(b.x - c.x, b.y - c.y)
            if d < bd: bd, best = d, b.id
    return best

def decide(world, c, rng):
    """Needs override schedule. Returns (state, target building id)."""
    if c.health < 30:
        return "hospital", _nearest_kind(world, c, "hospital")
    if c.hunger < 25:
        return "eat", _nearest_kind(world, c, rng.choice(["market", "cafe"]))
    if c.energy < 15 and world.hour not in range(9, 17):
        return "sleep", c.home_id
    state, target = scheduled_intent(world, c)
    # ambition: overtime chance
    if state == "rest" and c.job != "unemployed" and c.personality.get("ambition", .5) > 0.75 and rng.random() < 0.3:
        return "work", c.workplace_id
    return state, target

def _route(x0, y0, x1, y1):
    """Waypoints that keep a walker on the streets/sidewalks, like real people:
    to the nearest avenue, along it, across, then to the door."""
    from .worldgen import STREETS
    if math.hypot(x1 - x0, y1 - y0) < 26:
        return [(x1, y1)]
    sx = min(STREETS, key=lambda s: abs(s - x0)) + 8      # sidewalk of nearest vertical street
    sy = min(STREETS, key=lambda s: abs(s - y1)) + 8      # sidewalk of nearest horizontal street
    pts = [(sx, y0), (sx, sy), (x1, sy), (x1, y1)]
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 2:
            out.append(p)
    return out

def move_toward(c, building, speed):
    if c.path_for != building.id:
        c.path = _route(c.x, c.y, building.x, building.y)
        c.path_for = building.id
    while c.path:
        wx, wy = c.path[0]
        dx, dy = wx - c.x, wy - c.y
        d = math.hypot(dx, dy)
        if d <= speed:
            c.x, c.y = wx, wy
            c.path.pop(0)
            if not c.path:
                return True
            return False
        c.x += dx / d * speed; c.y += dy / d * speed
        return False
    return math.hypot(building.x - c.x, building.y - c.y) <= speed

def act_at(world, c, rng):
    """Perform the current state's activity (citizen is at target)."""
    st = c.state
    if st == "sleep":
        c.energy = min(100, c.energy + 22); c.hunger -= 4
    elif st == "work":
        c.energy -= 5; c.hunger -= 7; c.fun -= 3
        if world.hour == 16:  # end of workday -> wage
            economy.pay_wage(world, c)
    elif st == "school":
        c.energy -= 4; c.hunger -= 6; c.fun -= 2
    elif st == "eat":
        biz = _business_at(world, c)
        if biz and economy.buy(world, c, biz, 1.0, rng):
            c.hunger = min(100, c.hunger + 60); c.fun += 4
        else:
            c.hunger = min(100, c.hunger + 25)  # ate from home supplies
        c.state = "rest"
    elif st == "hospital":
        c.health = min(100, c.health + 30)
        if c.money >= 20: c.money -= 20
        c.state = "rest"
    elif st in ("social", "leisure"):
        c.fun = min(100, c.fun + 10); c.social = min(100, c.social + 8); c.energy -= 3
        if st == "social":
            _socialise(world, c, rng)
    elif st == "rest":
        c.energy = min(100, c.energy + 6); c.social -= 3

def _business_at(world, c):
    for b in world.businesses.values():
        bld = world.buildings[b.building_id]
        if abs(bld.x - c.x) < 2 and abs(bld.y - c.y) < 2:
            return b
    return None

def _socialise(world, c, rng):
    """Meet a nearby citizen: relationship + memory both ways."""
    near = [o for o in world.citizens.values()
            if o.id != c.id and math.hypot(o.x - c.x, o.y - c.y) < 6]
    if not near: return
    o = rng.choice(near)
    delta = rng.uniform(2, 7) * (0.5 + c.personality.get("kindness", .5))
    if rng.random() < 0.08: delta = -rng.uniform(3, 8)  # occasional argument
    for a, b in ((c, o), (o, c)):
        cur = a.relationships.get(str(b.id), 0)
        a.relationships[str(b.id)] = max(-100, min(100, cur + delta))
    if abs(delta) > 5:
        c.remember(world.day, f"{'Argued with' if delta<0 else 'Had a great chat with'} {o.name}", delta)
        o.remember(world.day, f"{'Argued with' if delta<0 else 'Had a great chat with'} {c.name}", delta)
    c.social = min(100, c.social + 10); o.social = min(100, o.social + 10)
