"""A colony commander. Read own ledgers and visible contacts, issue normal commands."""

from .cards import FEE, Invalid
from .world import BLUEPRINTS, DEPLOY_REACH, FULL, PRICES, capital, dist, pos, sight

# These are commander settings. The world has just one economy and clock.
CADENCE = {"easy": 8, "normal": 4, "hard": 2}
MEMORY = {"easy": 0, "normal": 24, "hard": 120}


def observe(sim, live):
    """Record sightings, never target IDs or hidden orders. Re-scouting clears stale reports."""
    tick = sim.g["tick"]
    plan = sim.team["strategy"]
    cutoff = tick - MEMORY[sim.g["difficulty"]]
    enemies = [u for u in sim.units.values() if u["side"] != sim.side and pos(u) in live]
    reports = [note for note in plan["reports"] if note["tick"] >= cutoff and pos(note) not in live]
    reports.extend(dict(kind=u["kind"], x=u["x"], y=u["y"], tick=tick) for u in enemies)
    plan["reports"] = reports[-24:]
    return enemies


def issue(sim, op, **fields):
    """A full dock, a depleted mine or a rival at a flag can foil a plan."""
    try:
        sim.command({"op": op, **fields})
        return True
    except Invalid:
        return False


def afford(room, price, reserve=0):
    return room["credit"] >= reserve + price.get("credit", 0) and all(
        room[k] >= price.get(k, 0) for k in ("wood", "alloy")
    )


def build(sim, room, kind, card, reserve=0, *, sortie=None):
    if not afford(room, BLUEPRINTS[kind], reserve) or card and room["chips"] < FEE:
        return False
    # Leave the dock and the main east-west corridor open.
    x, y = pos(room)
    dx, dy = {"miner": (-2, -1), "balance": (2, -1), "logger": (-1, 2), "sentry": (-3, 0)}.get(
        card, (2, 2) if kind == "forge" else (-2, 1)
    )
    aim = (x + dx, y + dy)
    if sortie:
        relay, target = sortie
        x, y = pos(relay)
        aim = pos(target)
    candidates = [
        (a, b)
        for a in range(x - DEPLOY_REACH, x + DEPLOY_REACH + 1)
        for b in range(y - DEPLOY_REACH, y + DEPLOY_REACH + 1)
        if (0 if sortie else 1) < dist((a, b), (x, y)) <= DEPLOY_REACH
        and sim.rid((a, b)) == room["id"]
    ]
    for a, b in sorted(candidates, key=lambda p: dist(p, aim)):
        if kind in ("tower", "forge") and (a == room["cx"] or b == room["cy"]):
            continue
        if (a, b) in sim.blocks:
            continue
        try:
            uid = sim.command(dict(op="build", x=a, y=b, kind=kind, card=card))
        except Invalid:
            continue
        if sortie:
            order(sim, sim.units[uid], "assault", target)
        return True
    return False


def order(sim, guard, action, target):
    return issue(sim, "order", id=guard["id"], action=action, x=target["x"], y=target["y"])


def run_industry(sim, room, workers, forward):
    """A stranded colony can issue manual gathering orders until it can afford a card."""
    if not room["autoChips"]:
        issue(sim, "chips", room=room["id"], auto=True)
    if not workers:
        card = ("balance" if forward else "miner") if room["chips"] >= FEE else None
        build(sim, room, "worker", card)
        return False
    if room["chips"] < FEE and not room["chipTicks"] and afford(room, PRICES["chips"], 30):
        issue(sim, "chips", room=room["id"])
    for worker in workers:
        if worker["cards"][0]:
            continue
        if room["chips"] >= FEE and issue(sim, "load", id=worker["id"], port=0, card="balance"):
            continue
        wood = room["credit"] >= 100 and room["wood"] < 4
        action, resource = ("fell", "tree") if wood else ("mine", "crystal")
        if (worker["order"] or {}).get("action") == action and worker["status"] not in (
            "noNode",
            "noPath",
        ):
            continue
        nodes = [
            p
            for p, t in sim.tiles.items()
            if t["kind"] == resource
            and sim.rid(p) == room["id"]
            and dist(pos(worker), p) <= BLUEPRINTS["worker"]["sight"]
            and t["stock"]
        ]
        for x, y in sorted(nodes, key=lambda p: dist(pos(worker), p)):
            if issue(sim, "order", id=worker["id"], action=action, x=x, y=y):
                break
    # A lone forester after a raid must be able to earn credits again.
    if all(u["cards"][0] == "logger" for u in workers):
        if not issue(sim, "load", id=workers[0]["id"], port=0, card="balance"):
            issue(sim, "load", id=workers[0]["id"], port=0, card=None)
        return False
    return True


