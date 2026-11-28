"""World generation: one small realistic city + 100 citizens with families."""
from __future__ import annotations
import random
from .models import Citizen, Building, Business, World, Vehicle, PERSONALITY_KEYS

STREETS = [50, 150, 250, 350, 450]  # road grid lines (both axes) — traffic runs on these
CAR_COLORS = ["#c0392b", "#2980b9", "#ecf0f1", "#2c3e50", "#f39c12", "#27ae60", "#8e44ad", "#95a5a6"]

FIRST_M = ["Arif","Rahim","Tanvir","Nabil","Sakib","Imran","Farhan","Hasan","Rifat","Shakib","Omar","Yusuf","Karim","Bilal","Tariq","Adnan","Rasel","Milon","Sumon","Rakib","James","Liam","Noah","Lucas","Ethan","Mason","Logan","Henry","Leo","Hugo"]
FIRST_F = ["Ayesha","Fatima","Nusrat","Priya","Sharmin","Tania","Ruma","Sadia","Farhana","Mim","Aisha","Maryam","Zara","Layla","Nora","Emma","Olivia","Ava","Sophia","Mia","Ella","Grace","Chloe","Lily","Ruby","Ivy","Rina","Dina","Lina","Sara"]
LAST = ["Khan","Rahman","Ahmed","Hossain","Islam","Chowdhury","Sarker","Das","Roy","Karim","Smith","Johnson","Brown","Taylor","Wilson","Davies","Evans","Thomas","Roberts","Walker","Wright","Thompson","White","Hughes","Edwards","Green","Hall","Wood","Harris","Martin","Clarke"]

JOBS = [  # job, workplace kind, daily wage
    ("doctor", "hospital", 220), ("nurse", "hospital", 120),
    ("teacher", "school", 110),
    ("clerk", "office", 90), ("manager", "office", 160),
    ("shopkeeper", "market", 100), ("cook", "cafe", 85), ("waiter", "cafe", 70),
    ("worker", "factory", 80), ("engineer", "factory", 150),
    ("officer", "cityhall", 130),
]

def _personality(rng):
    return {k: round(rng.uniform(0.1, 0.95), 2) for k in PERSONALITY_KEYS}

