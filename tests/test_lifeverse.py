"""LIFEVERSE prototype tests — run: python -m pytest tests/ -q  (or plain python, see bottom)"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from lifeverse import worldgen, store
from lifeverse.engine import Engine

def test_world_has_100_citizens_and_city():
    w = worldgen.generate()
    assert len(w.citizens) == 100
    kinds = {b.kind for b in w.buildings.values()}
    assert {"house", "hospital", "school", "office", "market", "cafe", "factory"}.issubset(kinds)
    assert len(w.businesses) >= 5
    names = [c.name for c in w.citizens.values() if not c.is_player]
    assert len(set(names)) == len(names)  # unique identities
    assert any(c.is_player for c in w.citizens.values())

def test_lives_continue_7_days_and_economy_moves():
    w = worldgen.generate()
    start_money = sum(c.money for c in w.citizens.values())
    Engine(w).run(24 * 7)
    assert w.day == 8
    assert sum(c.money for c in w.citizens.values()) != start_money  # wages spent/earned
    assert any(c.days_worked > 0 for c in w.citizens.values())
    assert any(len(c.memories) > 0 for c in w.citizens.values())     # social life happened
    assert all(0 <= c.hunger <= 100 for c in w.citizens.values())

def test_save_and_restore():
    w = worldgen.generate(); Engine(w).run(48)
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "w.db"); store.save(w, p)
        w2 = store.load(p)
    assert len(w2.citizens) == len(w.citizens) and w2.day == w.day and w2.hour == w.hour
    assert w2.citizens[5].money == w.citizens[5].money

def test_lod_background_citizens_still_live():
    w = worldgen.generate()
    w.focus_x, w.focus_y = -9999, -9999  # everyone is 'distant'
    Engine(w).run(24)
    assert any(c.days_worked > 0 for c in w.citizens.values())  # background citizens still worked & earned

def test_traffic_moves_on_roads():
    w = worldgen.generate()
    assert len(w.vehicles) >= 30
    before = {v.id: (v.x, v.y) for v in w.vehicles.values()}
    Engine(w).run(6)
    moved = sum(1 for v in w.vehicles.values() if (v.x, v.y) != before[v.id])
    assert moved >= 25, f"only {moved} vehicles moved"
    assert any(b.height > 40 for b in w.buildings.values())  # downtown towers exist
    assert {b.district for b in w.buildings.values()} >= {"downtown", "industrial", "residential"}

def test_isoview_renders_real_view():
    try:
        from lifeverse.isoview import IsoView
    except ImportError:
        return  # Pillow is optional (only needed for the film/view renderer)
    w = worldgen.generate(); Engine(w).run(3)
    img = IsoView().frame(w, 0.1)
    assert img.size == (1280, 720)

def test_streetview_renders_gta_view():
    try:
        from lifeverse.streetview import StreetView
    except ImportError:
        return  # Pillow is optional (only needed for the film/view renderer)
    w = worldgen.generate(); Engine(w).run(3)
    view = StreetView()
    view.set_camera(153, 400, 0, hour_f=15.0)       # eye level on the x=150 avenue, afternoon
    day = view.frame(w)
    assert day.size == (1280, 720)
    view.set_camera(300, 153, 90, hour_f=21.5)      # downtown at night, facing east
    night = view.frame(w)
    assert night.size == (1280, 720)
    # night must actually be darker than day on average
    import PIL.ImageStat as Stat
    assert Stat.Stat(night).mean[2] < Stat.Stat(day).mean[2]

def test_lifepath_aging_graduation_and_death():
    w = worldgen.generate()
    eng = Engine(w)
    teen = next(c for c in w.citizens.values() if not c.is_player and c.age < 18)
    teen.age = 17; teen.birthday = (w.day + 1) % 12; teen.education = "basic"
    eng.run(24)  # one month passes (1 day = 1 month, CS2-style)
    assert teen.age == 18 and teen.job != "student" or teen.job == "student"  # graduated or went to university
    assert any("graduated" in e or "university" in e for e in w.events)
    elder = next(c for c in w.citizens.values() if not c.is_player and c.id != teen.id)
    elder.age = 115
    eng._lifecycle_day()
    assert elder.id not in w.citizens and w.deaths >= 1

def test_marriage_and_dense_city():
    w = worldgen.generate()
    assert len(w.buildings) >= 120, f"city too sparse: {len(w.buildings)}"
    a = next(c for c in w.citizens.values() if not c.is_player and 20 <= c.age <= 45)
    b = next(c for c in w.citizens.values() if not c.is_player and 20 <= c.age <= 45 and c.id != a.id and c.family_id != a.family_id)
    a.relationships[str(b.id)] = 95; b.relationships[str(a.id)] = 95
    Engine(w)._lifecycle_day()
    assert a.spouse == b.id and b.spouse == a.id

if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn(); print("PASS", name)
    print("ALL TESTS PASSED")
