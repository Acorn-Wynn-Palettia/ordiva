"""Wild raids originate at a hidden lair or approach from outside the world."""

from .world import STEPS, dist, inside, neighbors, pos, route, sight

APPROACH = 3


def gate(point, radius):
    """One legal step inward. A room edge or an outside diagonal is never a gate."""
    x, y = point
    if abs(x) == radius + 1 and abs(y) <= radius:
        return (radius if x > 0 else -radius, y)
    if abs(y) == radius + 1 and abs(x) <= radius:
        return (x, radius if y > 0 else -radius)
    return None


def reachable(sim, point):
    # Buildings can be attacked and moving blockers can leave. Natural terrain
    # cannot, so never strand a wave behind a sealed pocket of water or rock.
    base = pos(sim.g["rooms"]["0,0"])
    return point not in sim.blocks and route(point, {base}, sim.tiles, sim.radius) is not None


def _edge(sim, face, reserved, visible):
    radius = sim.radius
    fallback = None
    for k in range(4):
        dx, dy = STEPS[(face - k) % 4]
        for offset in range(2 * radius + 1):
            n = (offset + 1) // 2 * (1 if offset % 2 else -1)
            cell = (dx * radius + dy * n, dy * radius + dx * n)
            if cell in reserved or cell in sim.blocks:
                continue
            covered = visible is None or cell in visible or cell in sim.net.cover
            if covered and fallback:
                continue
            if not reachable(sim, cell):
                continue
            outside = cell[0] + dx, cell[1] + dy
            if not covered or visible is None:
                return outside
            fallback = outside
    return fallback


def _lair(sim, sites, visible, reserved):
    for site in sites:
        if site in visible or site in sim.net.cover:
            continue
        for point in sorted(neighbors(site), key=lambda p: dist(p, (0, 0))):
            if (
                inside(point, sim.radius)
                and point not in visible
                and point not in sim.net.cover
                and point not in reserved
                and reachable(sim, point)
            ):
                return point
    return None


def _enter(sim, kind, point, source=None):
    u = sim.add(kind, point, "0,0", side="wild")
    u["cool"] = 2  # Crossing the boundary already used this tick's move.
    sim.fx("enter" if source else "spawn", u, target=source)


def stage(sim, count):
    g = sim.g
    wave = g["wave"]
    tutorial = g["mode"] == "tutorial"
    visible = None if tutorial else sight(g, "me")
    sites = [p for p, t in sim.tiles.items() if t.get("nest")]
    reserved = {gate(pos(u), sim.radius) for u in g["inbound"]}
    for i in range(count):
        kind = "harrier" if not tutorial and wave >= 2 and i == 0 else "raider"
        face = (1 - wave - i) % 4
        # Alternate the two real sources. A scouted or occupied nest falls
        # back to the external approach, never to a random nearby room edge.
        if visible is not None and sites and (wave + i) % 2 == 0:
            first = (wave + i // 2) % len(sites)
            point = _lair(sim, sites[first:] + sites[:first], visible, reserved)
            if point is not None:
                _enter(sim, kind, point)
                continue
        outside = _edge(sim, face, reserved, visible)
        if outside is None:
            # A sealed frontier holds the attackers outside until a gate opens.
            dx, dy = STEPS[face]
            outside = (dx * (sim.radius + 1), dy * (sim.radius + 1))
        reserved.add(gate(outside, sim.radius))
        g["inbound"].append(dict(kind=kind, x=outside[0], y=outside[1], due=g["tick"] + APPROACH))


def advance(sim):
    g = sim.g
    pending = g["inbound"]
    if not pending:
        return
    waiting = []
    for u in pending:
        if g["tick"] < u["due"]:
            waiting.append(u)
            continue
        point = gate(pos(u), sim.radius)
        if not reachable(sim, point):
            # A new building or unit took the landing spot. Warn again before
            # entering elsewhere. Never replace an occupant or skip a wave.
            reserved = {gate(pos(v), sim.radius) for v in pending if v is not u}
            outside = _edge(
                sim,
                (g["wave"] + len(waiting)) % 4,
                reserved,
                None if g["mode"] == "tutorial" else sight(g, "me"),
            )
            if outside:
                u.update(x=outside[0], y=outside[1])
            u["due"] = g["tick"] + APPROACH
            waiting.append(u)
        else:
            _enter(sim, u["kind"], point, u)
    g["inbound"] = waiting
