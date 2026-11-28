"""FastAPI bridge: Godot + dashboard <-> simulation. Run: uvicorn lifeverse.api:app --port 8900
Falls back gracefully: the core simulation & CLI need NO FastAPI at all."""
from __future__ import annotations
import os
from dataclasses import asdict
try:
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    from pydantic import BaseModel
except ImportError as e:  # pragma: no cover
    raise SystemExit("FastAPI not installed. Run: pip install fastapi uvicorn  (core sim works without it)") from e

from . import worldgen, store
from .engine import Engine

DB = os.environ.get("LIFEVERSE_DB", "world.db")
world = store.load(DB) if store.exists(DB) else worldgen.generate()
engine = Engine(world)
app = FastAPI(title="LIFEVERSE", version="0.1")

class MoveIn(BaseModel):
    dx: float = 0; dy: float = 0

@app.get("/state")
def state():
    return {**world.to_summary(),
            "citizens": [asdict(c) for c in world.citizens.values()],
            "buildings": [asdict(b) for b in world.buildings.values()],
            "businesses": [asdict(b) for b in world.businesses.values()],
            "vehicles": [asdict(v) for v in world.vehicles.values()]}

@app.get("/summary")
def summary(): return world.to_summary()

@app.get("/citizen/{cid}")
def citizen(cid: int):
    c = world.citizens.get(cid)
    return asdict(c) if c else {"error": "not found"}

@app.post("/tick")
def tick(n: int = 1):
    engine.run(n)
    if world.hour == 0: store.save(world, DB)
    return world.to_summary()

@app.post("/player/move")
def player_move(m: MoveIn):
    p = next(c for c in world.citizens.values() if c.is_player)
    p.x = max(0, min(500, p.x + m.dx)); p.y = max(0, min(500, p.y + m.dy))
    world.focus_x, world.focus_y = p.x, p.y
    return {"x": p.x, "y": p.y}

@app.post("/player/job/{job}")
def player_job(job: str):
    from .economy import WAGES
    p = next(c for c in world.citizens.values() if c.is_player)
    if job not in WAGES: return {"error": "unknown job"}
    kinds = {"doctor":"hospital","nurse":"hospital","teacher":"school","clerk":"office","manager":"office",
             "shopkeeper":"market","cook":"cafe","waiter":"cafe","worker":"factory","engineer":"factory","officer":"cityhall"}
    p.job = job
    p.workplace_id = next(b.id for b in world.buildings.values() if b.kind == kinds.get(job, "office"))
    world.log(f"You started a new job: {job} (${WAGES[job]}/day).")
    return {"job": p.job, "wage": WAGES[job]}

@app.post("/player/buy_home/{building_id}")
def buy_home(building_id: int):
    p = next(c for c in world.citizens.values() if c.is_player)
    b = world.buildings.get(building_id)
    if not b or b.kind not in ("house", "apartment"): return {"error": "not a home"}
    if p.money < b.price: return {"error": f"need ${b.price:.0f}, you have ${p.money:.0f}"}
    p.money -= b.price; b.owner_id = p.id; p.home_id = b.id
    world.log(f"You bought {b.name} for ${b.price:.0f}!")
    return {"owned": b.name, "money": p.money}

@app.post("/save")
def save():
    store.save(world, DB); return {"saved": DB, **world.to_summary()}

@app.get("/", response_class=HTMLResponse)
def dashboard():
    path = os.path.join(os.path.dirname(__file__), "..", "dashboard", "index.html")
    with open(os.path.normpath(path), encoding="utf-8") as f: return f.read()
