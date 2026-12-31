"""Save slots shared by native Python and the in-browser Python worker."""

import json
import time
from functools import lru_cache

from . import VERSION, wildlife
from .backup import export_save, restore_save
from .cards import PRESETS, check, integer
from .game import RULES, Game
from .network import Network
from .production import job_active
from .world import (
    BATTLES,
    HALF,
    MODES,
    NODE_MAX,
    SIZE,
    account,
    capital,
    fresh,
    pos,
    sight,
    upgrade_world,
)

SLOTS = 4
AWAY_MAX = 300


def initial():
    g = fresh(seed=3)
    return {
        "schema": 3,
        "rev": 0,
        "slot": "0",
        "saves": {"0": g},
        "cards": {},
        "savedAt": {"0": int(time.time())},
        "away": {},
    }


@lru_cache(maxsize=SLOTS)
def _terrain(mode, seed, size):
    # Only the immutable layout is shared, never a world's mutable resource balances.
    return tuple(fresh(mode, seed, size=size)["tiles"])


def storage(book):
    """Reduce JSON round trips through both SQLite and the Web worker."""
    saves = {}
    for slot, g in book["saves"].items():
        if g["size"] < 63:
            saves[slot] = g
            continue
        data = g.copy()
        data["stocks"] = [t["stock"] for t in data.pop("tiles")]
        saves[slot] = data
    return {**book, "saves": saves}


def load(serialized):
    book = json.loads(serialized) if serialized else initial()
    check(integer(book["schema"], 1, 3), "version")
    for g in book["saves"].values():
        upgrade_world(g)
        if g["mode"] in BATTLES:
            # The second seat keeps its own deck inside the save. Add new built-ins
            # to existing worlds just as we do for the host in state() and request().
            team = g["opponent"]
            team["library"] = {**PRESETS, **team["library"]}
        if "stocks" in g:
            terrain = _terrain(g["mode"], g["seed"], g["size"])
            stocks = g.pop("stocks")
            check(len(stocks) == len(terrain), "version")
            g["tiles"] = [{**tile, "stock": n} for tile, n in zip(terrain, stocks, strict=True)]
    book["schema"] = 3
    return book


def _visible(g, side):
    if g["radius"] == HALF:
        return g
    team = account(g, side)
    seen, live = set(team["seen"]), sight(g, side)
    tiles = [
        t if t["kind"] not in NODE_MAX or pos(t) in live else {**t, "stock": -1}
        for t in g["tiles"]
        if f"{t['x']},{t['y']}" in seen
    ]
    view = {**g, **team, "tiles": tiles, "units": {}}
    battle = g["mode"] in BATTLES
    for uid, u in g["units"].items():
        if u["side"] == side:
            view["units"][uid] = u if side == "me" else {**u, "side": "me"}
        elif pos(u) in live:
            if not battle:
                view["units"][uid] = u
                continue
            # Return the silhouette and damage, never the other seat's orders,
            # economic data, card identifiers or execution trace.
            view["units"][uid] = {
                **{k: u[k] for k in ("id", "kind", "x", "y", "hp")},
                "side": "enemy",
                "cards": [None] * 3,
                "trace": [],
                "path": [],
            }
    view["effects"] = [
        fx
        for fx in g["effects"]
        if tuple(fx["p"]) in live
        and (fx["type"] == "enter" or not fx["to"] or tuple(fx["to"]) in live)
    ]
    if not battle:
        return view

    view.pop("opponent")
    view.pop("strategy", None)
    view.pop("seq")
    view["capital"] = capital(g, side)
    view["enemyCapital"] = capital(g, "opponent" if side == "me" else "me")
    view["rooms"] = {}
    for rid, room in g["rooms"].items():
        core = g["units"].get(room["core"])
        if core and core["side"] != side:
            visible = pos(core) in live
            room = {
                **room,
                "credit": 0,
                "wood": 0,
                "alloy": 0,
                "chips": 0,
                "chipTicks": 0,
                "autoChips": False,
                "custom": {},
                "repair": None,
                "core": core["id"] if visible else None,
                "enemy": visible or rid == view["enemyCapital"],
            }
            if not room["enemy"]:
                room.pop("enemy")
        view["rooms"][rid] = room
    events = view["effects"]
    view["effects"] = []
    for fx in events:
        if fx["type"] == "chips" and not any(
            u["kind"] == "core" and u["side"] == "me" and pos(u) == tuple(fx["p"])
            for u in view["units"].values()
        ):
            continue
        if side != "me" and fx["type"] in ("shot", "hit"):
            fx = {**fx, "type": "hit" if fx["type"] == "shot" else "shot"}
        view["effects"].append(fx)
    if side != "me":
        view["state"] = {"won": "lost", "lost": "won"}.get(g["state"], g["state"])
    return view