def generate(seed: int = 42, population: int = 100) -> World:
    rng = random.Random(seed)
    w = World()
    bid = 0
    def add_building(kind, name, x, y, price=0, rent=0):
        nonlocal bid
        b = Building(id=bid, kind=kind, name=name, x=x, y=y, price=price, rent=rent)
        w.buildings[bid] = b; bid += 1; return b

    # --- City layout on a 500x500 grid, roads every 100 units ---
    homes = []
    for i in range(30):  # residential blocks
        x = 40 + (i % 6) * 85 + rng.uniform(-8, 8)
        y = 40 + (i // 6) * 85 + rng.uniform(-8, 8)
        apt = i % 3 == 0
        b = add_building("apartment" if apt else "house",
                         f"{'Sunrise Apartments' if apt else 'Family House'} {i+1}", x, y,
                         price=rng.uniform(30000, 90000) if not apt else rng.uniform(15000, 40000),
                         rent=rng.uniform(60, 120) if apt else rng.uniform(90, 180))
        homes.append(b)
    services = {}
    for kind, name, x, y in [
        ("hospital", "Nova General Hospital", 250, 60), ("school", "Nova High School", 90, 250),
        ("office", "Nova Tech Offices", 410, 120), ("market", "Nova Central Market", 250, 250),
        ("cafe", "River Cafe", 330, 330), ("factory", "Nova Factory", 430, 430),
        ("cityhall", "City Hall", 160, 410), ("park", "Central Park", 250, 400),
        ("market", "Westside Grocery", 70, 430), ("cafe", "Morning Brew Cafe", 120, 90),
    ]:
        services.setdefault(kind, []).append(add_building(kind, name, x, y))

    # --- Businesses attached to commercial buildings ---
    biz_specs = [("market", "Nova Central Market", "Nova Central Market", 12),
                 ("market", "Westside Grocery", "Westside Grocery", 9),
                 ("cafe", "River Cafe", "River Cafe", 15), ("cafe", "Morning Brew Cafe", "Morning Brew Cafe", 14),
                 ("factory", "Nova Factory", "Nova Factory Goods", 25),
                 ("office", "Nova Tech Offices", "Nova Tech Services", 40)]
    for i, (kind, building_name, name, price) in enumerate(biz_specs):
        bld = next(b for b in w.buildings.values() if b.name == building_name)
        w.businesses[i] = Business(id=i, building_id=bld.id, name=name, kind=kind,
                                     stock=rng.uniform(80, 140), price=float(price), base_price=float(price))

    # --- Citizens in families ---
    cid = 0
    fam = 0
    used_names = set()
    def new_name(gender):
        pool = FIRST_M if gender == "M" else FIRST_F
        for _ in range(200):
            n = f"{rng.choice(pool)} {rng.choice(LAST)}"
            if n not in used_names:
                used_names.add(n); return n
        return f"Citizen {cid}"

    while cid < population:
        fam_size = min(rng.choice([1, 2, 2, 3, 4]), population - cid)
        home = rng.choice(homes)
        for j in range(fam_size):
            gender = rng.choice("MF")
            age = rng.randint(22, 55) if j < 2 else rng.randint(6, 20)
            edu = ("uneducated" if age < 12 else "poor" if age < 16 else
                   rng.choices(["basic", "good", "high", "poor"], weights=[4, 3, 2, 1])[0] if age >= 18 else "basic")
            c = Citizen(id=cid, name=new_name(gender), age=age, gender=gender,
                        family_id=fam, home_id=home.id, x=home.x, y=home.y,
                        money=round(rng.uniform(80, 600), 1), personality=_personality(rng),
                        education=edu, birthday=rng.randint(0, 11))
            if age >= 18:
                job, wkind, _wage = rng.choice(JOBS)
                c.job = job
                c.workplace_id = rng.choice(services[wkind]).id
            elif age >= 6:
                c.job = "student"; c.workplace_id = services["school"][0].id
            w.citizens[cid] = c; cid += 1
        fam += 1

    # family bonds + a few friendships
    by_fam = {}
    for c in w.citizens.values():
        by_fam.setdefault(c.family_id, []).append(c)
    for members in by_fam.values():
        for a in members:
            for b in members:
                if a.id != b.id:
                    a.relationships[str(b.id)] = 80
    for c in w.citizens.values():
        for _ in range(2):
            other = rng.choice(list(w.citizens.values()))
            if other.id != c.id:
                c.relationships[str(other.id)] = rng.randint(15, 45)

    # --- Density pass: fill the blocks so it reads as a real city, not empty lots ---
    blocks = [(60, 140), (160, 240), (260, 340), (360, 440)]
    n_filler = 0
    for bx0, bx1 in blocks:
        for by0, by1 in blocks:
            for gx in range(bx0 + 8, bx1 - 4, 27):
                for gy in range(by0 + 8, by1 - 4, 27):
                    x, y = gx + rng.uniform(-4, 4), gy + rng.uniform(-4, 4)
                    if any(abs(b.x - x) < 17 and abs(b.y - y) < 17 for b in w.buildings.values()):
                        continue
                    downtown = x > 300 and y < 210
                    industrial = x > 300 and y > 300
                    kind = ("office" if rng.random() < 0.6 else "apartment") if downtown else \
                           ("factory" if rng.random() < 0.45 else "house") if industrial else \
                           rng.choices(["house", "apartment", "cafe"], weights=[6, 3, 1])[0]
                    add_building(kind, f"{kind.title()} Block {n_filler+1}", x, y,
                                 price=rng.uniform(12000, 60000), rent=rng.uniform(50, 130))
                    n_filler += 1
                    if len(w.buildings) >= 150: break
                if len(w.buildings) >= 150: break
            if len(w.buildings) >= 150: break
        if len(w.buildings) >= 150: break

    # --- Realism pass: building heights + districts (downtown towers, industrial zone...) ---
    for b in w.buildings.values():
        downtown = b.x > 300 and b.y < 210
        if b.kind == "office":
            b.height = rng.uniform(35, 75) if downtown else rng.uniform(15, 30); b.district = "downtown" if downtown else "commercial"
        elif b.kind == "apartment":
            b.height = rng.uniform(18, 34); b.district = "residential"
        elif b.kind == "hospital":
            b.height = 24; b.district = "commercial"
        elif b.kind == "factory":
            b.height = 12; b.district = "industrial"
        elif b.kind in ("market", "cafe", "school", "cityhall"):
            b.height = rng.uniform(9, 15); b.district = "commercial"
        elif b.kind == "park":
            b.height = 0; b.district = "park"
        else:
            b.height = rng.uniform(6, 9); b.district = "residential"

    # --- Traffic: cars, buses, taxis, trucks driving on the street grid ---
    vid = 0
    fleet = [("car", 44), ("bus", 6), ("taxi", 5), ("truck", 5)]
    for kind, count in fleet:
        for _ in range(count):
            axis = rng.choice("hv")
            road = rng.choice(STREETS)
            pos = rng.uniform(10, 490)
            v = Vehicle(id=vid, kind=kind,
                        x=pos if axis == "h" else road, y=road if axis == "h" else pos,
                        axis=axis, direction=rng.choice([1, -1]),
                        speed=rng.uniform(7, 11) if kind != "bus" else 6.5,
                        color="#f1c40f" if kind == "taxi" else "#16a085" if kind == "bus" else rng.choice(CAR_COLORS))
            w.vehicles[vid] = v; vid += 1

    # Player = citizen 0, placed at city centre
    p = w.citizens[0]
    p.is_player = True; p.name = "Player (You)"; p.x, p.y = 250.0, 250.0
    w.focus_x, w.focus_y = p.x, p.y
    w.log(f"{w.city_name} founded with {population} citizens in {fam} families.")
    return w
