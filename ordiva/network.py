"""Management is a live path from a base, independent of terrain exploration."""

from collections import deque

from .cards import check
from .world import MOBILE, dist, pos

RANGE = 8
LOSS_DIVISOR = 20
COSTS = {"credit": 1, "wood": 8, "alloy": 44, "chips": 32}


def loss(price, hops):
    """Round once per shipment. Loss is paid in credits, never minted cargo."""
    value = sum(price.get(k, 0) * v for k, v in COSTS.items())
    return (value * hops + LOSS_DIVISOR - 1) // LOSS_DIVISOR


def delivered(price, hops):
    return {**price, "credit": price.get("credit", 0) + loss(price, hops)}


class Network:
    """BFS chooses the fewest working relays. Remove a bridge and recompute,
    so a cycle cannot power itself and a redundant route can take over.
    """

    def __init__(self, g, side):
        self.nodes = []
        self.links = {}
        self.cover = {}
        self.local = {}
        self.g = g
        roots = deque()
        pending = {}
        for u in g["units"].values():
            if u["side"] != side or u.get("job"):
                continue
            if u["kind"] == "core":
                roots.append((u, None, 0))
            if u["kind"] == "beacon":
                pending[u["id"]] = u
        while roots:
            unit, parent, hops = roots.popleft()
            node = dict(
                id=unit["id"], x=unit["x"], y=unit["y"], home=unit["home"], parent=parent, hops=hops
            )
            self.nodes.append(node)
            self.links[node["id"]] = node
            for uid, beacon in list(pending.items()):
                if beacon["home"] == unit["home"] and dist(pos(beacon), pos(unit)) <= RANGE:
                    roots.append((beacon, node["id"], hops + 1))
                    del pending[uid]
            x, y = pos(unit)
            for i in range(-RANGE, RANGE + 1):
                width = RANGE - abs(i)
                for j in range(-width, width + 1):
                    self.cover.setdefault((x + i, y + j), node)
                    self.local.setdefault((unit["home"], (x + i, y + j)), node)

    def channel(self, point):
        return self.cover.get(point)

    def hops(self, point, home=None):
        node = self.channel(point) if home is None else self.local.get((home, point))
        check(node is not None, "offline")
        return node["hops"]

    def connection(self, unit):
        """Only a commissioned mobile or a founding ship can roam between base networks."""
        job = unit.get("job")
        if unit["kind"] in MOBILE and (not job or job["kind"] == "core"):
            return self.channel(pos(unit))
        if unit["kind"] == "beacon" and not job and unit["id"] not in self.links:
            return None
        return self.local.get((unit["home"], pos(unit)))

    def live(self, unit):
        return self.connection(unit) is not None
