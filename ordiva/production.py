"""Assembly and freight rules used by live commands and portable save validation."""

from .cards import check
from .world import (
    BLUEPRINTS,
    CAPACITY,
    CARRIERS,
    CHIP_BATCH,
    CHIP_LIMIT,
    DEPLOY_REACH,
    HOLD,
    LOADS,
    PRICES,
    PRODUCERS,
    REPAIR_HP,
    STOCK_LIMIT,
    TIMES,
    WEIGHTS,
    dist,
    pos,
)


def weight(cargo):
    return sum(WEIGHTS[k] * v for k, v in cargo.items())


def transfer(ship, room, preset=None):
    """Physical loading at a dock, with no remote transfer or invisible overdraft."""
    check(ship["kind"] in CARRIERS, "wrongKind")
    check(dist(pos(ship), pos(room)) <= DEPLOY_REACH, "nearBase")
    cargo = ship["freight"]
    moved = {}
    if preset is not None:
        check(type(preset) is str and preset in LOADS, "badLoad")
        free = HOLD - weight(cargo)
        for key, target in LOADS[preset].items():
            n = min(room[key], target - cargo.get(key, 0), free // WEIGHTS[key])
            if n > 0:
                moved[key] = n
                free -= n * WEIGHTS[key]
        check(moved, "noLoad")
        for k, n in moved.items():
            room[k] -= n
            cargo[k] = cargo.get(k, 0) + n
    else:
        limits = {
            "credit": CAPACITY,
            "chips": CHIP_LIMIT - (CHIP_BATCH if room["chipTicks"] else 0),
        }
        for k, amount in cargo.items():
            n = min(amount, limits.get(k, STOCK_LIMIT) - room[k])
            if n > 0:
                moved[k] = n
        check(moved, "noUnload")
        for k, n in moved.items():
            room[k] += n
            cargo[k] -= n
            if not cargo[k]:
                del cargo[k]
    return moved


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
