"""LIFEVERSE data models — pure dataclasses, no dependencies."""
from __future__ import annotations
from dataclasses import dataclass, field, asdict

PERSONALITY_KEYS = ("sociability", "ambition", "kindness", "curiosity", "discipline")

@dataclass
class Citizen:
    id: int
    name: str
    age: int
    gender: str
    family_id: int
    home_id: int
    job: str = "unemployed"
    workplace_id: int = -1
    money: float = 100.0
    x: float = 0.0
    y: float = 0.0
    # needs 0..100 (100 = fully satisfied)
    hunger: float = 80.0
    energy: float = 90.0
    social: float = 70.0
    health: float = 90.0
    fun: float = 70.0
    personality: dict = field(default_factory=dict)
    state: str = "idle"          # sleep/work/eat/social/travel/rest/hospital/school/leisure
    target_id: int = -1          # building being travelled to
    path: list = field(default_factory=list)   # street-route waypoints to the target
    path_for: int = -999         # building id the current path was built for
    relationships: dict = field(default_factory=dict)  # citizen_id(str) -> -100..100
    memories: list = field(default_factory=list)       # [{day, text, feeling}]
    is_player: bool = False
    region: str = "nova"
    lod: int = 0
    days_worked: int = 0
    # --- lifepath (Cities: Skylines II style) ---
    education: str = "basic"   # uneducated / poor / basic / good / high
    birthday: int = 0          # month offset 0..11 — ages +1 year on that month-day
    spouse: int = -1

    @property
    def life_stage(self) -> str:
        return "child" if self.age < 13 else "teen" if self.age < 18 else "adult" if self.age < 65 else "senior"

    @property
    def happiness(self) -> float:
        return round((self.hunger + self.energy + self.social + self.health + self.fun) / 5, 1)

    def remember(self, day: int, text: str, feeling: float):
        self.memories.append({"day": day, "text": text, "feeling": feeling})
        if len(self.memories) > 40:  # keep strongest + newest
            self.memories = sorted(self.memories, key=lambda m: abs(m["feeling"]))[-20:] + self.memories[-20:]

    def bond_name(self, other_id: int) -> str:
        v = self.relationships.get(str(other_id), 0)
        return ("close friend" if v >= 60 else "friend" if v >= 30 else
                "acquaintance" if v >= 10 else "rival" if v <= -30 else "stranger")

@dataclass
class Building:
    id: int
    kind: str        # house/apartment/hospital/school/office/market/cafe/factory/cityhall/park
    name: str
    x: float
    y: float
    price: float = 0.0      # property price (homes)
    rent: float = 0.0       # weekly rent (homes)
    owner_id: int = -1
    region: str = "nova"
    height: float = 8.0     # metres — downtown towers are tall, houses low
    district: str = "residential"  # downtown/commercial/industrial/residential/park

@dataclass
class Vehicle:
    id: int
    kind: str = "car"       # car / bus / taxi / truck
    x: float = 0.0
    y: float = 0.0
    axis: str = "h"         # travelling horizontally or vertically along a road
    direction: int = 1      # +1 / -1 along the axis
    speed: float = 9.0      # units per sub-step
    color: str = "#c0392b"
    stopped: int = 0        # ticks remaining at a bus stop / traffic light
    active: bool = True     # traffic demand: not every vehicle is out at 3am

@dataclass
class Business:
    id: int
    building_id: int
    name: str
    kind: str               # market/cafe/factory/office
    stock: float = 100.0
    cash: float = 1000.0
    price: float = 10.0     # unit price, moves with supply/demand
    base_price: float = 10.0

@dataclass
class World:
    tick: int = 0
    day: int = 1
    hour: int = 7
    season: str = "spring"
    weather: str = "sunny"
    citizens: dict = field(default_factory=dict)   # id -> Citizen
    buildings: dict = field(default_factory=dict)  # id -> Building
    businesses: dict = field(default_factory=dict) # id -> Business
    vehicles: dict = field(default_factory=dict)   # id -> Vehicle
    events: list = field(default_factory=list)     # world event log (strings)
    focus_x: float = 250.0
    focus_y: float = 250.0
    city_name: str = "Nova Town"
    region: str = "nova"
    births: int = 0
    deaths: int = 0

    @property
    def is_day(self) -> bool:
        return 6 <= self.hour < 19

    def log(self, text: str):
        self.events.append(f"Day {self.day} {self.hour:02d}:00 — {text}")
        if len(self.events) > 300:
            self.events = self.events[-300:]

    def to_summary(self) -> dict:
        cs = list(self.citizens.values())
        return {
            "city": self.city_name, "day": self.day, "hour": self.hour,
            "season": self.season, "weather": self.weather, "is_day": self.is_day,
            "population": len(cs),
            "avg_happiness": round(sum(c.happiness for c in cs) / max(1, len(cs)), 1),
            "avg_money": round(sum(c.money for c in cs) / max(1, len(cs)), 1),
            "total_business_cash": round(sum(b.cash for b in self.businesses.values()), 1),
            "vehicles_on_road": sum(1 for v in self.vehicles.values() if v.active),
            "births": self.births, "deaths": self.deaths,
            "events": self.events[-15:],
        }
