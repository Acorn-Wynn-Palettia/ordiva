"""Portable, single-world saves. Rebuild derived state and validate before swapping a slot."""

import json

from .cards import OPS, PRESETS, Invalid, _unique, check, check_recipes, integer, validate
from .game import Game
from .world import (
    BLUEPRINTS,
    CAPACITY,
    FULL,
    LESSONS,
    MINE,
    MOBILE,
    NODE_MAX,
    STOCK_LIMIT,
    WOOD,
    fresh,
    inside,
    pos,
    room_id,
)

MAX_BYTES = 1024 * 1024
MAX_COUNT = 2**53 - 1
TRANSIENT = {"library", "tiles", "effects"}
DISPLAY = {"status", "path", "trace"}


def export_save(book, key):
    world = book["saves"][key]
    data = {k: v for k, v in world.items() if k not in TRANSIENT}
    data["units"] = {
        uid: {k: v for k, v in u.items() if k not in DISPLAY} for uid, u in world["units"].items()
    }
    payload = {
        "format": "ordiva-save",
        "version": 1,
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
    own = kind != "raider"
    check(u["side"] == ("me" if own else "wild"))
    check(home in sim.g["rooms"] and integer(u["hp"], 1, BLUEPRINTS[kind]["hp"]))
    point = sim.coords(u)
    check(kind in MOBILE or home == room_id(*point))
    check(integer(u["fuel"], 0, FULL if own and kind in MOBILE else 0))
    check(integer(u["cool"], 0, 6))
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
        check(kind in ("worker", "guard"))
        if order["action"] == "home":
            check(order.keys() == {"action"})
        else:
            check(order.keys() == {"action", "x", "y"})
            target = sim.coords(order)
            if order["action"] != "move":
                check(
                    kind == "worker"
                    and sim.tiles[target]["kind"]
                    == {"mine": "crystal", "fell": "tree"}[order["action"]]
                )
    check(type(u["cards"]) is list and len(u["cards"]) == 3)
    for port, key in enumerate(u["cards"]):
        if key is not None:
            card = sim.g["library"][ids[key]]
            check(kind in OPS and (kind == "core" and port > 0 or card["target"] == kind))
            check_recipes(card, sim.g["blueprints"])
            u["cards"][port] = ids[key]
    check(u["mode"] == "static" or u["mode"] == "main" and u["cards"][0])
    check(point not in sim.blocks)
    sim.blocks.add(point)
    u.update(path=[], trace=[], status="ready")
    sim.units[uid] = u


def _restore(payload, existing):
    check(payload.keys() == {"format", "version", "world", "stocks", "cards", "away"})
    check(payload["format"] == "ordiva-save" and integer(payload["version"], 1, 1))
    w = payload["world"]
    g = fresh(w["mode"], w["seed"])
    check(w.keys() == g.keys() - TRANSIENT)
    for k in ("version", "radius", "target"):
        check(type(w[k]) is int and w[k] == g[k])
    check(type(payload["away"]) is bool and not (payload["away"] and g["mode"] == "tutorial"))
    check(w["state"] in ("playing", "endless", "won", "lost"))
    check(integer(w["chips"], 0, STOCK_LIMIT) and integer(w["lesson"], 0, len(LESSONS)))
    check(w["nextWave"] is None or integer(w["nextWave"], 1, MAX_COUNT))
    check(w["stats"].keys() == g["stats"].keys())
    check(
        all(
            integer(n, 0, MAX_COUNT) for n in (w["tick"], w["seq"], w["wave"], *w["stats"].values())
        )
    )
    check(type(w["seen"]) is list and len(w["seen"]) <= (2 * g["radius"] + 1) ** 2)
    for s in w["seen"]:
        x, y = map(int, s.split(","))
        check(s == f"{x},{y}" and inside((x, y), g["radius"]))
    check(type(payload["stocks"]) is list and len(payload["stocks"]) == len(g["tiles"]))
    for t, n in zip(g["tiles"], payload["stocks"], strict=True):
        check(integer(n, 0, NODE_MAX.get(t["kind"], 0)))
        t["stock"] = n

    deck, ids = merge_deck(existing, payload["cards"])
    g["library"].update(deck)
    fields = g["units"]["1"].keys() - DISPLAY
    g["units"].clear()
    sim = Game(g)
    for name, spec in w["blueprints"].items():
        check(spec.keys() == {"credit", "wood", "value", "owner"})
        sim.recipe({"name": name, **spec}, g["rooms"][spec["owner"]])
    check(w["rooms"].keys() == g["rooms"].keys())
    for rid, r in w["rooms"].items():
        base = g["rooms"][rid]
        check(r.keys() == base.keys())
        for k in ("id", "cx", "cy", "x", "y"):
            check(type(r[k]) is type(base[k]) and r[k] == base[k])
        check(integer(r["credit"], 0, CAPACITY))
        check(r["custom"].keys() <= g["blueprints"].keys())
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
    check((w["rooms"]["0,0"]["core"] is None) == (w["state"] == "lost"))
    check(type(w["log"]) is list and len(w["log"]) <= 48)
    for e in w["log"]:
        check(e.keys() == {"code", "tick", "n", "pos"} and integer(e["tick"], 0, w["tick"]))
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
