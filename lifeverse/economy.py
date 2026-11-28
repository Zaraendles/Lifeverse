"""Economy: wages, purchases, rent, supply & demand prices."""
from __future__ import annotations
WAGES = {"doctor":220,"nurse":120,"teacher":110,"clerk":90,"manager":160,"shopkeeper":100,
         "cook":85,"waiter":70,"worker":80,"engineer":150,"officer":130,"student":0,"unemployed":0}

def pay_wage(world, citizen):
    wage = WAGES.get(citizen.job, 0)
    if wage:
        citizen.money += wage
        citizen.days_worked += 1
    return wage

def buy(world, citizen, business, units: float, rng) -> bool:
    """Citizen buys from a business. Money/stock actually move."""
    cost = business.price * units
    if citizen.money < cost or business.stock < units:
        return False
    citizen.money -= cost
    business.stock -= units
    business.cash += cost
    return True

def daily_price_update(world):
    """Supply & demand: scarce stock -> higher price, surplus -> lower."""
    for b in world.businesses.values():
        if b.stock < 40:
            b.price = min(b.base_price * 1.8, b.price * 1.08)
        elif b.stock > 160:
            b.price = max(b.base_price * 0.6, b.price * 0.94)
        # restock by 'producing'/ordering, paid from business cash
        if b.stock < 120:
            order = 40.0
            cost = order * b.base_price * 0.5
            if b.cash >= cost:
                b.cash -= cost; b.stock += order

def weekly_rent(world):
    total = 0.0
    for c in world.citizens.values():
        if c.age >= 18:
            home = world.buildings.get(c.home_id)
            if home and home.owner_id != c.id:
                share = home.rent  # head-of-family simplification: adults each pay share/2
                pay = min(c.money, share / 2)
                c.money -= pay; total += pay
    if total:
        world.log(f"Weekly rent collected across the city: ${total:.0f}")
