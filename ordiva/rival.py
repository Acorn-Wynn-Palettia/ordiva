"""A colony commander. Read own ledgers and visible contacts, issue normal commands."""

from .cards import FEE, Invalid
from .network import RANGE
from .world import (
    BLUEPRINTS,
    DEPLOY_REACH,
    FULL,
    PRICES,
    PRODUCERS,
    capital,
    dist,
    neighbors,
    pos,
    route,
    sight,
)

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


def build(sim, room, kind, card=None, reserve=0, *, target=None):
    if not afford(room, BLUEPRINTS[kind], reserve) or (card and room["chips"] < FEE):
        return False
    home = room["id"]
    x, y = pos(room)
    dx, dy = {"miner": (-2, -1), "balance": (2, -1), "logger": (-1, 2), "sentry": (-3, 0)}.get(
        card, (2, 2) if kind == "forge" else (-2, 1)
    )
    aim = target or (x + dx, y + dy)
    source = PRODUCERS[kind]
    producers = (
        [room]
        if source == "core"
        else [
            u
            for u in sim.units.values()
            if u["side"] == sim.side
            and u["home"] == home
            and u["kind"] == source
            and not u["job"]
            and sim.net.live(u)
        ]
    )
    for factory in sorted(producers, key=lambda u: dist(pos(u), aim)):
        x, y = pos(factory)
        candidates = [
            (a, b)
            for a in range(x - DEPLOY_REACH, x + DEPLOY_REACH + 1)
            for b in range(y - DEPLOY_REACH, y + DEPLOY_REACH + 1)
            if 0 < dist((a, b), (x, y)) <= DEPLOY_REACH
            and sim.rid((a, b)) == home
            and (a, b) not in sim.blocks
        ]
        for a, b in sorted(candidates, key=lambda p: dist(p, aim)):
            if kind in ("tower", "forge", "barracks", "guard") and (
                a == room["cx"] or b == room["cy"] or dist((a, b), pos(room)) < 2
            ):
                continue
            if issue(sim, "build", x=a, y=b, kind=kind, card=card):
                return True
    return False


def order(sim, unit, action, target):
    current = unit["order"] or {}
    if (
        current.get("action") == action
        and pos(current) == pos(target)
        and unit["status"] not in ("noPath", "trafficWait", "offline")
    ):
        return True
    return issue(sim, "order", id=unit["id"], action=action, x=target["x"], y=target["y"])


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
        if worker["job"] or worker["cards"][0]:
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
    if not any(not u["job"] for u in workers):
        return False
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
            {"when": "lowAlloy", "n": 8, "do": "smelt"},
            {"when": "always", "n": 0, "do": "wait"},
        ],
    }
    try:
        card = sim.command({"op": "register", "card": plan})
    except Invalid:
        card = "foundry"
    build(sim, room, "forge", card, reserve=55)


def distance_to_room(sim, room, point):
    half = sim.size // 2
    return max(0, abs(point[0] - room["cx"]) - half) + max(0, abs(point[1] - room["cy"]) - half)