def commission_forge(sim, room):
    # Save enough timber for a guard and the charter. No privileged smelting.
    if room["chips"] < FEE or not afford(room, BLUEPRINTS["forge"], 55):
        return
    plan = {
        "name": "T3",
        "target": "forge",
        "rules": [
            {"when": "lowFunds", "n": 100, "do": "wait"},
            {"when": "lowTimber", "n": 4, "do": "wait"},
            {"when": "lowAlloy", "n": 2, "do": "smelt"},
            {"when": "always", "n": 0, "do": "wait"},
        ],
    }
    try:
        card = sim.command({"op": "register", "card": plan})
    except Invalid:
        card = "foundry"
    build(sim, room, "forge", card, reserve=55)


def stage_relay(sim, room, army, target):
    """Invest surplus in faster reinforcements only against a defended front."""
    if room["credit"] < 350 or room["wood"] < 12:
        return
    if room["alloy"] < BLUEPRINTS["beacon"]["alloy"]:
        forge = next((u for u in army if u["kind"] == "forge" and not u["cool"]), None)
        if forge and room["alloy"] == 2:
            issue(sim, "smelt", id=forge["id"])
        return
    # Offset the beacon from the road. Stay in current sight of our own core.
    x = room["cx"] - 5
    for y in sorted((1, -1, 2, -2), key=lambda n: abs(room["cy"] + n - target["y"])):
        p = (x, room["cy"] + y)
        if dist(p, pos(room)) > BLUEPRINTS["core"]["sight"] or p in sim.blocks:
            continue
        if issue(sim, "build", kind="beacon", x=p[0], y=p[1]):
            return


def scout(sim, room, guard, site):
    distance = dist(pos(guard), pos(site))
    if distance <= 2:
        if afford(room, PRICES["expand"], 30) and issue(
            sim, "expand", room=site["id"], id=guard["id"]
        ):
            issue(sim, "mode", id=guard["id"], mode="main")
        return
    if guard["fuel"] < FULL and (not guard["order"] or guard["status"] == "watching"):
        issue(sim, "supply", id=guard["id"])
    trip = guard["order"] or {}
    if distance > BLUEPRINTS["guard"]["sight"]:
        # A ground order accepts either an empty or occupied flag. Avoid
        # inferring a settlement from a failed move to a still hidden cell.
        if trip.get("action") != "assault" or pos(trip) != pos(site):
            order(sim, guard, "assault", site)
        return
    if trip.get("action") == "move" and guard["status"] not in ("trafficWait", "noPath"):
        return
    for dx, dy in ((0, 0), (1, 0), (0, -1), (0, 1), (2, 0)):
        if order(sim, guard, "move", {"x": site["x"] + dx, "y": site["y"] + dy}):
            return
    order(sim, guard, "assault", site)


def defend(sim, room, army, guards, threats):
    core = sim.units[room["core"]]
    if core["hp"] <= BLUEPRINTS["core"]["hp"] - 30 and room["credit"] >= 40:
        issue(sim, "repair", id=core["id"])
    # Don't abandon a whole expedition because one scout crossed the perimeter.
    danger = sum(e["kind"] in ("guard", "tower") for e in threats)
    for guard in sorted(guards, key=lambda u: dist(pos(u), pos(room)))[: max(1, danger + 1)]:
        if dist(pos(guard), pos(room)) > 8:
            if (guard["order"] or {}).get("action") != "home":
                issue(sim, "order", id=guard["id"], action="home")
        elif guard["order"] or guard["mode"] != "main":
            issue(sim, "mode", id=guard["id"], mode="main")
    if not any(u["kind"] == "tower" for u in army) and build(sim, room, "tower", "sentry"):
        return
    if len(guards) < min(4, danger + 1):
        build(sim, room, "guard", "patrol", reserve=15)


