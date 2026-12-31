"""Repeatable, non-gating cross-border trials with real production and no grants.

python -m scripts.relay_probe              # four sizes, build and run a supply line
python -m scripts.relay_probe --duels 500  # also play both seats against an idle rival
"""

import argparse
from collections import Counter

from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.network import delivered
from ordiva.world import BLUEPRINTS, CAPITALS, SIZES, TIMES, dist, fresh, inside, neighbors, pos


def play(size, seed, side=None):
    world = fresh("duel" if side else "peaceful", seed, size=size)
    host = Game(world)
    host.observe()
    player = host.other if side == "opponent" else host
    direction = -1 if side == "opponent" else 1
    base = player.room(CAPITALS[side] if side else "0,0")
    destination = world["rooms"][f"{direction},0"]
    x, y = pos(destination)

    def build(kind, point, card=None):
        return player.run(dict(op="build", kind=kind, x=point[0], y=point[1], card=card))

    def workshop(kind, card):
        for dx, dy in ((-2, 2), (-2, -2), (-1, 2), (-1, -2), (2, 2), (2, -2), (1, 1)):
            point = (base["cx"] + dx * direction, dy * direction)
            if point not in player.blocks:
                return build(kind, point, card)
        raise Invalid("no site")

    def stock(credits, timber, alloy=0):
        for _ in range(100):
            if base["credit"] >= credits and base["wood"] >= timber and base["alloy"] >= alloy:
                return
            host.advance(3)
        raise Invalid("stock stalled")

    sites = (p for p in neighbors(pos(base)) if p not in player.blocks)
    for card in ("miner", "logger"):
        build("worker", next(sites), card)
    stock(100, 4)
    forge = workshop("forge", "foundry")

    # Keep the central road and all flags free. Never inspect unseen terrain to
    # pick the next site. A running base or beacon can see its whole signal area.
    flags = {pos(r) for r in world["rooms"].values()}
    for _ in range(size):
        if pos(destination) in player.net.cover:
            break
        candidates = [
            p
            for p in player.net.cover
            if inside(p, player.radius)
            and 0 < abs(p[1]) <= 2
            and (p[0] - x) * direction <= 0
            and p not in player.blocks
            and p not in flags
        ]
        if not candidates:
            raise Invalid("no relay site")
        point = min(
            candidates, key=lambda p: (abs(p[0] - x), abs(p[1]), dist(p, pos(destination)), p)
        )
        cost = delivered(BLUEPRINTS["beacon"], player.net.hops(point))["credit"]
        stock(cost + 100, 6, 3)
        if point in player.blocks:
            continue
        build("beacon", point)
        host.advance(TIMES["beacon"])
    else:
        raise Invalid("relay stalled")
    hops = len(player.net.links) - 1

    if side:
        stock(260, 9)
        workshop("barracks", "muster")
        host.advance(14)
        guard = next(
            (u for u in player.units.values() if u["kind"] == "guard" and not u["job"]), None
        )
        if not guard:
            raise Invalid("no guard")
        player.run(dict(op="order", action="assault", id=guard["id"], x=x, y=y))
        host.advance(250)
        if destination["core"]:
            raise Invalid("siege timeout")
        return world["tick"]

    stock(600, 24, 5)
    ship = build("colonist", (1, 0))
    host.advance(TIMES["colonist"])
    player.run(dict(op="loadCargo", id=ship, room=base["id"], preset="half"))
    player.run(dict(op="order", action="move", id=ship, x=x, y=y))
    for _ in range((size + 60) // 3):
        if pos(player.units[ship]) == pos(destination):
            break
        host.advance(3)
    player.run(dict(op="expand", id=ship, room=destination["id"]))
    host.advance(TIMES["core"])
    before = destination["wood"]
    point = next(p for p in neighbors(pos(player.units[forge])) if p not in player.blocks)
    carrier = build("freighter", point)
    host.advance(TIMES["freighter"])
    plan = dict(
        source=base["id"], destination=destination["id"], resource="wood", amount=3, reserve=10
    )
    row = dict(when="always", n=0, do="haul", route=plan)
    card = player.run(dict(op="register", card=dict(name="Lane", target="freighter", rules=[row])))
    player.run(dict(op="load", id=carrier, port=0, card=card))
    host.advance(size * 3 + 40)
    if destination["wood"] - before < 6:
        raise Invalid("fewer than two deliveries")
    print(
        size,
        "tiles,",
        hops,
        "beacons, tick",
        world["tick"],
        "timber",
        before,
        "->",
        destination["wood"],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duels", type=int, default=0, help="compact map seed count")
    args = parser.parse_args()
    for size in SIZES:
        play(size, 3)
    if args.duels:
        outcomes = Counter()
        last = 0
        for seed in range(args.duels):
            results = []
            for side in CAPITALS:
                try:
                    last = max(last, play(15, seed, side))
                    results.append("win")
                except Invalid as error:
                    results.append(str(error))
                    print(seed, side, error)
            outcomes[tuple(results)] += 1
        print("Idle opponents · A2 and C2", dict(outcomes), "last win at", last)


if __name__ == "__main__":
    main()
