"""Headless CLI — runs the living world with ZERO dependencies (perfect for Termux).
Usage:
  python -m lifeverse.cli new            # create a fresh world (100 citizens)
  python -m lifeverse.cli run 168        # simulate 168 hours (7 days), autosaving
  python -m lifeverse.cli stats          # print world summary + richest/happiest citizens
"""
from __future__ import annotations
import sys
from . import worldgen, store
from .engine import Engine

DB = "world.db"

def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    cmd = argv[0] if argv else "stats"
    if cmd == "new":
        w = worldgen.generate()
        store.save(w, DB)
        print(f"🌍 New world created: {w.city_name} — {len(w.citizens)} citizens, "
              f"{len(w.buildings)} buildings, {len(w.businesses)} businesses, {len(w.vehicles)} vehicles. Saved to {DB}")
        return
    if not store.exists(DB):
        print("No world yet. Run: python -m lifeverse.cli new"); return
    w = store.load(DB)
    eng = Engine(w)
    if cmd == "run":
        ticks = int(argv[1]) if len(argv) > 1 else 24
        eng.run(ticks)
        store.save(w, DB)
        s = w.to_summary()
        print(f"⏩ Simulated {ticks}h → Day {s['day']} {s['hour']:02d}:00, {s['season']}, {s['weather']}")
        print(f"   Population {s['population']} · Avg happiness {s['avg_happiness']} · Avg money ${s['avg_money']}")
        for e in s["events"][-5:]: print("  •", e)
    elif cmd == "stats":
        s = w.to_summary()
        print(f"🏙️ {s['city']} — Day {s['day']}, {s['hour']:02d}:00, {s['season']}, {s['weather']} "
              f"({'day' if s['is_day'] else 'night'})")
        print(f"   Population {s['population']} · Avg happiness {s['avg_happiness']} · "
              f"Avg money ${s['avg_money']} · Business cash ${s['total_business_cash']}")
        top = sorted(w.citizens.values(), key=lambda c: -c.money)[:5]
        print("   Richest:", ", ".join(f"{c.name} (${c.money:.0f}, {c.job})" for c in top))
        friends = [(c, max([int(v) for v in c.relationships.values()] or [0])) for c in w.citizens.values()]
        print("   Strongest bond:", max(friends, key=lambda t: t[1])[0].name)
        for e in s["events"][-8:]: print("  •", e)

if __name__ == "__main__":
    main()
