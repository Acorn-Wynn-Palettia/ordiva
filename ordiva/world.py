"""World generation, room transforms and four-way navigation."""

from collections import deque
from heapq import heappop, heappush
from random import Random

from .cards import FEE, PRESETS, check, integer

SIZES = (15, 31, 63, 127)
SIZE = SIZES[0]
HALF = SIZE // 2
CAPACITY = 9999
STOCK_LIMIT = 999
FULL = 48
MINE = 64
WOOD = 4
DEPLOY_REACH = 3
START_CHIPS = 14
# Limit stored fabrication, never the number of already installed cards.
CHIP_LIMIT = 16
CHIP_BATCH = 2
CHIP_TIME = 24
CHIP_TARGET = 4
CHIP_RESERVE = {"credit": 100, "wood": 2}
WORLD_VERSION = 5
NODE_MAX = {"crystal": 192, "tree": 12}
# Construction costs include the mobile's starting wallet. Data is shared
# with React in the rules response, so changing a price changes its tooltip.
BLUEPRINTS = {
    "worker": {"credit": 68, "hp": 35, "sight": 6},
    "tower": {"credit": 65, "wood": 2, "hp": 95, "sight": 6, "range": 5},
    "forge": {"credit": 45, "wood": 2, "hp": 85, "sight": 4},
    "wall": {"credit": 12, "wood": 1, "hp": 115, "sight": 1},
    "guard": {"credit": 98, "wood": 2, "hp": 75, "sight": 8, "range": 3},
    "barracks": {"credit": 76, "wood": 4, "hp": 120, "sight": 5},
    "colonist": {"credit": 92, "wood": 2, "hp": 65, "sight": 6},
    "freighter": {"credit": 78, "wood": 2, "hp": 55, "sight": 5},
    "beacon": {"credit": 95, "wood": 4, "alloy": 3, "hp": 140, "sight": 10},
    "core": {"hp": 180, "sight": 8},
    "raider": {"hp": 30, "sight": 6, "range": 1},
    "harrier": {"hp": 30, "sight": 6, "range": 1},
}
WILD = ("raider", "harrier")
CARRIERS = ("colonist", "freighter")
MOBILE = ("worker", "guard", *CARRIERS, *WILD)
# Assembly occupies its tile from the moment materials are committed.
TIMES = {
    "worker": 3,
    "guard": 5,
    "colonist": 6,
    "freighter": 4,
    "barracks": 6,
    "wall": 2,
    "tower": 5,
    "forge": 5,
    "beacon": 4,
    "core": 8,
}
PRODUCERS = {kind: "core" for kind in TIMES}
PRODUCERS.update(guard="barracks", freighter="forge", core="colonist")
REPAIR_TIME, REPAIR_HP = 6, 24
HOLD = 384
WEIGHTS = {"credit": 1, "wood": 8, "alloy": 16, "chips": 24}
STORAGE_LIMITS = {
    "credit": CAPACITY,
    "wood": STOCK_LIMIT,
    "alloy": STOCK_LIMIT,
    "chips": CHIP_LIMIT,
}
# Targets, not incremental amounts. Topping up a partial load cannot exceed the hold.
LOADS = {
    "half": {"credit": 192, "wood": 12, "alloy": 3, "chips": 2},
    "third": {"credit": 128, "wood": 12, "alloy": 4, "chips": 4},
    "kits": {"credit": 128, "wood": 8, "alloy": 3, "chips": 6},
    "funds": {"credit": 384},
    "metal": {"credit": 64, "wood": 12, "alloy": 14},
}
LAYERS = ("credit", "wood", "alloy")
PRICES = {
    "smelt": {"credit": 28, "wood": 2},
    "chips": {"credit": 48, "wood": 2},
    "repair": {"credit": 12},
    "shot": {"credit": 2},
    "expand": {"credit": 45, "wood": 6, "alloy": 2},
}
STEPS = ((1, 0), (0, 1), (-1, 0), (0, -1))
DIFFICULTIES = ("easy", "normal", "hard")
BATTLES = ("duel", "rival")
CAPITALS = {"me": "-1,0", "opponent": "1,0"}
MODES = ("tutorial", "frontier", "peaceful", *BATTLES)
LESSONS = ("income", "timber", "tower", "forge", "alloy", "beacon", "battle")
FRONTIER_LESSONS = ("supply", "bridge", "settle", "recruit", "deliver")
GUIDES = {"tutorial": LESSONS, "frontier": FRONTIER_LESSONS}


