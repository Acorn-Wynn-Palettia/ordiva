"""Assembly and freight rules used by live commands and portable save validation."""

from .cards import check
from .world import (
    BLUEPRINTS,
    CARRIERS,
    CHIP_BATCH,
    DEPLOY_REACH,
    HOLD,
    LOADS,
    PRICES,
    PRODUCERS,
    REPAIR_HP,
    STORAGE_LIMITS,
    TIMES,
    WEIGHTS,
    dist,
    neighbors,
    pos,
    route,
)


def weight(cargo):
    return sum(WEIGHTS[k] * v for k, v in cargo.items())


def storage_space(room, resource):
    reserved = CHIP_BATCH if resource == "chips" and room["chipTicks"] else 0
    return max(0, STORAGE_LIMITS[resource] - reserved - room[resource])


def transfer(ship, room, preset=None, *, resource=None, quantity=None):
    """Physical loading at a dock, with no remote transfer or invisible overdraft."""
    check(ship["kind"] in CARRIERS, "wrongKind")
    check(dist(pos(ship), pos(room)) <= DEPLOY_REACH, "nearBase")
    cargo = ship["freight"]
    moved = {}
    if preset is not None or quantity is not None:
        if preset is not None:
            check(type(preset) is str and preset in LOADS, "badLoad")
            manifest = LOADS[preset]
        else:
            manifest = {resource: quantity}
        free = HOLD - weight(cargo)
        for key, target in manifest.items():
            n = min(room[key], target - cargo.get(key, 0), free // WEIGHTS[key])
            if n > 0:
                moved[key] = n
                free -= n * WEIGHTS[key]
        check(moved, "noLoad")
        for k, n in moved.items():
            room[k] -= n
            cargo[k] = cargo.get(k, 0) + n
    else:
        for k, amount in cargo.items():
            if resource is not None and k != resource:
                continue
            n = min(amount, storage_space(room, k))
            if n > 0:
                moved[k] = n
        check(moved, "noUnload")
        for k, n in moved.items():
            room[k] += n
            cargo[k] -= n
            if not cargo[k]:
                del cargo[k]
    return moved


def dock_tiles(room):
    x, y = pos(room)
    return {
        (x + i, y + j)
        for i in range(-DEPLOY_REACH, DEPLOY_REACH + 1)
        for j in range(-DEPLOY_REACH, DEPLOY_REACH + 1)
        if 0 < abs(i) + abs(j) <= DEPLOY_REACH
    }


def producer(sim, room, kind, point, selected):
    source = PRODUCERS[kind]
    if source == "core":
        check(selected in (None, room["core"]), "wrongKind")
        return sim.units[room["core"]]
    candidates = [
        u
        for u in sim.units.values()
        if u["side"] == sim.side
        and u["home"] == room["id"]
        and u["kind"] == source
        and not u["job"]
        and (selected is None or u["id"] == selected)
        and dist(point, pos(u)) <= DEPLOY_REACH
    ]
    check(candidates, "needBarracks" if source == "barracks" else "needForge")
    live = [u for u in candidates if sim.net.live(u)]
    check(live, "offline")
    busy = {u["job"]["producer"] for u in sim.units.values() if u["job"]}
    ready = [u for u in live if u["id"] not in busy]
    check(ready, "producerBusy")
    return min(ready, key=lambda u: (dist(point, pos(u)), int(u["id"])))


def train(sim, barracks, equip):
    """Find a normal deployment site. The regular build path owns every charge and check."""
    home = barracks["home"]
    room = sim.room(home)
    check(
        not any(u["job"] and u["job"]["producer"] == barracks["id"] for u in sim.units.values()),
        "producerBusy",
    )
    x, y = pos(barracks)
    sites = [
        (a, b)
        for a in range(x - DEPLOY_REACH, x + DEPLOY_REACH + 1)
        for b in range(y - DEPLOY_REACH, y + DEPLOY_REACH + 1)
        if dist((a, b), (x, y)) <= DEPLOY_REACH
        and sim.rid((a, b)) == home
        and (a, b) not in sim.blocks
        and (home, (a, b)) in sim.net.local
    ]
    check(sites, "noDeployment")

    def priority(p):
        # Prefer the cheapest link, then avoid parking on docks and axial roads.
        return (
            sim.net.hops(p, home),
            dist(p, pos(room)) <= 1,
            p[0] == room["cx"] or p[1] == room["cy"],
            dist(p, (x, y)),
            p,
        )

    # A legal empty tile can be a pocket sealed by terrain and the barracks.
    # Prefer a way back to base at the same price. Ignore temporary traffic and
    # still allow a deliberately isolated outpost to defend its own sector.
    ordered = sorted(sites, key=priority)
    cheapest = sim.net.hops(ordered[0], home)
    docks = set(neighbors(pos(room))) - sim.fixed
    a, b = next(
        (
            p
            for p in ordered
            if sim.net.hops(p, home) == cheapest
            and route(p, docks, sim.fixed, sim.radius, allowed=sim.net.cover) is not None
        ),
        ordered[0],
    )
    sim.build(dict(kind="guard", producer=barracks["id"], card=equip, x=a, y=b))
    barracks.update(status="train")


def job_active(net, units, u):
    job = u["job"]
    if job["kind"] == "core":
        return net.live(u)
    source = units.get(job["producer"])
    return bool(source and net.live(source) and (u["home"], pos(u)) in net.local)


def finish(sim, u):
    job = u["job"]
    u.update(job=None, status="ready")
    if job["kind"] == "core":
        # Founding converts the ship. Preserve damage and identity, never give a free wallet.
        room = sim.g["rooms"][sim.rid(pos(u))]
        room.update(core=u["id"], **u["freight"])
        damage = BLUEPRINTS["colonist"]["hp"] - u["hp"]
        u.update(
            kind="core", home=room["id"], hp=BLUEPRINTS["core"]["hp"] - damage, freight={}, fuel=0
        )
        sim.event("settled", 0, u)
    else:
        sim.event("built", u["kind"], u)
    if u["kind"] in ("core", "beacon"):
        sim.networks.clear()
    if u["kind"] == "beacon" and sim.g["mode"] == "tutorial" and not sim.g["wave"]:
        if sim.g["nextWave"] is None:
            sim.g["nextWave"] = sim.g["tick"] + 28
    sim.fx("build", u)


def progress(sim):
    """Decide who can progress from the same graph. A completed relay powers the next tick."""
    active = []
    for u in sim.units.values():
        job = u["job"]
        if not job or u["side"] != sim.side:
            continue
        if not job_active(sim.net, sim.units, u):
            u["status"] = "offline"
            continue
        u["status"] = "building"
        job["left"] -= 1
        if not job["left"]:
            active.append(u)
    for room in sim.g["rooms"].values():
        job = room["repair"]
        if not job or not room["core"] or sim.units[room["core"]]["side"] != sim.side:
            continue
        target = sim.units[job["id"]]
        if (room["id"], pos(target)) not in sim.net.local or not sim.net.live(target):
            continue
        job["left"] -= 1
        if not job["left"]:
            n = min(REPAIR_HP, BLUEPRINTS[target["kind"]]["hp"] - target["hp"])
            target["hp"] += n
            room["repair"] = None
            sim.fx("mend", target, n)
    for u in active:
        finish(sim, u)


def foundation(cargo):
    """Reserve enough of the actual cargo for at least one worker at the new dock."""
    for k, n in PRICES["expand"].items():
        check(cargo.get(k, 0) >= n, "needCargo")
    check(
        cargo["credit"] >= PRICES["expand"]["credit"] + BLUEPRINTS["worker"]["credit"], "startFunds"
    )
    return {
        k: n - PRICES["expand"].get(k, 0)
        for k, n in cargo.items()
        if n > PRICES["expand"].get(k, 0)
    }


def commission(u, kind, producer_id):
    u.update(
        job={"producer": producer_id, "kind": kind, "left": TIMES[kind]},
        order=None,
        path=[],
        status="building",
    )
