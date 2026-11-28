# 🌍 LIFEVERSE — Where Virtual Life Never Stops

**This is not a game.** There are no levels, no scores, no winning. LIFEVERSE is a
*living-world simulation* — a small digital twin of a real city, in the spirit of a
city simulator's realism but with the focus on **life itself**: 100 citizens with names,
families, personalities, homes, jobs and memories live in a city of districts, avenues
and traffic — waking, working, eating, socialising, earning and spending —
**whether you watch them or not.** You don't "play" LIFEVERSE. You *live in it*,
or simply watch a world live.

## v0.6 — GTA VIEW (street level, like the user asked: "look like GTA 6")
No more picture-book camera. The view drops to **eye level, inside the city**:
- 🎮 **Godot client is now a real street-level 3D world** — the same live simulation,
  but you stand on the sidewalk: buildings tower over you with window facades that
  **glow at night** (a separate emission texture lights the windows after dark),
  roads have sidewalks and curbs, streetlights switch on at dusk, cars carry
  headlights and taillights, citizens walk with a gentle bob, and the sky and
  sun follow the simulation clock from dawn to a lit-up night.
- 🚶 **WALK mode** — eye height ~1.7 m, WASD + mouse look: walk the avenues yourself.
- 🚗 **DRIVE mode** — a chase camera behind a real simulation car (press **E** for
  the next car); your citizen rides along through rush hour.
- 🕊️ **FLY mode** — the old overview camera, kept as a fallback.
- 🎬 **Demo film** (`python3 make_demo6.py` + ffmpeg) — a true-perspective Python
  preview renderer (`lifeverse/streetview.py`, pinhole camera, not isometric):
  a drive down the avenue at 15:00, a turn at the crossing, and a cruise through
  the downtown canyon as sunset falls and the windows light up. The film is a
  preview render of the viewpoint; the playable 3D is the Godot client.

## v0.4 — Lifepath update (modelled on Cities: Skylines II's citizen simulation)
Studied from CS2's dev diaries & wiki, rebuilt in LIFEVERSE's own engine:
- 👶➡️⚰️ **Full lifepath** — birth, school, graduation, first job, marriage, retirement at 65,
  old age and death; family members grieve and remember. New babies are born and new
  families move in, so the city never empties.
- 🎓 **Education shapes careers** — 5 education levels; university graduates become doctors,
  engineers, managers; others take service/industrial jobs (exactly CS2's model).
- 🗓️ **Compressed time** — 1 day = 1 month (CS2 does the same), a season lasts 3 days,
  a year 12: you can watch a whole life in minutes.
- 🏙️ **A denser, realer city** — 150 buildings fill the blocks; downtown has a true skyline.
- ❄️🌧️ **Seasons & weather you can see** — snow-covered roofs and snowfall in winter,
  autumn colours, rain streaks; citizens choose indoor leisure when it rains.
- 🚦 **Traffic demand** — 60 vehicles exist, but only ~10 are out at 3am and ~55 at rush hour.

## v0.3 — REAL VIEW
- 🏙️ **Isometric 3D city view** (`lifeverse/isoview.py`) — the simulation filmed as a real
  3D-looking city: shaded towers with windows that light up at night, houses, avenues with
  moving cars and headlight glow, parks with trees, tiny citizens walking, moon & sun.
  The new demo film (`python3 make_demo3.py` + ffmpeg) is rendered with it — still 100%
  the real simulation underneath, never a staged animation.

## v0.2 — Realism update
- 🏙️ **Districts & skyline** — downtown office towers (up to ~75 m), residential blocks,
  a commercial centre and an industrial zone; every building has a real height
- 🚗 **Living traffic** — 35 vehicles (cars, buses, taxis, trucks) drive the avenue grid,
  slow down in congestion, turn at intersections; buses stop for passengers; rush hours at 08:00 & 17:00
- 🌳 Parks with trees, asphalt roads with lane markings (dashboard, demo & Godot)
- 🎮 Godot 4 client: procedural window facades lit at night, rooftops, roads, moving 3D cars

Full design: [ARCHITECTURE.md](ARCHITECTURE.md)

## What's real in v0.1 (not a mockup)
- ✅ 100 unique citizens, families, Big-Five-style personalities, relationship scores, memories
- ✅ Daily schedules + needs-driven brain (hunger/energy/health can override the schedule)
- ✅ City: houses, apartments, hospital, school, offices, markets, cafes, factory, city hall, park
- ✅ Economy: daily wages, real purchases (money & stock move), weekly rent, supply/demand prices
- ✅ Day/night cycle, seasons (90 days), weather — all affect behaviour
- ✅ LOD simulation: detailed near the player, cheap-but-alive in the background
- ✅ Whole world saves/restores in SQLite
- ✅ Player citizen: move, take a job, buy a house (API + dashboard + Godot)
- ✅ Random life events: promotions, illness, festivals…

## Run it (Termux / any Python 3, zero dependencies for the core)
```bash
cd lifeverse
python3 -m lifeverse.cli new      # create the world
python3 -m lifeverse.cli run 168  # live 7 in-game days, headless
python3 -m lifeverse.cli stats    # see what your citizens did
```

## Run the dashboard + API
```bash
pip install fastapi uvicorn
uvicorn lifeverse.api:app --port 8900
# open http://127.0.0.1:8900  → live city map, click citizens, WASD moves you
```

## Run the 3D world (Godot 4)
1. Start the API above. 2. Open the `godot/` folder in Godot 4.x. 3. Press Play.
The city, citizens and day/night sun are all built from the live simulation.

**Controls (v0.6 GTA View):**
- **1** — Walk mode: eye level (~1.7 m), **WASD** to walk, **mouse** to look, **Shift** to hurry
- **2** — Drive mode: ride behind a simulation car, **E** switches to the next car
- **3** — Fly mode: free camera (**WASD** + **Q/E** down/up, mouse look, **Shift** = fast)
- **Esc** — release the mouse · click the window to capture it again

## Tests
```bash
python3 tests/test_lifeverse.py   # or: python3 -m pytest tests/ -q
```

## Roadmap
v0.2 Godot interiors + vehicles/traffic + dialogue UI · v0.3 marriage, children, ageing ·
v0.4 player career & business ownership · v1.0 second city, 1,000+ citizens (region system —
already prepared in the architecture).

## v0.5 — Street Level (built by studying CS2 gameplay on YouTube)
Close-up camera like the gameplay videos: sidewalks along every street, traffic
lights cycling at intersections, parked cars lining the roads, shop signs
(MARKET / CAFE / OFFICE / FACTORY), and people big enough to see living their day.
Film: `python3 make_demo4.py`.

## v0.6 — GTA View + street-path walking
True eye-level perspective renderer (`lifeverse/streetview.py`): stand on the
avenue and watch the city live around you — day, dusk, night, streetlights,
headlights, shop signs. Film: `python3 make_demo6.py`. Citizens now walk along
streets and sidewalks to their destinations instead of cutting across blocks.
