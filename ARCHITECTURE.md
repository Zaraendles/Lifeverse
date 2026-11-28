# LIFEVERSE — Complete Architecture
## "Where Virtual Life Never Stops"

## 1. Vision & Honest Scope
A living world simulation, not a scripted game. Citizens are **agents** with needs,
personality, memory and relationships. The world ticks whether or not anyone watches.
v0.1 (this prototype): 1 city, 100 citizens, real simulation core in Python.
The same core scales to a country/planet by adding regions (see §9).

## 2. System Diagram
```
┌─────────────┐   HTTP/JSON    ┌──────────────────┐
│ Godot 4     │ ─────────────▶ │ FastAPI (api.py) │
│ 3D Client   │ ◀───────────── │  REST + /state   │
└─────────────┘                └────────┬─────────┘
┌─────────────┐                         │
│ Web Dashboard│ ───────────────────────┤ (same API)
│ (2D map)    │                         ▼
└─────────────┘                ┌──────────────────┐
                               │ Simulation Core  │
                               │ (lifeverse/*.py) │
                               │  pure stdlib     │
                               └────────┬─────────┘
                                        ▼
                               ┌──────────────────┐
                               │ SQLite (world.db)│
                               │ citizens/buildings│
                               │ businesses/events │
                               └──────────────────┘
```
Rule: **the simulation never depends on Godot or the dashboard.** They are viewers/controllers.
Kill the client — the world keeps living (run `python -m lifeverse.cli run` headless).

## 3. Modules
| Module | File | Job |
|---|---|---|
| Data models | `lifeverse/models.py` | Citizen, Building, Business, World dataclasses |
| World generation | `lifeverse/worldgen.py` | City layout, families, jobs, homes, seeded RNG |
| Brain / behaviour | `lifeverse/brain.py` | Needs → goal → action decisions, social interaction, memory |
| Economy | `lifeverse/economy.py` | Wages, prices (supply/demand), rent, business stock & profit |
| Simulation engine | `lifeverse/engine.py` | Tick loop, clock, weather/seasons, LOD, events |
| Persistence | `lifeverse/store.py` | SQLite save / restore of the *entire* world |
| API | `lifeverse/api.py` | FastAPI: state, citizens, player control, speed, save |
| CLI | `lifeverse/cli.py` | Headless run (Termux), new world, stats — no deps |
| Dashboard | `dashboard/index.html` | Live 2D city map, citizen inspector, player control |
| Godot client | `godot/` | Godot 4 project: builds 3D city from API data, player character |

## 4. The Tick & Time
- 1 tick = 1 in-game hour. Clock: hour → day → season (90 days) → year.
- Day/night is derived from hour (06–18 day, else night) and drives schedules + Godot lighting.
- Weather per day: sunny/rainy/cloudy/storm, season-weighted; affects mood & travel speed.

## 5. Citizen Brain (utility AI, no paid APIs, no LLM needed)
Each detailed citizen every tick:
1. **Perceive** — needs (hunger, energy, social, health, fun), money, time, weather.
2. **Decide** — schedule gives a *default intent* (sleep/work/school/eat/leisure by hour & job),
   needs can override it (very hungry → eat first; exhausted → sleep; sick → hospital).
   Personality (Big-Five-style traits 0–1) biases choices: high sociability → visit friends,
   high ambition → work overtime, high kindness → help others.
3. **Act** — move toward target building (grid movement), then perform: work (earn, produce),
   eat (buy food → business stock/money move), socialise (relationship + memory), rest, etc.
4. **Remember** — important interactions append a memory (who, what, day, feeling). Memories
   decay slowly; strong ones persist and bias future social choices.

Relationships: every pair that interacts gains/loses affinity (-100..100). Thresholds name the
bond: stranger → acquaintance → friend → close friend / rival. Families start bonded.

## 6. Economy
- Jobs pay a daily wage by role (doctor > teacher > clerk > worker...), paid at work-end.
- Businesses hold stock & cash; citizens buy food/goods → stock↓ cash↑.
- **Supply/demand:** daily price update — low stock ⇒ price↑, surplus ⇒ price↓ (clamped).
- Citizens pay rent weekly by home type; if money < 0 they take extra shifts / cheaper food.
- Property: homes have a price (base × district factor); player can buy via API when affordable.

## 7. Performance — LOD Simulation (the key to thousands)
Distance is measured from the **focus point** (player position, or city centre headless):
- **LOD-0 Detailed** (≤ 120 units): full brain, movement step-by-step, social interactions.
- **LOD-1 Standard** (≤ 300): brain every tick, movement teleports in larger steps.
- **LOD-2 Background** (> 300): no per-frame movement; schedule state + needs updated in
  aggregate, economy/social resolved statistically. When a citizen re-enters LOD-0/1,
  their state is already consistent — they were never "frozen", just cheaper.
Tick cost therefore scales with *nearby* population, not total population.

## 8. Persistence
SQLite tables: `meta` (clock/weather/season/rng state), `citizens`, `buildings`,
`businesses`, `events` (world event log). Full save/restore verified by tests.
Autosave every in-game day in API/CLI run mode.

## 9. Scaling to Country / Planet (future, architecture-ready)
- World = list of **Regions** (city = 1 region). Each region ticks independently with LOD-2
  aggregation for inactive regions; citizens migrate between regions via travel jobs/events.
- Engine already isolates region state in `World` (buildings/citizens carry `region` field = "nova").
- Shard by region → multiple processes behind the same FastAPI gateway.

## 10. Tech Choices (all free / open source)
Godot 4 (MIT), Python 3 stdlib core (zero-install on Termux), FastAPI+Uvicorn (optional,
only for API), SQLite (built into Python). No paid APIs anywhere.

## 11. Roadmap
- **v0.1 (done)** — this prototype: 100 citizens, 1 city, economy, relationships, day/night,
  weather/seasons, LOD, SQLite, FastAPI, dashboard, Godot client skeleton wired to API.
- v0.2 — Godot: interiors, vehicles/traffic on roads, citizen name labels, dialogue UI.
- v0.3 — Life events: marriage, children, ageing/death & inheritance, school progression.
- v0.4 — Player jobs/career ladder, house building, own business.
- v1.0 — Second city + inter-city travel (region system), 1,000+ citizens.