def account(g, side):
    """The original world fields are the host account, including in older saves."""
    return g if side == "me" else g["opponent"]


def capital(g, side):
    return CAPITALS[side] if g["mode"] in BATTLES else "0,0"


def sight(g, side):
    """Current sensor footprint. Exploration is its history, never live intelligence."""
    radius = g["radius"]
    result = set()
    for u in g["units"].values():
        if u["side"] != side or u.get("job"):
            continue
        x, y = pos(u)
        r = BLUEPRINTS[u["kind"]]["sight"]
        for i in range(max(-radius, x - r), min(radius, x + r) + 1):
            dy = r - abs(i - x)
            for j in range(max(-radius, y - dy), min(radius, y + dy) + 1):
                result.add((i, j))
    return result


def region(x, size=SIZE):
    return (x + size // 2) // size


def room_id(x, y, size=SIZE):
    return f"{region(x, size)},{region(y, size)}"


def local(x, size=SIZE):
    return x - size * region(x, size)


def absolute(room, offset, size=SIZE):
    return room * size + offset


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def pos(obj):
    return (obj["x"], obj["y"])


def neighbors(p):
    x, y = p
    for dx, dy in STEPS:
        yield x + dx, y + dy


def inside(p, radius):
    return max(abs(p[0]), abs(p[1])) <= radius


def _path_to(point, parents):
    path = []
    while parents[point] is not None:
        path.append(point)
        point = parents[point]
    return path[::-1]


def _two_way(start, targets, clear, limit):
    """Bidirectional A*. A wall around either end quickly exhausts that side.

    Both priorities independently bound the shortest possible route. Merely
    meeting in the middle is not sufficient to prove a route is shortest.
    """
    queues = ([(0, 0, start)], [])
    for end in targets:
        heappush(queues[1], (dist(start, end), 0, end))
    parents = ({start: None}, dict.fromkeys(targets))
    costs = ({start: 0}, dict.fromkeys(targets, 0))
    best = float("inf") if limit is None else limit + 1
    meet = None
    side = 0
    while queues[0] and queues[1]:
        if max(queues[0][0][0], queues[1][0][0]) >= best:
            break
        queue, own, other = queues[side], costs[side], costs[1 - side]
        _, negative, p = heappop(queue)
        if -negative != own[p]:
            continue
        steps = own[p] + 1
        for cell in neighbors(p):
            if (cell in own and own[cell] <= steps) or (cell != start and not clear(cell)):
                continue
            h = dist(cell, start) if side else min(dist(cell, end) for end in targets)
            if steps + h >= best:
                continue
            own[cell], parents[side][cell] = steps, p
            heappush(queue, (steps + h, -steps, cell))
            if cell in other and steps + other[cell] < best:
                best, meet = steps + other[cell], cell
        side = 1 - side
    if meet is None:
        return None
    path = _path_to(meet, parents[0])
    while parents[1][meet] is not None:
        meet = parents[1][meet]
        path.append(meet)
    return path


def route(start, targets, blocks, radius, *, limit=None, room=None, allowed=None, size=SIZE):
    """Shortest path. An empty route means already there, None means unreachable."""
    if start in targets:
        return []

    def clear(p):
        return (
            inside(p, radius)
            and p not in blocks
            and (allowed is None or p in allowed)
            and (room is None or room_id(*p, size) == room)
        )

    targets = {p for p in targets if clear(p)}
    if not targets:
        return None
    # Open-world raids can start next to a completely sealed dock. Distance
    # alone would pick a full-world flood fill even for these short trips.
    if radius > 22 and (
        (allowed is None and room is None and limit is None)
        or min(dist(start, p) for p in targets) > 18
    ):
        return _two_way(start, targets, clear, limit)
    via = {start: None}
    queue = deque([(start, 0)])
    while queue:
        p, depth = queue.popleft()
        if limit is not None and depth >= limit:
            continue
        for cell in neighbors(p):
            if cell in via or not clear(cell):
                continue
            via[cell] = p
            if cell in targets:
                return _path_to(cell, via)
            queue.append((cell, depth + 1))
    return None


def add_unit(g, kind, x, y, home, card=None, side="me"):
    g["seq"] += 1
    u = {
        "id": str(g["seq"]),
        "kind": kind,
        "side": side,
        "home": home,
        "x": x,
        "y": y,
        "hp": BLUEPRINTS[kind]["hp"],
        "fuel": FULL if kind in MOBILE and kind not in WILD else 0,
        "job": None,
        "freight": {},
        "cargo": 0,
        "gather": None,
        "material": "",
        "cards": [card, None, None],
        "mode": "main" if card else "static",
        "status": "ready",
        "order": None,
        "path": [],
        "cool": 0,
        "trace": [],
    }
    g["units"][u["id"]] = u
    return u


def _land(cx, cy, rng, starter, size):
    """Terrain is fixed by the seed. Roads to each border are kept passable."""
    sx, sy = rng.choice([(1, -1), (-1, 1), (1, 1), (-1, -1), (0, 1), (1, 0), (0, -1)])
    if starter:
        # Same paths for the first lesson, with different controller placement.
        sx, sy = rng.choice([(-1, 0), (0, 0), (0, 1), (1, 0)])
    tiles = {}
    clear = {(x, y) for x in range(-2, 3) for y in range(-2, 3)}
    clear |= {(x, 0) for x in range(-7, 8)} | {(0, y) for y in range(-7, 8)}
    for x, y in ((-5, -2), (3, -5), (5, 2), (-3, 5)):
        if not starter:
            x, y = x + rng.choice([-1, 0, 1]), y + rng.choice([-1, 0, 1])
        tiles[x, y] = "crystal"
    if starter:
        for cell in [(-3, -1), (4, -2), (2, 4), (-6, 4)]:
            tiles[cell] = "crystal"
    # Small groves and ponds, with broken natural outlines.
    patches = [
        (-6, -5, "tree", 6),
        (1, -6, "tree", 4),
        (6, -2, "tree", 4),
        (-5, 2, "tree", 4),
        (-2, 4, "tree", 3),
        (4, 5, "tree", 4),
        (4, -4, "water", 7),
        (-4, 5, "water", 6),
        (-3, -4, "rock", 3),
        (5, 3, "rock", 3),
        (-6, 1, "rock", 2),
    ]
    flip = 1 if starter else rng.choice([-1, 1])
    for x, y, typ, amount in patches:
        patch = [(flip * x, y)]
        for _ in range(amount * 6):
            cell = (
                patch[0]
                if len(patch) == 1 and _ == 0
                else rng.choice(list(neighbors(rng.choice(patch))))
            )
            if cell in clear or cell in tiles or not inside(cell, HALF):
                continue
            tiles[cell] = typ
            patch.append(cell)
            if len(patch) > amount:
                break
    # Two near deposits and groves have open road approaches from the dock.
    # Do not make a playable starting economy depend on a random pond.
    if not starter:
        tiles[-3, -1] = tiles[3, -1] = "crystal"
        tiles[-1, 3] = "tree"
    tiles[-1, -3] = "tree"
    tiles[3, 1] = "tree"
    # The central 15×15 opening remains byte-for-byte reproducible for old seeds.
    # Larger islands add sparse resource patches and leave all axial roads open.
    half = size // 2
    if size > SIZE:
        for ox in range(-half, half + 1, 12):
            for oy in range(-half, half + 1, 12):
                for kind in ("tree", "crystal", rng.choice(("water", "rock"))):
                    x, y = ox + rng.randrange(12), oy + rng.randrange(12)
                    if kind == "crystal":
                        patch = [(x, y)]
                    else:
                        patch = [(x, y), (x + 1, y), (x, y + 1)]
                    for a, b in patch:
                        if a and b and HALF < max(abs(a), abs(b)) <= half and (a, b) not in tiles:
                            tiles[a, b] = kind
    return (cx + sx, cy + sy), [
        {"x": cx + x, "y": cy + y, "kind": k, "stock": NODE_MAX.get(k, 0)}
        for (x, y), k in tiles.items()
    ]


def _upgrade_inventory(g):
    """Move an old team's stock once, without multiplying it across its colonies."""
    version = g["version"]
    check(integer(version, 1, WORLD_VERSION), "version")
    battle = g["mode"] in BATTLES
    check(version == (2 if battle else 1), "version")
    for room in g["rooms"].values():
        check(not {"chips", "chipTicks", "autoChips"}.intersection(room), "version")
        room.update(chips=0, chipTicks=0, autoChips=False)
    for side in CAPITALS if battle else ("me",):
        stock = account(g, side).pop("chips")
        check(integer(stock, 0, STOCK_LIMIT), "version")
        base = g["rooms"][capital(g, side)]
        if base["core"]:
            base["chips"] = stock
    g["version"] = 3


def mark_nests(g):
    """Mark four seeded outcrops without moving resources or invalidating old paths."""
    if g["mode"] not in ("peaceful", "frontier"):
        return
    rocks = [t for t in g["tiles"] if t["kind"] == "rock" and dist(pos(t), (0, 0)) >= 12]
    for dx, dy in STEPS:
        if not rocks:
            break
        target = dx * 17, dy * 17
        lair = min(rocks, key=lambda t: dist(pos(t), target))
        lair["nest"] = True
        rocks.remove(lair)


def _upgrade_production(g):
    """Existing units are fully commissioned. Never bill an old save twice."""
    check("size" not in g, "version")
    check("inbound" not in g, "version")
    g["inbound"] = []
    if g["mode"] == "rival":
        check("difficulty" not in g and "strategy" not in g["opponent"], "version")
        g["difficulty"] = "normal"
        g["opponent"]["strategy"] = strategy()
    if "tiles" in g:
        mark_nests(g)
    g["size"] = SIZE
    if g["mode"] == "tutorial":
        # The former recipe step (index five) and the following beacon step
        # now both lead to the beacon. Preserve previous skips and completion.
        check(integer(g["lesson"], 0, len(LESSONS) + 1))
        if g["lesson"] > 5:
            g["lesson"] -= 1
    for room in g["rooms"].values():
        check("repair" not in room, "version")
        room["repair"] = None
    for unit in g["units"].values():
        check(not {"job", "freight"}.intersection(unit), "version")
        unit.update(job=None, freight={})
        if (
            g["mode"] not in BATTLES
            and unit["kind"] in MOBILE
            and unit["side"] == "me"
            and unit["home"] != "0,0"
            and not g["rooms"][unit["home"]]["core"]
        ):
            unit.update(home="0,0", order={"action": "home"}, gather=None)
    g["version"] = 4


def _add_guide(g):
    if g["mode"] == "frontier":
        # Remember real card actions even if the player does them before the prompt.
        check("automation" not in g, "version")
        g["automation"] = {"train": False, "haul": False}


def upgrade_world(g):
    check(integer(g["version"], 1, WORLD_VERSION), "version")
    if g["version"] < 3:
        _upgrade_inventory(g)
    if g["version"] < 4:
        _upgrade_production(g)
    if g["version"] < 5:
        _add_guide(g)
        g["version"] = 5


def strategy():
    return {"goal": None, "since": 0, "reports": []}


def fresh(mode="tutorial", seed=1, library=None, *, size=SIZE, difficulty="normal"):
    check(mode in MODES and integer(seed, 0, 2**31 - 1))
    check(type(size) is int and size in SIZES and (mode != "tutorial" or size == SIZE), "badSize")
    check(
        difficulty in DIFFICULTIES and (mode == "rival" or difficulty == "normal"), "badDifficulty"
    )
    span = 0 if mode == "tutorial" else 1
    g = {
        "version": WORLD_VERSION,
        "seed": seed,
        "mode": mode,
        "size": size,
        "radius": size // 2 + size * span,
        "tick": 0,
        "seq": 0,
        "units": {},
        "rooms": {},
        "tiles": [],
        "blueprints": {},
        "wave": 0,
        "inbound": [],
        "nextWave": 155 if mode == "frontier" else None,
        "target": 4 if mode == "frontier" else 3,
        "state": "playing",
        "lesson": 0,
        "seen": [],
        "log": [],
        "effects": [],
        "stats": {"income": 0, "timber": 0, "kills": 0, "forged": 0, "spent": 0},
        "library": {**PRESETS, **(library or {})},
    }
    _add_guide(g)
    for rx in range(-span, span + 1):
        for ry in range(-span, span + 1):
            cx, cy = rx * size, ry * size
            rid = room_id(cx, cy, size)
            (x, y), terrain = _land(cx, cy, Random(seed + 31 * rx + 113 * ry), span == 0, size)
            g["tiles"].extend(terrain)
            g["rooms"][rid] = {
                "id": rid,
                "cx": cx,
                "cy": cy,
                "x": x,
                "y": y,
                "core": None,
                "credit": 0,
                "wood": 0,
                "alloy": 0,
                "chips": 0,
                "chipTicks": 0,
                "autoChips": False,
                "custom": {},
                "repair": None,
            }
    if mode in BATTLES:
        # Both starting economies get the same approaches rotated through 180°.
        # The middle island is unclaimed. All factions draw from one stock per tile.
        west, east = (g["rooms"][rid] for rid in CAPITALS.values())
        east.update(x=-west["x"], y=-west["y"])
        g["tiles"] = [t for t in g["tiles"] if room_id(*pos(t), size) != east["id"]]
        g["tiles"].extend(
            [
                {**t, "x": -t["x"], "y": -t["y"]}
                for t in g["tiles"]
                if room_id(*pos(t), size) == west["id"]
            ]
        )
        g["opponent"] = {
            "stats": g["stats"].copy(),
            "blueprints": {},
            "seen": [],
            "log": [],
            "library": PRESETS.copy(),
        }
        if mode == "rival":
            g["difficulty"] = difficulty
            g["opponent"]["strategy"] = strategy()
        for side, rid in CAPITALS.items():
            base = g["rooms"][rid]
            core = add_unit(g, "core", *pos(base), rid, side=side)
            base.update(core=core["id"], credit=395, chips=START_CHIPS)
        return g
    mark_nests(g)
    base = g["rooms"]["0,0"]
    core = add_unit(g, "core", base["x"], base["y"], base["id"])
    base.update(core=core["id"], credit=285 if span == 0 else 395, chips=START_CHIPS)
    if span == 0:
        miner = add_unit(g, "worker", core["x"] - 1, core["y"], base["id"], "miner")
        base["chips"] -= FEE
        # An initial route preview, computed again when execution starts.
        mineral = next(t for t in g["tiles"] if pos(t) == (-3, -1))
        miner["path"] = (
            route(
                pos(miner),
                set(neighbors(pos(mineral))),
                {pos(t) for t in g["tiles"]} | {pos(core)},
                HALF,
            )
            or []
        )
    return g