def best_claim(sim, bases, live):
    """Choose from public flags, observed claims and reachable borders, not enemy slots."""
    plan = sim.team["strategy"]
    level = sim.g["difficulty"]
    held = {r["id"] for r in bases}
    opponent = capital(sim.g, "me")
    options = []
    if len(bases) < {"easy": 2, "normal": 3, "hard": 5}[level]:
        for rid, site in sim.g["rooms"].items():
            if rid in held or rid == opponent:
                continue
            notes = [n for n in plan["reports"] if dist(pos(n), pos(site)) <= 7]
            if any(n["kind"] == "core" and pos(n) == pos(site) for n in notes):
                continue
            pressure = sum(n["kind"] in ("tower", "guard") for n in notes)
            for base in bases:
                gap = distance_to_room(sim, base, pos(site))
                # Prefer flags reachable from our island. A longer route needs
                # extra paid relays but is no longer excluded by a room edge.
                offshore = gap > RANGE
                if gap == RANGE and pos(site) not in sim.net.cover:
                    x = max(base["cx"] - sim.size // 2, min(site["x"], base["cx"] + sim.size // 2))
                    y = max(base["cy"] - sim.size // 2, min(site["y"], base["cy"] + sim.size // 2))
                    if (
                        (x, y) in live
                        and (x, y) in sim.fixed
                        and not (sim.at.get((x, y), {}).get("kind") == "beacon")
                    ):
                        offshore = True
                # On compact maps reserve offshore chains for a stranded start.
                # Once a cheap foothold exists, keep funding the local supply plan.
                if offshore and len(bases) > 1 and sim.size // 2 <= RANGE:
                    continue
                priority = dist(pos(base), pos(site)) + (0 if rid == "0,0" else 7)
                if level != "easy":
                    priority += pressure * (20 if level == "hard" else 9)
                if plan["goal"] == rid:
                    # Don't oscillate between equal flanks. A long stalled
                    # attempt steps aside for another survey when possible.
                    elapsed = sim.g["tick"] - plan["since"]
                    priority += 35 if elapsed > 180 + 2 * sim.size else -5
                if pos(site) in sim.net.cover:
                    priority -= 3
                options.append(
                    (offshore and pos(site) not in sim.net.cover, priority, rid, base["id"])
                )
    if not options:
        plan["goal"] = None
        return None, None
    _, _, rid, origin = min(options)
    if plan["goal"] != rid:
        plan.update(goal=rid, since=sim.g["tick"])
    return sim.room(origin), sim.g["rooms"][rid]


def relay(sim, room, goal, live, reach=0):
    """One paid hop along a visible route, away from roads and settlement flags."""
    home = room["id"]
    present = [
        u
        for u in sim.units.values()
        if u["side"] == sim.side and u["home"] == home and u["kind"] == "beacon"
    ]
    if any(u["job"] for u in present) or not afford(room, BLUEPRINTS["beacon"], 75):
        return False
    closest = min(dist(pos(n), goal) for n in sim.net.nodes if n["home"] == home)
    if closest <= RANGE + reach:
        return False
    choices = []
    for p in live:
        if (home, p) not in sim.net.local or p in sim.blocks:
            continue
        site = sim.g["rooms"][sim.rid(p)]
        if p == pos(site):
            continue
        offshore = site["id"] != home
        if offshore and (
            (reach and sim.size // 2 <= RANGE)
            or sim.net.channel(p)["home"] != home
            or (site["core"] and sim.units[site["core"]]["side"] == sim.side)
        ):
            continue
        d = dist(p, goal)
        if d >= closest:
            continue
        road = p[0] == site["cx"] or p[1] == site["cy"]
        if road and (reach or d > RANGE or distance_to_room(sim, room, goal) < RANGE):
            continue
        # Avoid unnecessary hops but prefer a useful position off the road.
        choices.append((max(d - RANGE - reach, 0), offshore, road, d, p))
    for _, _, _, _, (x, y) in sorted(choices):
        if not reach and dist((x, y), goal) <= RANGE:
            # A transmitter occupies its own cell. Keep a lane into the
            # colony rather than plugging a one-cell crossing.
            cover = set(sim.net.cover)
            cover.update(
                (x + i, y + j)
                for i in range(-RANGE, RANGE + 1)
                for j in range(-RANGE, RANGE + 1)
                if abs(i) + abs(j) <= RANGE
            )
            known = sim.fixed.intersection(live)
            if route(pos(room), {goal}, known | {(x, y)}, sim.radius, allowed=cover) is None:
                continue
        if issue(sim, "build", kind="beacon", x=x, y=y):
            return True
    return False


def travel(sim, ship, site, radius=2):
    """A dock may be occupied while another legal unloading point is free."""
    if dist(pos(ship), pos(site)) <= radius:
        return True
    trip = ship["order"]
    if (
        trip
        and trip["action"] == "move"
        and dist(pos(trip), pos(site)) <= radius
        and ship["status"] not in ("noPath", "trafficWait")
    ):
        return True
    targets = [
        (site["x"] + a, site["y"] + b)
        for a in range(-radius, radius + 1)
        for b in range(-radius, radius + 1)
        if abs(a) + abs(b) <= radius
    ]
    if ship["status"] == "trafficWait" and trip and trip["action"] == "move":
        # A ranger on escort duty yields a narrow lane using a normal move.
        path = route(pos(ship), {pos(trip)}, sim.fixed, sim.radius, allowed=sim.net.cover)
        if path:
            guard = sim.at.get(path[0])
            if (
                guard
                and guard["kind"] == "guard"
                and guard["side"] == sim.side
                and not guard["job"]
            ):
                # In a one-cell pass the first side step can be *beyond*
                # the ship's dock. Send the escort through, not into the ship.
                exits = {
                    p
                    for step in path
                    for p in neighbors(step)
                    if p not in path and p not in sim.blocks and p in sim.net.cover
                }
                for x, y in sorted(exits, key=lambda p: (p == pos(site), dist(pos(guard), p), p)):
                    if issue(sim, "order", action="move", id=guard["id"], x=x, y=y):
                        return True
    for p in sorted(targets, key=lambda p: (dist(pos(ship), p), p)):
        if p in sim.net.cover and issue(sim, "order", id=ship["id"], action="move", x=p[0], y=p[1]):
            return True
    return False


def settle(sim, room, site, ships, danger):
    if pos(site) not in sim.net.cover or any(u["job"] for u in ships):
        return
    if not ships:
        if (
            room["credit"] >= 265
            and room["wood"] >= 8
            and room["alloy"] >= 2
            and room["chips"] >= 2
        ):
            build(sim, room, "colonist", target=pos(site))
        return
    ship = ships[0]
    if not sim.net.live(ship):
        return
    load = ship["freight"]
    docked = dist(pos(ship), pos(room)) <= DEPLOY_REACH
    if (
        docked
        and not load
        and room["credit"] >= 145
        and room["wood"] >= 6
        and room["alloy"] >= 2
        and room["chips"] >= 2
    ):
        issue(sim, "loadCargo", id=ship["id"], room=room["id"], preset="third")
    if not load:
        if not docked:
            travel(sim, ship, room)
        return
    if danger or ship["hp"] <= 30:
        if not docked:
            travel(sim, ship, room)
        elif ship["order"]:
            issue(sim, "order", id=ship["id"], action="cancel")
        return
    if dist(pos(ship), pos(site)) <= 2:
        issue(sim, "expand", id=ship["id"], room=site["id"])
    else:
        travel(sim, ship, site)


def reachable(sim, target):
    x, y = pos(target)
    reach = BLUEPRINTS["guard"]["range"]
    return any(
        (x + i, y + j) in sim.net.cover
        for i in range(-reach, reach + 1)
        for j in range(-reach, reach + 1)
        if abs(i) + abs(j) <= reach
    )


def mobilize(sim, room, guards, threats, assist, site, enemies, bases):
    """Protect supply lanes, retain a reserve, then concentrate on a visible threat."""
    level = sim.g["difficulty"]
    hard = level == "hard"
    ready = []
    for unit in guards:
        if unit["job"] or not sim.net.live(unit):
            continue
        trip = unit["order"] or {}
        if unit["hp"] <= (36 if hard else 30):
            if dist(pos(unit), pos(room)) > 3:
                if trip.get("action") != "home":
                    issue(sim, "order", id=unit["id"], action="home")
            else:
                if trip.get("action") == "assault":
                    issue(sim, "order", id=unit["id"], action="cancel")
                if room["credit"] >= 35:
                    issue(sim, "repair", id=unit["id"])
            continue
        if unit["fuel"] < 18 and room["credit"] >= 100:
            issue(sim, "supply", id=unit["id"])
        if trip.get("action") in ("home", "move"):
            continue
        if unit["mode"] == "static" and unit["cards"][0] and not trip:
            issue(sim, "mode", id=unit["id"], mode="main")
        ready.append(unit)

    def near_contact(e):
        return (e["kind"] not in ("tower", "guard"), dist(pos(e), pos(room)), e["hp"])

    ready.sort(key=lambda u: dist(pos(u), pos(room)))
    if threats:
        # A visible attack on our base takes precedence over every other objective.
        contact = min(threats, key=near_contact)
        for u in ready[: min(len(threats) + 1, 4)]:
            if not order(sim, u, "assault", contact):
                issue(sim, "order", id=u["id"], action="home")
        return
    reserve = 0 if level == "easy" else 1
    if ready and reserve:
        u = ready.pop(0)
        if (u["order"] or {}).get("action") == "assault":
            issue(sim, "order", id=u["id"], action="home")
    if not ready:
        return
    if assist and level != "easy":
        contact = min(assist, key=near_contact)
        # Redirect the vanguard, not a distant reserve trapped behind it.
        ready.sort(key=lambda u: (u["status"] == "noPath", dist(pos(u), pos(contact))))
        for u in ready[: 2 if hard else 1]:
            order(sim, u, "assault", contact)
        return

    enemy = sim.g["rooms"][capital(sim.g, "me")]
    contacts = [e for e in enemies if reachable(sim, e)]
    scouting = False
    if contacts:
        # Cut a live battery or a convoy rather than blindly firing at its flag.
        weights = {"tower": 0, "guard": 1, "colonist": 2, "beacon": 3, "core": 4, "freighter": 5}
        target = min(
            contacts, key=lambda e: (weights.get(e["kind"], 6), e["hp"], dist(pos(e), pos(room)))
        )
    elif reachable(sim, enemy):
        target = enemy
    elif site and reachable(sim, site):
        target = site
    else:
        reports = [r for r in sim.team["strategy"]["reports"] if reachable(sim, r)]
        if reports:
            target = max(reports, key=lambda r: r["tick"])
        else:
            # Scout the legal edge. Public capital coordinates are not a permit
            # to move through a gap in coverage.
            scouting = hard
            edge = (
                (p for (owner, p) in sim.net.local if owner == room["id"])
                if hard
                else sim.net.cover
            )
            p = min(edge, key=lambda p: (dist(p, pos(enemy)), dist(p, pos(room)), p))
            target = {"x": p[0], "y": p[1]}
    batteries = sum(e["kind"] == "tower" and dist(pos(e), pos(target)) <= 8 for e in contacts)
    group = 1 if level == "easy" else min(4, 2 + batteries)
    if scouting or (site and not contacts and target is site):
        group = 1
        # A single scout provides sight. Never line up the entire army at a flag's only dock.
        ready = sorted(ready, key=lambda u: dist(pos(u), pos(target)))
        if hard:
            for guard in ready[1:]:
                if (guard["order"] or {}).get("action") == "assault":
                    issue(sim, "order", id=guard["id"], action="home")
        ready = ready[:1]
    if level == "easy":
        # Easy can direct one offensive patrol from the closest base. Its
        # other garrisons still respond to threats, but cannot coordinate raids.
        front = min(bases, key=lambda b: dist(pos(b), pos(enemy)))
        limit = int(room is front)
        ready.sort(key=lambda u: (u["status"] == "noPath", dist(pos(u), pos(target))))
        for guard in ready[limit:]:
            if (guard["order"] or {}).get("action") == "assault":
                issue(sim, "order", id=guard["id"], action="home")
        ready = ready[:limit]
    if len(ready) < group and not any(u["order"] for u in ready) and not contacts:
        return
    for unit in ready:
        if dist(pos(unit), pos(room)) <= 3 and unit["fuel"] < FULL:
            issue(sim, "supply", id=unit["id"])
        order(sim, unit, "assault", target)


def resupply(sim, bases, own, enemies):
    """One hard-mode relief line. Cargo, delays and dock limits are all real."""
    origin = sim.room(capital(sim.g, sim.side))
    home = origin["id"]
    outposts = [r for r in bases if r["id"] != home]
    ship = next((u for u in own if u["kind"] == "freighter" and u["home"] == home), None)
    if ship and (ship["job"] or not sim.net.live(ship)):
        return
    if ship and not outposts:
        # If the recipient fell, take the real load back. A severed
        # connection pauses the ship just like any other player unit.
        if dist(pos(ship), pos(origin)) > DEPLOY_REACH:
            travel(sim, ship, origin, DEPLOY_REACH)
        else:
            if ship["order"]:
                issue(sim, "order", id=ship["id"], action="cancel")
            if ship["freight"]:
                issue(sim, "unload", id=ship["id"], room=home)
        return
    if not outposts:
        return
    need = min(
        outposts, key=lambda r: (r["credit"] >= 150, r["chips"] >= FEE, r["credit"], r["id"])
    )
    supply = need["credit"] < 150 or (not need["chips"] and not need["chipTicks"])
    if not ship:
        if supply and origin["credit"] >= 465 and origin["wood"] >= 10 and origin["chips"] >= 4:
            build(sim, origin, "freighter", target=pos(need))
        return
    # Keep the same destination while a shipment is in flight. Do not skip
    # a delivery just because the receiving mine made a deposit on the way.
    trip = ship["order"] or {}
    if ship["freight"]:
        for r in outposts:
            if trip.get("action") == "move" and dist(pos(trip), pos(r)) <= DEPLOY_REACH:
                need = r
                break
        if dist(pos(ship), pos(need)) <= DEPLOY_REACH:
            issue(sim, "unload", id=ship["id"], room=need["id"])
            return
        if any(e["kind"] in ("guard", "tower") and dist(pos(e), pos(ship)) <= 5 for e in enemies):
            if dist(pos(ship), pos(origin)) > DEPLOY_REACH:
                travel(sim, ship, origin)
            elif trip:
                issue(sim, "order", id=ship["id"], action="cancel")
            return
        travel(sim, ship, need)
    elif dist(pos(ship), pos(origin)) > DEPLOY_REACH:
        travel(sim, ship, origin)
    elif supply and origin["credit"] >= 340 and origin["chips"] >= 4:
        issue(sim, "loadCargo", id=ship["id"], room=home, preset="half")


def govern(sim, room, own, enemies, bases, live, site):
    home = room["id"]
    forward = home != capital(sim.g, sim.side)
    level = sim.g["difficulty"]
    army = [u for u in own if u["home"] == home]
    workers = [u for u in army if u["kind"] == "worker"]
    guards = [u for u in army if u["kind"] == "guard"]
    ships = [u for u in army if u["kind"] == "colonist"]
    kinds = {u["kind"] for u in army}
    active = {u["kind"] for u in army if not u["job"] and sim.net.live(u)}
    threats = [e for e in enemies if dist(pos(e), pos(room)) <= 8 and reachable(sim, e)]
    assets = [u for u in own if u["kind"] in ("core", "colonist", "freighter", "beacon")]
    # A stationary gun cannot ambush a convoy outside its firing radius.
    # Treating every sighting as an emergency strands the advancing column.
    assist = []
    for e in enemies:
        if e["kind"] not in ("tower", "guard") or not reachable(sim, e):
            continue
        radius = BLUEPRINTS["tower"]["range"] if e["kind"] == "tower" else 6
        if any(dist(pos(e), pos(v)) <= radius for v in assets):
            assist.append(e)
    working = run_industry(sim, room, workers, forward)
    if guards:
        mobilize(sim, room, guards, threats, assist, site, enemies, bases)
    if not working:
        return
    if not room["repair"] and room["credit"] >= 60:
        damaged = [
            u
            for u in army
            if not u["job"]
            and sim.net.live(u)
            and u["hp"] <= BLUEPRINTS[u["kind"]]["hp"] - 16
            and u["kind"] != "guard"
        ]
        if damaged:
            patient = min(damaged, key=lambda u: u["hp"] / BLUEPRINTS[u["kind"]]["hp"])
            issue(sim, "repair", id=patient["id"])
    if not any(u["cards"][0] in ("logger", "balance", None) for u in workers):
        if room["chips"] >= FEE:
            build(sim, room, "worker", "logger", reserve=12)
        elif not room["chipTicks"]:
            build(sim, room, "worker", reserve=12)
        return
    if "tower" not in kinds and build(sim, room, "tower", "sentry", reserve=20):
        return
    if "forge" not in kinds and not threats:
        commission_forge(sim, room)
        return
    if "barracks" not in kinds and build(sim, room, "barracks", reserve=55):
        return
    if (
        len(workers) < 2
        and "tower" in kinds
        and room["chips"] >= FEE
        and build(sim, room, "worker", "balance", reserve=45)
    ):
        return
    if len(bases) > 1 and room["wood"] >= 18 and room["chips"] >= FEE:
        logger = next((u for u in workers if not u["job"] and u["cards"][0] == "logger"), None)
        if logger:
            issue(sim, "load", id=logger["id"], port=0, card="balance")
    if threats:
        if "barracks" in active and len(guards) < min(5, len(threats) + 2):
            build(sim, room, "guard", "patrol", reserve=15, target=pos(threats[0]))
        return
    enemy = sim.g["rooms"][capital(sim.g, "me")]
    if (
        forward
        and distance_to_room(sim, room, pos(enemy)) <= RANGE + BLUEPRINTS["guard"]["range"]
        and not reachable(sim, enemy)
    ):
        relay(sim, room, pos(enemy), live, BLUEPRINTS["guard"]["range"])
    if site:
        if pos(site) not in sim.net.cover:
            relay(sim, room, pos(site), live)
        elif not (level == "hard" and not guards):
            danger = any(
                dist(pos(e), pos(site)) <= 5 and e["kind"] in ("guard", "tower") for e in enemies
            )
            settle(sim, room, site, ships, danger)
    # Forward bases develop their own assault links.
    if not reachable(sim, enemy) and not site:
        relay(sim, room, pos(enemy), live, BLUEPRINTS["guard"]["range"])
    defended = sum(e["kind"] in ("tower", "guard") for e in sim.team["strategy"]["reports"])
    cap = {"easy": 2, "normal": 4, "hard": 5}[level] + min(2, defended)
    if "barracks" in active and len(guards) < cap:
        # Save enough for a charter before reinforcing a quiet front.
        reserve = 260 if site and not ships and guards else 70
        build(sim, room, "guard", "patrol", reserve=reserve, target=pos(site or enemy))


def manage(sim):
    if (sim.g["tick"] - 1) % CADENCE[sim.g["difficulty"]]:
        return
    live = sight(sim.g, sim.side)
    enemies = observe(sim, live)
    own = [u for u in sim.units.values() if u["side"] == sim.side]
    bases = [sim.room(u["home"]) for u in own if u["kind"] == "core"]
    if sim.g["difficulty"] == "hard":
        resupply(sim, bases, own, enemies)
    origin, site = best_claim(sim, bases, live)
    for room in bases:
        govern(sim, room, own, enemies, bases, live, site if origin is room else None)