def govern(sim, room, own, enemies, bases):
    home = room["id"]
    forward = home != capital(sim.g, sim.side)
    army = [u for u in own if u["home"] == home]
    workers = [u for u in army if u["kind"] == "worker"]
    guards = [u for u in army if u["kind"] == "guard"]
    threats = [e for e in enemies if dist(pos(e), pos(room)) <= 8]
    working = run_industry(sim, room, workers, forward)
    if threats:
        defend(sim, room, army, guards, threats)
        if room["wood"] >= 2:
            return
    if not working:
        return
    if not any(u["cards"][0] in ("logger", "balance", None) for u in workers):
        # Losing the only forester and the last chips must not deadlock milling.
        if room["chips"] >= FEE:
            build(sim, room, "worker", "logger", reserve=12)
        elif not room["chipTicks"]:
            build(sim, room, "worker", None, reserve=12)
        return
    tower = any(u["kind"] == "tower" for u in army)
    if not tower and build(sim, room, "tower", "sentry", reserve=18):
        return
    if threats:
        return
    if not forward and not any(u["kind"] == "forge" for u in army):
        commission_forge(sim, room)
        return

    middle = sim.g["rooms"]["0,0"]
    contested = any(e["kind"] == "core" and sim.rid(pos(e)) == "0,0" for e in enemies)
    if not forward and len(bases) == 1:
        # Respect a rival claim. Continue an alternate survey even after losing sight.
        if not guards:
            build(sim, room, "guard", "patrol", reserve=40)
            return
        ranger = guards[0]
        trip = ranger["order"] or {}
        goal = (
            sim.rid(pos(trip))
            if trip.get("action") in ("move", "assault")
            else sim.rid(pos(ranger))
        )
        if goal in ("1,1", "1,-1"):
            site = sim.g["rooms"][goal]
        elif contested:
            options = [sim.g["rooms"][key] for key in ("1,-1", "1,1")]
            site = min(
                options,
                key=lambda r: (
                    sum(dist(pos(e), pos(r)) <= 8 for e in enemies),
                    dist(pos(ranger), pos(r)),
                ),
            )
            issue(sim, "order", id=ranger["id"], action="cancel")
        else:
            site = middle
        if not any(e["kind"] == "core" and pos(e) == pos(site) for e in enemies):
            scout(sim, room, ranger, site)
            return

    # After expansion, shift surplus logging capacity back to income. The
    # installed card itself switches to timber when the local stock runs low.
    if room["wood"] >= 14 and room["chips"] >= FEE:
        logger = next((u for u in workers if u["cards"][0] == "logger"), None)
        if logger:
            issue(sim, "load", id=logger["id"], port=0, card="balance")
    if not guards and forward and not tower:
        return
    target = middle if contested else sim.g["rooms"][capital(sim.g, "me")]
    defenses = [
        e for e in enemies if e["kind"] in ("tower", "guard") and dist(pos(e), pos(target)) <= 8
    ]
    # A threatened sister colony takes priority over a new offensive.
    support = [
        e
        for e in enemies
        if e["kind"] == "guard"
        and any(r["id"] != home and dist(pos(e), pos(r)) <= 6 for r in bases)
    ]
    group = 1 if support else 3 if len(defenses) >= 2 else 2
    reserve = 0 if forward else 1
    if support:
        target = min(support, key=lambda e: dist(pos(e), pos(room)))
    elif defenses:
        target = min(
            defenses, key=lambda e: (e["kind"] != "tower", e["hp"], dist(pos(e), pos(room)))
        )
    relay = next((u for u in army if u["kind"] == "beacon"), None)
    if not forward and not relay and len(defenses) >= 2 and not support:
        stage_relay(sim, room, army, target)
    if len(guards) < group + reserve + 1 and tower:
        reinforcing = any((g["order"] or {}).get("action") == "assault" for g in guards)
        if not (
            relay
            and reinforcing
            and build(sim, room, "guard", "patrol", reserve=75, sortie=(relay, target))
        ):
            build(sim, room, "guard", "patrol", reserve=75)
    ready = []
    for guard in guards:
        if guard["hp"] <= 30:
            if sim.rid(pos(guard)) == home and room["credit"] >= 42:
                issue(sim, "repair", id=guard["id"])
            elif (guard["order"] or {}).get("action") != "home":
                issue(sim, "order", id=guard["id"], action="home")
            continue
        trip = guard["order"] or {}
        if trip.get("action") == "assault":
            # Re-evaluate a cleared or abandoned objective only in own sight.
            at_goal = dist(pos(guard), pos(trip)) <= BLUEPRINTS["guard"]["sight"]
            cleared = at_goal and not any(pos(e) == pos(trip) for e in enemies)
            # Divert a column if it discovers a battery covering the objective.
            battery = target.get("kind") == "tower" and dist(pos(trip), pos(target)) <= 8
            if (cleared or battery) and pos(trip) != pos(target):
                if room["credit"] >= 100 and guard["fuel"] < 24:
                    issue(sim, "supply", id=guard["id"])
                order(sim, guard, "assault", target)
            elif guard["fuel"] <= 10 and room["credit"] >= 140:
                issue(sim, "supply", id=guard["id"])
            continue
        if trip or dist(pos(guard), pos(room)) > 4:
            continue
        ready.append(guard)
    if len(ready) < group + reserve or room["credit"] < 60:
        return
    for guard in ready[-group:]:
        if guard["fuel"] < FULL:
            issue(sim, "supply", id=guard["id"])
        order(sim, guard, "assault", target)


def manage(sim):
    if (sim.g["tick"] - 1) % CADENCE[sim.g["difficulty"]]:
        return
    live = sight(sim.g, sim.side)
    own = [u for u in sim.units.values() if u["side"] == sim.side]
    enemies = observe(sim, live)
    bases = [sim.room(u["home"]) for u in own if u["kind"] == "core"]
    for room in bases:
        govern(sim, room, own, enemies, bases)
