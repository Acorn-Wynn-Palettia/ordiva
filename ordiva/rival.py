"""Opponent commander. Only public sites, own accounts and current sensors inform orders."""

from .cards import FEE, Invalid
from .world import BLUEPRINTS, FULL, PRICES, capital, dist, pos, sight


def issue(sim, op, **fields):
    """Ordinary commands can be refused, e.g. a dock filled since the last survey."""
    try:
        sim.command({"op": op, **fields})
        return True
    except Invalid:
        return False


def afford(room, price, reserve=0):
    return room["credit"] >= reserve + price.get("credit", 0) and all(
        room[k] >= price.get(k, 0) for k in ("wood", "alloy")
    )


def build(sim, room, kind, card, reserve=0):
    if not afford(room, BLUEPRINTS[kind], reserve):
        return False
    if card and sim.team["chips"] < FEE:
        if not afford(room, PRICES["chips"], reserve + BLUEPRINTS[kind]["credit"]):
            return False
        if not issue(sim, "chips", room=room["id"]):
            return False
    # Keep the dock open. Workers start facing the nearby deposits, weapons
    # cover the west approach, and the forge belongs behind the core.
    x, y = pos(room)
    dx, dy = {
        "miner": (-2, -1),
        "balance": (2, -1),
        "logger": (-1, 2),
        "sentry": (-3, 0),
        "foundry": (2, 2),
    }.get(card, (-2, 1))
    candidates = [
        (a, b)
        for a in range(x - 3, x + 4)
        for b in range(y - 3, y + 4)
        if 1 < dist((a, b), (x, y)) <= 3
    ]
    for a, b in sorted(candidates, key=lambda p: dist(p, (x + dx, y + dy))):
        if kind in ("tower", "forge") and (a == room["cx"] or b == room["cy"]):
            continue
        if (a, b) not in sim.blocks and issue(sim, "build", x=a, y=b, kind=kind, card=card):
            return True
    return False


def order(sim, guard, action, target):
    return issue(sim, "order", id=guard["id"], action=action, x=target["x"], y=target["y"])


def govern(sim, room, own, enemies, forward):
    home = room["id"]
    army = [u for u in own if u["home"] == home]
    workers = [u["cards"][0] for u in army if u["kind"] == "worker"]
    guards = [u for u in army if u["kind"] == "guard"]
    core = sim.units[room["core"]]
    under_attack = [e for e in enemies if dist(pos(e), pos(room)) <= 8]
    tower = any(u["kind"] == "tower" for u in army)
    if not any(k in workers for k in ("miner", "balance")):
        build(sim, room, "worker", "balance" if forward else "miner")
        return
    if under_attack:
        if core["hp"] < BLUEPRINTS["core"]["hp"] - 30 and room["credit"] >= 40:
            issue(sim, "repair", id=core["id"])
        for guard in guards:
            if guard["order"] or guard["mode"] != "main":
                issue(sim, "mode", id=guard["id"], mode="main")
        if not tower and build(sim, room, "tower", "sentry"):
            return
        if len(guards) < 2 and build(sim, room, "guard", "patrol", reserve=15):
            return
    if "logger" not in workers and "balance" not in workers:
        build(sim, room, "worker", "logger", reserve=12)
        return
    if not tower and build(sim, room, "tower", "sentry", reserve=18):
        return
    if not forward and not any(u["kind"] == "forge" for u in army):
        if build(sim, room, "forge", "foundry", reserve=55):
            return
    if under_attack:
        return

    site = sim.g["rooms"]["0,0"]
    foothold = any(u["kind"] == "core" and u["home"] == site["id"] for u in own)
    contested = any(u["kind"] == "core" and u["home"] == site["id"] for u in enemies)
    # A scout uses an ordinary round trip, then spends its own base's charter.
    # A visible enemy settlement changes the objective to breaching it.
    if not forward and not foothold and not contested:
        if not guards:
            build(sim, room, "guard", "patrol", reserve=40)
            return
        scout = guards[0]
        if dist(pos(scout), pos(site)) <= 2:
            if afford(room, PRICES["expand"], 30) and issue(
                sim, "expand", room=site["id"], id=scout["id"]
            ):
                issue(sim, "mode", id=scout["id"], mode="main")
            return
        if scout["fuel"] < FULL and (not scout["order"] or scout["status"] == "watching"):
            issue(sim, "supply", id=scout["id"])
        if not scout["order"] or scout["status"] in ("trafficWait", "noPath", "watching"):
            for dx, dy in ((0, 0), (1, 0), (0, -1), (0, 1), (2, 0)):
                if order(sim, scout, "move", {"x": site["x"] + dx, "y": site["y"] + dy}):
                    break
            else:
                # A long detour may exceed the round-trip reserve. Approach in
                # combat formation, then top up from the core for the last step.
                order(sim, scout, "assault", site)
        return

    # Keep a defender at the capital. Launch from a solvent economy and
    # reinforce the nearer front when a hostile base comes into view.
    target = site if contested else sim.g["rooms"][capital(sim.g, "me")]
    if len(guards) < (3 if forward else 4) and tower:
        build(sim, room, "guard", "patrol", reserve=75)
    ready = [u for u in guards if not u["order"] and dist(pos(u), pos(room)) <= 4]
    if len(ready) < (2 if forward else 3) or room["credit"] < 60:
        return
    for guard in ready[-2:]:
        if guard["fuel"] < FULL:
            issue(sim, "supply", id=guard["id"])
        order(sim, guard, "assault", target)


def manage(sim):
    if sim.g["tick"] % 4 != 1:
        return
    live = sight(sim.g, sim.side)
    own = [u for u in sim.units.values() if u["side"] == sim.side]
    enemies = [u for u in sim.units.values() if u["side"] != sim.side and pos(u) in live]
    for u in own:
        if u["kind"] == "core":
            room = sim.room(u["home"])
            govern(sim, room, own, enemies, u["home"] != capital(sim.g, sim.side))
