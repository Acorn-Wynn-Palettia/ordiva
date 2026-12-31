"""Portable, single-world saves. Rebuild derived state and validate before swapping a slot."""

import json

from . import wildlife
from .cards import OPS, PRESETS, Invalid, _unique, check, check_recipes, integer, validate
from .game import Game
from .production import weight
from .world import (
    BATTLES,
    BLUEPRINTS,
    CAPACITY,
    CAPITALS,
    CARRIERS,
    CHIP_BATCH,
    CHIP_LIMIT,
    CHIP_TIME,
    DEPLOY_REACH,
    FULL,
    GUIDES,
    HOLD,
    MINE,
    MOBILE,
    NODE_MAX,
    PRODUCERS,
    REPAIR_TIME,
    SIZE,
    STOCK_LIMIT,
    TIMES,
    WEIGHTS,
    WILD,
    WOOD,
    WORLD_VERSION,
    account,
    dist,
    fresh,
    inside,
    pos,
    room_id,
    upgrade_world,
)

MAX_BYTES = 1024 * 1024
MAX_COUNT = 2**53 - 1
TRANSIENT = {"library", "tiles", "effects"}
DISPLAY = {"status", "path", "trace"}


def _pack_seen(seen, radius):
    """Dense worlds can have 145161 explored cells per team. Use one bit per cell."""
    width = 2 * radius + 1
    bits = bytearray((width * width + 7) // 8)
    for s in seen:
        x, y = map(int, s.split(","))
        idx = (y + radius) * width + x + radius
        bits[idx // 8] |= 1 << (idx % 8)
    return bits.hex()


def _unpack_seen(raw, radius):
    width = 2 * radius + 1
    n = width * width
    check(type(raw) is str and len(raw) == 2 * ((n + 7) // 8))
    bits = bytes.fromhex(raw)
    check(bits.hex() == raw and (not n % 8 or bits[-1] >> (n % 8) == 0))
    return sorted(
        f"{idx % width - radius},{idx // width - radius}"
        for idx in range(n)
        if bits[idx // 8] & (1 << (idx % 8))
    )


def export_save(book, key):
    world = book["saves"][key]
    data = {k: v for k, v in world.items() if k not in TRANSIENT}
    data["units"] = {
        uid: {k: v for k, v in u.items() if k not in DISPLAY} for uid, u in world["units"].items()
    }
    if world["mode"] in BATTLES:
        team = world["opponent"]
        data["opponent"] = {
            **team,
            "library": {k: c for k, c in team["library"].items() if k not in PRESETS},
        }
    if world.get("size", SIZE) > SIZE:
        for team in (data, data.get("opponent")):
            if team:
                team["seen"] = _pack_seen(team["seen"], world["radius"])
    payload = {
        "format": "ordiva-save",
        "version": world["version"],
        "world": data,
        "stocks": [t["stock"] for t in world["tiles"]],
        "cards": book["cards"],
        "away": book["away"].get(key, False),
    }
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    check(len(raw.encode()) <= MAX_BYTES, "limit")
    return raw


def merge_deck(existing, cards):
    check(isinstance(cards, dict) and len(cards) <= 80)
    merged = existing.copy()
    ids = {k: k for k in PRESETS}
    for old, card in cards.items():
        check(old.startswith("user") and old[4:].isascii() and old[4:].isdigit())
        validate(card)
        key = next((k for k, v in merged.items() if v == card), None)
        if key is None:
            check(len(merged) < 80, "deckFull")
            key = f"user{len(PRESETS) + len(merged)}"
            merged[key] = card
        ids[old] = key
    return merged, ids


def _unit(sim, uid, u, ids, fields):
    check(u.keys() == fields and u["id"] == uid and str(int(uid)) == uid)
    check(1 <= int(uid) <= sim.g["seq"])
    kind, home = u["kind"], u["home"]
    own = kind not in WILD
    check(kind != "harrier" or sim.g["mode"] != "tutorial")
    if sim.g["mode"] in BATTLES:
        check(own and u["side"] in CAPITALS)
    else:
        check(u["side"] == ("me" if own else "wild"))
    team = account(sim.g, u["side"] if own else "me")
    check(home in sim.g["rooms"] and integer(u["hp"], 1, BLUEPRINTS[kind]["hp"]))
    point = sim.coords(u)
    check(kind in MOBILE or kind == "beacon" or home == sim.rid(point))
    check(integer(u["fuel"], 0, FULL if own and kind in MOBILE else 0))
    check(integer(u["cool"], 0, 6))
    freight = u["freight"]
    check(type(freight) is dict and freight.keys() <= WEIGHTS.keys())
    check(not freight or kind in CARRIERS)
    check(all(integer(n, 1, HOLD) for n in freight.values()) and weight(freight) <= HOLD)
    if u["material"] == "":
        check(integer(u["cargo"], 0, 0))
    else:
        check(
            kind == "worker"
            and integer(u["cargo"], 1, {"wood": WOOD, "credit": MINE}[u["material"]])
        )
    if u["gather"] is not None:
        check(kind == "worker" and sim.tiles[tuple(u["gather"])]["kind"] in NODE_MAX)
        check(all(type(x) is int for x in u["gather"]))
    order = u["order"]
    if order is not None:
        check(own and kind in MOBILE)
        if order["action"] == "home":
            check(order.keys() == {"action"})
        else:
            check(order.keys() == {"action", "x", "y"})
            target = sim.coords(order)
            if order["action"] == "assault":
                check(kind == "guard" and sim.g["mode"] in BATTLES)
            elif order["action"] != "move":
                check(
                    kind == "worker"
                    and sim.tiles[target]["kind"]
                    == {"mine": "crystal", "fell": "tree"}[order["action"]]
                )
    check(type(u["cards"]) is list and len(u["cards"]) == 3)
    for port, key in enumerate(u["cards"]):
        if key is not None:
            key = ids[u["side"]][key]
            card = team["library"][key]
            check(kind in OPS and (kind == "core" and port > 0 or card["target"] == kind))
            check_recipes(card, team["blueprints"])
            u["cards"][port] = key
    check(u["mode"] == "static" or u["mode"] == "main" and u["cards"][0])
    check(point not in sim.blocks)
    sim.blocks.add(point)
    u.update(path=[], trace=[], status="building" if u["job"] else "ready")
    sim.units[uid] = u


def _jobs(units, rooms, size):
    repairing, busy = set(), set()
    for room in rooms.values():
        repair = room["repair"]
        if repair is None:
            continue
        check(repair.keys() == {"id", "left"} and integer(repair["left"], 1, REPAIR_TIME))
        target = units[repair["id"]]
        check(target["side"] == units[room["core"]]["side"])
        # A damaged colonizer may begin founding during a prepaid repair.
        # No other construction site could have been a finished repair target.
        check(target["job"] is None or target["job"]["kind"] == "core")
        check(target["id"] not in repairing)
        repairing.add(target["id"])
    for u in units.values():
        job = u["job"]
        if job is None:
            continue
        check(job.keys() == {"kind", "producer", "left"})
        kind = job["kind"]
        check(integer(job["left"], 1, TIMES[kind]))
        check(not u["order"] and not u["gather"] and not u["cargo"] and not u["cool"])
        producer = units[job["producer"]]
        check(producer["kind"] == PRODUCERS[kind] and producer["side"] == u["side"])
        if kind == "core":
            site = rooms[room_id(*pos(u), size)]
            check(producer is u and pos(site) == pos(u) and not site["core"] and not u["fuel"])
            check(u["freight"].get("credit", 0) >= BLUEPRINTS["worker"]["credit"])
            continue
        check(kind == u["kind"] and not producer["job"] and not u["freight"])
        check(u["home"] == producer["home"])
        check(kind == "beacon" or u["home"] == room_id(*pos(u), size))
        if producer["kind"] != "core":
            check(dist(pos(u), pos(producer)) <= DEPLOY_REACH)
            check(producer["id"] not in busy)
            busy.add(producer["id"])


def _validate_team(sim, w, tick):
    g = sim.g
    for name, spec in w["blueprints"].items():
        check(spec.keys() == {"credit", "wood", "value", "owner"})
        sim.recipe({"name": name, **spec}, g["rooms"][spec["owner"]])
    check(w["stats"].keys() == g["stats"].keys())
    check(all(integer(n, 0, MAX_COUNT) for n in w["stats"].values()))
    check(type(w["seen"]) is list and len(w["seen"]) <= (2 * g["radius"] + 1) ** 2)
    for s in w["seen"]:
        x, y = map(int, s.split(","))
        check(s == f"{x},{y}" and inside((x, y), g["radius"]))
    check(type(w["log"]) is list and len(w["log"]) <= 48)
    for e in w["log"]:
        check(e.keys() == {"code", "tick", "n", "pos"} and integer(e["tick"], 0, tick))
        check(
            e["code"]
            in ("built", "loaded", "unloaded", "defined", "settled", "fallen", "invasion", "won")
        )
        check(
            e["n"] in BLUEPRINTS
            if e["code"] in ("built", "fallen")
            else integer(e["n"], 0, MAX_COUNT)
        )
        p = e["pos"]
        check(
            p is None
            or type(p) is list
            and len(p) == 2
            and all(integer(n, -g["radius"], g["radius"]) for n in p)
        )


def _restore(payload, existing):
    check(payload.keys() == {"format", "version", "world", "stocks", "cards", "away"})
    check(payload["format"] == "ordiva-save" and integer(payload["version"], 1, WORLD_VERSION))
    w = payload["world"]
    check(payload["version"] == w["version"])
    upgrade_world(w)
    g = fresh(w["mode"], w["seed"], size=w["size"], difficulty=w.get("difficulty", "normal"))
    check(w.keys() == g.keys() - TRANSIENT)
    battle = g["mode"] in BATTLES
    if g["size"] > SIZE:
        for side in CAPITALS if battle else ("me",):
            team = account(w, side)
            team["seen"] = _unpack_seen(team["seen"], g["radius"])
    if battle:
        check(w["opponent"].keys() == g["opponent"].keys())
        check(w["nextWave"] is None and w["wave"] == 0 and w["state"] != "endless")
    for k in ("version", "radius", "target"):
        check(type(w[k]) is int and w[k] == g[k])
    check(
        type(payload["away"]) is bool
        and not (payload["away"] and g["mode"] in ("tutorial", "duel"))
    )
    check(w["state"] in ("playing", "endless", "won", "lost"))
    check(integer(w["lesson"], 0, len(GUIDES.get(g["mode"], ()))))
    if g["mode"] == "frontier":
        check(w["automation"].keys() == g["automation"].keys())
        check(all(type(value) is bool for value in w["automation"].values()))
    check(w["nextWave"] is None or integer(w["nextWave"], 1, MAX_COUNT))
    check(all(integer(w[k], 0, MAX_COUNT) for k in ("tick", "seq", "wave")))
    if g["mode"] == "rival":
        strategy = w["opponent"]["strategy"]
        check(strategy.keys() == {"goal", "since", "reports"})
        check(strategy["goal"] is None or strategy["goal"] in g["rooms"])
        check(integer(strategy["since"], 0, w["tick"]))
        check(type(strategy["reports"]) is list and len(strategy["reports"]) <= 24)
        for report in strategy["reports"]:
            check(report.keys() == {"x", "y", "kind", "tick"})
            check(all(integer(n, -g["radius"], g["radius"]) for n in pos(report)))
            check(report["kind"] in BLUEPRINTS and report["kind"] not in WILD)
            check(integer(report["tick"], 0, w["tick"]))
    inbound = w["inbound"]
    check(type(inbound) is list and len(inbound) <= min(7 * w["wave"], 30))
    for u in inbound:
        check(u.keys() == {"x", "y", "kind", "due"})
        check(
            all(type(n) is int for n in pos(u)) and wildlife.gate(pos(u), g["radius"]) is not None
        )
        check(u["kind"] in WILD and not (g["mode"] == "tutorial" and u["kind"] != "raider"))
        check(integer(u["due"], w["tick"] + 1, w["tick"] + wildlife.APPROACH))
    check(type(payload["stocks"]) is list and len(payload["stocks"]) == len(g["tiles"]))
    for t, n in zip(g["tiles"], payload["stocks"], strict=True):
        check(integer(n, 0, NODE_MAX.get(t["kind"], 0)))
        t["stock"] = n

    deck, host_ids = merge_deck(existing, payload["cards"])
    ids = {"me": host_ids}
    if battle:
        guest_deck, ids["opponent"] = merge_deck({}, w["opponent"]["library"])
        w["opponent"]["library"] = {**PRESETS, **guest_deck}
        g["opponent"]["library"] = w["opponent"]["library"]
    g["library"].update(deck)
    fields = g["units"]["1"].keys() - DISPLAY
    g["units"].clear()
    sim = Game(g)
    for side in ids:
        controller = sim if side == "me" else sim.other
        _validate_team(controller, account(w, side), w["tick"])
    check(w["rooms"].keys() == g["rooms"].keys())
    for rid, r in w["rooms"].items():
        base = g["rooms"][rid]
        check(r.keys() == base.keys())
        for k in ("id", "cx", "cy", "x", "y"):
            check(type(r[k]) is type(base[k]) and r[k] == base[k])
        check(integer(r["credit"], 0, CAPACITY))
        check(integer(r["chipTicks"], 0, CHIP_TIME) and type(r["autoChips"]) is bool)
        # Old capitals may still be spending a legacy stock above the production ceiling.
        limit = CHIP_LIMIT - CHIP_BATCH if r["chipTicks"] else STOCK_LIMIT
        check(integer(r["chips"], 0, limit))
        if r["core"] is not None:
            side = w["units"][r["core"]]["side"]
            check(r["custom"].keys() <= account(g, side)["blueprints"].keys())
        else:
            check(
                not r["custom"]
                and not any(
                    r[k] for k in ("credit", "wood", "alloy", "chips", "chipTicks", "autoChips")
                )
            )
        check(
            all(integer(n, 0, STOCK_LIMIT) for n in (r["wood"], r["alloy"], *r["custom"].values()))
        )
    g["seq"] = w["seq"]
    check(len(w["units"]) <= 160)
    for uid, u in w["units"].items():
        _unit(sim, uid, u, ids, fields)
        if u["kind"] == "core":
            room = w["rooms"][u["home"]]
            check(room["core"] == uid and pos(room) == pos(u))
    for rid, r in w["rooms"].items():
        if r["core"] is not None:
            core = sim.units[r["core"]]
            check(core["kind"] == "core" and core["home"] == rid)
    if battle:
        for side, rid in CAPITALS.items():
            uid = w["rooms"][rid]["core"]
            check((uid is None) == (w["state"] == ("lost" if side == "me" else "won")))
            check(not uid or sim.units[uid]["side"] == side)
            check(sum(u["side"] == side for u in sim.units.values()) <= 65)
        for u in sim.units.values():
            home = w["rooms"][u["home"]]["core"]
            if home:
                check(sim.units[home]["side"] == u["side"])
            else:
                check(u["home"] == CAPITALS[u["side"]])
    else:
        check((w["rooms"]["0,0"]["core"] is None) == (w["state"] == "lost"))
    _jobs(sim.units, w["rooms"], g["size"])
    g.update(w)
    Game(g).observe()
    return g, deck, payload["away"]


def restore_save(text, existing):
    try:
        check(type(text) is str and 0 < len(text.encode()) <= MAX_BYTES)
        return _restore(json.loads(text, object_pairs_hook=_unique), existing)
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError) as exc:
        if isinstance(exc, Invalid) and str(exc) == "deckFull":
            raise
        raise Invalid("badSave") from exc
