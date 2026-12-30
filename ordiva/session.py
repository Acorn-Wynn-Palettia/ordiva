"""Save slots shared by native Python and the in-browser Python worker."""

import json
import time

from . import VERSION
from .backup import export_save, restore_save
from .cards import PRESETS, check, integer
from .game import RULES, Game
from .world import BLUEPRINTS, HALF, MODES, dist, fresh, pos

SLOTS = 4
AWAY_MAX = 300


def initial():
    g = fresh(seed=3)
    return {
        "schema": 1,
        "rev": 0,
        "slot": "0",
        "saves": {"0": g},
        "cards": {},
        "savedAt": {"0": int(time.time())},
        "away": {},
    }


def load(serialized):
    book = json.loads(serialized) if serialized else initial()
    check(book["schema"] == 1, "version")
    return book


def player_view(g):
    if g["radius"] == HALF:
        return g
    seen = set(g["seen"])
    allies = [u for u in g["units"].values() if u["side"] == "me"]

    def visible(obj):
        return any(dist(pos(a), pos(obj)) <= BLUEPRINTS[a["kind"]]["sight"] for a in allies)

    tiles = []
    for t in g["tiles"]:
        if f"{t['x']},{t['y']}" in seen:
            tiles.append(t if not t["stock"] or visible(t) else {**t, "stock": -1})
    return {
        **g,
        "tiles": tiles,
        "units": {uid: u for uid, u in g["units"].items() if u["side"] == "me" or visible(u)},
    }


def state(book, result=None):
    g = book["saves"][book["slot"]]
    return {
        "version": VERSION,
        "rev": book["rev"],
        "slot": book["slot"],
        "slots": [
            {
                "mode": s["mode"],
                "seed": s["seed"],
                "tick": s["tick"],
                "state": s["state"],
                "saved": book["savedAt"][str(i)],
            }
            if (s := book["saves"].get(str(i)))
            else None
            for i in range(SLOTS)
        ],
        "away": book["away"].get(book["slot"], False),
        "awayMax": AWAY_MAX,
        "world": player_view({**g, "library": {**PRESETS, **book["cards"]}}),
        "rules": RULES,
        "result": result,
    }


def request(book, cmd, now=None):
    """Run inside the caller's atomic save transaction. No I/O or hidden timers."""
    check(isinstance(cmd, dict))
    now = int(time.time() if now is None else now)
    if cmd.get("op") == "read":
        return state(book)
    check(type(cmd.get("rev")) is int and cmd["rev"] == book["rev"], "stale")
    op = cmd.get("op")
    result = None
    if op in ("new", "switch", "export", "restore"):
        target = cmd.get("slot")
        check(integer(target, 0, SLOTS - 1))
        key = str(target)
        if op == "export":
            check(key in book["saves"], "missing")
            return state(book, export_save(book, key))
        if op in ("new", "restore"):
            check(key not in book["saves"] or cmd.get("overwrite") is True, "confirm")
        if op == "restore":
            g, cards, away = restore_save(cmd.get("text"), book["cards"])
            book["saves"][key] = g
            book["cards"] = cards
            book["away"][key] = away
            book["savedAt"][key] = now
        elif op == "new":
            check(cmd.get("mode") in MODES)
            game = fresh(cmd["mode"], cmd.get("seed"), book["cards"])
            Game(game).observe()
            book["saves"][key] = game
            book["savedAt"][key] = now
            book["away"][key] = False
        check(key in book["saves"], "missing")
        book["slot"] = key
    else:
        key = book["slot"]
        g = book["saves"][key]
        g["library"] = {**PRESETS, **book["cards"]}
        if op == "away":
            check(g["mode"] != "tutorial" and isinstance(cmd.get("enabled"), bool))
            book["away"][key] = cmd["enabled"]
        elif op == "wake":
            check(book["away"].get(key), "denied")
            elapsed = min(max(0, now - book["savedAt"][key]), AWAY_MAX)
            sim = Game(g)
            before = g["tick"]
            sim.advance(elapsed)
            result = g["tick"] - before
        else:
            result = Game(g).run(cmd)
            if op == "register":
                book["cards"] = {k: c for k, c in g["library"].items() if k not in PRESETS}
        book["savedAt"][key] = now
    book["rev"] += 1
    return state(book, result)


def apply(serialized, payload, now=None):
    """The standalone worker commits the next book only after a successful reply."""
    from .cards import Invalid

    try:
        book = load(serialized)
        cmd = json.loads(payload)
        result = request(book, cmd, now)
        return json.dumps(
            {
                "data": result,
                "next": book if cmd.get("op") not in ("read", "export") or not serialized else None,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    except Invalid as exc:
        return json.dumps({"error": str(exc)})