def player_view(g, side="me"):
    view = dict(_visible(g, side))
    pending = view.pop("inbound")
    view["raidActive"] = bool(pending) or any(u["side"] == "wild" for u in g["units"].values())
    # Reveal the gate of a visible approach only, never the fogged attacker.
    view["gates"] = []
    if pending:
        live = None if g["mode"] == "tutorial" else sight(g, side)
        for u in pending:
            point = wildlife.gate(pos(u), g["radius"])
            if live is None or point in live:
                view["gates"].append(point)
    net = Network(g, side)
    view["network"] = net.nodes
    # Send only our actual source. The nearest foreign island on the same
    # team may cover a building without supplying any of its operations.
    units = dict(view["units"])
    for uid, u in view["units"].items():
        if u["side"] != "me":
            continue
        node = net.connection(u)
        online = node is not None and (not u["job"] or job_active(net, g["units"], u))
        units[uid] = {**u, "online": online, "via": node["id"] if online else None}
    view["units"] = units
    return view


def state(book, result=None, *, side="me"):
    g = book["saves"][book["slot"]]
    return {
        "version": VERSION,
        "rev": book["rev"],
        "slot": book["slot"],
        "slots": [
            {
                "mode": s["mode"],
                "seed": s["seed"],
                "size": s["size"],
                "difficulty": s.get("difficulty"),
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
        "world": player_view({**g, "library": {**PRESETS, **book["cards"]}}, side),
        "rules": RULES,
        "result": result,
    }


def request(book, cmd, now=None, *, side="me", joined=False):
    """Run inside the caller's atomic save transaction. No I/O or hidden timers."""
    check(isinstance(cmd, dict))
    now = int(time.time() if now is None else now)
    current = book["saves"][book["slot"]]
    if side != "me":
        check(side == "opponent" and current["mode"] == "duel" and joined, "denied")
        check(
            cmd.get("op") not in ("new", "switch", "export", "restore", "away", "wake", "tick"),
            "denied",
        )
    if cmd.get("op") == "read":
        return state(book, side=side)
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
            game = fresh(
                cmd["mode"],
                cmd.get("seed"),
                book["cards"],
                size=cmd.get("size", SIZE),
                difficulty=cmd.get("difficulty", "normal"),
            )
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
        if g["mode"] == "duel":
            check(joined, "awaitGuest")
        if op == "away":
            check(g["mode"] not in ("tutorial", "duel") and isinstance(cmd.get("enabled"), bool))
            book["away"][key] = cmd["enabled"]
        elif op == "wake":
            check(book["away"].get(key), "denied")
            elapsed = min(max(0, now - book["savedAt"][key]), AWAY_MAX)
            sim = Game(g)
            before = g["tick"]
            sim.advance(elapsed)
            result = g["tick"] - before
        else:
            result = Game(g, side).run(cmd)
            if op == "register" and side == "me":
                book["cards"] = {k: c for k, c in g["library"].items() if k not in PRESETS}
        book["savedAt"][key] = now
    book["rev"] += 1
    return state(book, result, side=side)


def apply(serialized, payload, now=None):
    """The standalone worker commits the next book only after a successful reply."""
    from .cards import Invalid

    try:
        book = load(serialized)
        cmd = json.loads(payload)
        result = request(book, cmd, now)
        # The portable worker has no guest listener. Never commit an unplayable slot.
        check(result["world"]["mode"] != "duel", "desktopOnly")
        return json.dumps(
            {
                "data": result,
                "next": storage(book)
                if cmd.get("op") not in ("read", "export") or not serialized
                else None,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
    except Invalid as exc:
        return json.dumps({"error": str(exc)})
