"""SQLite persistence: save / restore the ENTIRE world."""
from __future__ import annotations
import sqlite3, json
from dataclasses import asdict
from .models import Citizen, Building, Business, World, Vehicle

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS citizens (id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS buildings (id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS businesses (id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS vehicles (id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE IF NOT EXISTS events (idx INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT);
"""

def save(world: World, path: str):
    con = sqlite3.connect(path); cur = con.cursor()
    cur.executescript(SCHEMA)
    for t in ("citizens", "buildings", "businesses", "vehicles", "events"):
        cur.execute(f"DELETE FROM {t}")
    meta = {k: getattr(world, k) for k in ("tick", "day", "hour", "season", "weather",
                                           "focus_x", "focus_y", "city_name", "region",
                                           "births", "deaths") if hasattr(world, k)}
    cur.execute("INSERT OR REPLACE INTO meta VALUES ('world', ?)", (json.dumps(meta),))
    cur.executemany("INSERT INTO citizens VALUES (?,?)",
                    [(c.id, json.dumps(asdict(c))) for c in world.citizens.values()])
    cur.executemany("INSERT INTO buildings VALUES (?,?)",
                    [(b.id, json.dumps(asdict(b))) for b in world.buildings.values()])
    cur.executemany("INSERT INTO businesses VALUES (?,?)",
                    [(b.id, json.dumps(asdict(b))) for b in world.businesses.values()])
    cur.executemany("INSERT INTO vehicles VALUES (?,?)",
                    [(v.id, json.dumps(asdict(v))) for v in world.vehicles.values()])
    cur.executemany("INSERT INTO events (text) VALUES (?)", [(e,) for e in world.events])
    con.commit(); con.close()

def load(path: str) -> World:
    con = sqlite3.connect(path); cur = con.cursor()
    meta = json.loads(cur.execute("SELECT value FROM meta WHERE key='world'").fetchone()[0])
    w = World(**meta)
    w.citizens = {r[0]: Citizen(**json.loads(r[1])) for r in cur.execute("SELECT id,data FROM citizens")}
    w.buildings = {r[0]: Building(**json.loads(r[1])) for r in cur.execute("SELECT id,data FROM buildings")}
    w.businesses = {r[0]: Business(**json.loads(r[1])) for r in cur.execute("SELECT id,data FROM businesses")}
    try:
        w.vehicles = {r[0]: Vehicle(**json.loads(r[1])) for r in cur.execute("SELECT id,data FROM vehicles")}
    except Exception:
        w.vehicles = {}  # worlds saved before v0.2 have no traffic table yet
    w.events = [r[0] for r in cur.execute("SELECT text FROM events ORDER BY idx")]
    con.close()
    return w

def exists(path: str) -> bool:
    import os
    return os.path.exists(path) and os.path.getsize(path) > 0
