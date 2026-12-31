"""One authoritative world. Commands are validated before their effects commit."""

from copy import copy

from . import production, rival, wildlife
from .cards import (
    COMMON,
    DEFAULT_CARD,
    FEE,
    OPS,
    PRESETS,
    QUERIES,
    Invalid,
    check,
    check_recipes,
    decide,
    integer,
    label,
    parse,
    validate,
)
from .network import COSTS, LOSS_DIVISOR, RANGE, Network, delivered, loss
from .world import (
    BATTLES,
    BLUEPRINTS,
    CAPACITY,
    CARRIERS,
    CHIP_BATCH,
    CHIP_LIMIT,
    CHIP_RESERVE,
    CHIP_TARGET,
    CHIP_TIME,
    DEPLOY_REACH,
    DIFFICULTIES,
    FRONTIER_LESSONS,
    FULL,
    GUIDES,
    HALF,
    HOLD,
    LAYERS,
    LESSONS,
    LOADS,
    MINE,
    MOBILE,
    NODE_MAX,
    PRICES,
    PRODUCERS,
    REPAIR_HP,
    REPAIR_TIME,
    SIZE,
    SIZES,
    STOCK_LIMIT,
    STORAGE_LIMITS,
    TIMES,
    WEIGHTS,
    WILD,
    WOOD,
    account,
    add_unit,
    capital,
    dist,
    inside,
    neighbors,
    pos,
    room_id,
    route,
    sight,
)

RULES = {
    "plans": BLUEPRINTS,
    "signal": RANGE,
    "rates": COSTS,
    "lossDivisor": LOSS_DIVISOR,
    "prices": PRICES,
    "defaults": DEFAULT_CARD,
    "queries": QUERIES,
    "operations": OPS,
    "common": COMMON,
    "chipFee": FEE,
    "chipBatch": CHIP_BATCH,
    "chipLimit": CHIP_LIMIT,
    "chipTime": CHIP_TIME,
    "chipTarget": CHIP_TARGET,
    "chipReserve": CHIP_RESERVE,
    "times": TIMES,
    "producers": PRODUCERS,
    "repairTime": REPAIR_TIME,
    "repairHP": REPAIR_HP,
    "hold": HOLD,
    "weights": WEIGHTS,
    "storageLimits": STORAGE_LIMITS,
    "loads": LOADS,
    "deployReach": DEPLOY_REACH,
    "lessons": LESSONS,
    "frontierLessons": FRONTIER_LESSONS,
    "fuel": FULL,
    "presets": list(PRESETS),
    "size": SIZE,
    "sizes": SIZES,
    "difficulties": DIFFICULTIES,
}


def can_pay(room, price):
    for k in LAYERS:
        if room[k] < price.get(k, 0):
            raise Invalid("need" + k.title())


def pay(g, room, price):
    can_pay(room, price)
    for k in LAYERS:
        room[k] -= price.get(k, 0)
    g["stats"]["spent"] += price.get("credit", 0)


def max_hp(unit):
    return BLUEPRINTS[unit["kind"]]["hp"]


class Game:
    """Indexes exist only while handling a command. Only g needs persistence."""

    def __init__(self, g, side="me"):
        self.g = g
        self.size = g["size"]
        self.units = g["units"]
        self.tiles = {pos(t): t for t in g["tiles"]}
        # Bucket sources by room once. Regrow only depleted resources on large maps.
        self.sources = {key: [] for key in g["rooms"]}
        self.regrowing = {}
        for p, tile in self.tiles.items():
            maximum = NODE_MAX.get(tile["kind"], 0)
            if maximum:
                self.sources[self.rid(p)].append((p, tile))
                if tile["stock"] < maximum:
                    self.regrowing[p] = tile
        self.at = {pos(u): u for u in self.units.values()}
        self.radius = g["radius"]
        self.blocks = set(self.at) | set(self.tiles)
        self.fixed = set(self.tiles) | {
            p
            for p, u in self.at.items()
            if u["kind"] not in MOBILE or (u["job"] and u["job"]["kind"] == "core")
        }
        self.networks = {}
        self.other = None
        self._bind(side)
        if g["mode"] in BATTLES:
            # Both controllers share the authoritative indexes, but never a wallet,
            # card library, command authority, log or explored set.
            self.other = copy(self)
            self.other._bind("opponent" if side == "me" else "me")

    def _bind(self, side):
        self.side = side
        self.team = account(self.g, side)
        self.seen = set(self.team["seen"])

    @property
    def net(self):
        if self.side not in self.networks:
            self.networks[self.side] = Network(self.g, self.side)
        return self.networks[self.side]

    def managed(self, u):
        check(not u.get("job"), "building")
        node = self.net.connection(u)
        check(node is not None, "offline")
        return node

    def event(self, code, n=0, origin=None, *, side=None):
        log = account(self.g, side or self.side)["log"]
        log.insert(
            0,
            {"code": code, "n": n, "tick": self.g["tick"], "pos": pos(origin) if origin else None},
        )
        del log[48:]

    def fx(self, name, origin, amount=0, target=None):
        self.g["effects"].append(
            {"type": name, "p": pos(origin), "n": amount, "to": pos(target) if target else None}
        )

    def observe(self):
        if self.radius == HALF:
            return
        for controller in (self, self.other):
            if controller is None:
                continue
            before = len(controller.seen)
            controller.seen.update(f"{x},{y}" for x, y in sight(self.g, controller.side))
            if before != len(controller.seen):
                controller.team["seen"] = sorted(controller.seen)

    def own(self, key):
        check(isinstance(key, str) and key in self.units, "missing")
        u = self.units[key]
        check(u["side"] == self.side, "denied")
        return u

    def room(self, rid):
        check(type(rid) is str and rid in self.g["rooms"], "noBase")
        room = self.g["rooms"][rid]
        check(
            room["core"] in self.units and self.units[room["core"]]["side"] == self.side, "noBase"
        )
        return room

    def rid(self, p):
        return room_id(*p, self.size)

    def coords(self, cmd):
        p = pos(cmd) if "x" in cmd and "y" in cmd else (None, None)
        check(all(integer(n, -self.radius, self.radius) for n in p), "outside")
        return p

    def add(self, kind, p, home, key=None, side=None):
        check(inside(p, self.radius) and p not in self.blocks, "occupied")
        u = add_unit(self.g, kind, *p, home, key, side or self.side)
        if kind in ("core", "beacon"):
            self.networks.clear()
        self.at[p] = u
        self.blocks.add(p)
        if kind not in MOBILE:
            self.fixed.add(p)
        return u

    def remove(self, u):
        if u["kind"] in ("core", "beacon"):
            self.networks.clear()
        del self.units[u["id"]]
        del self.at[pos(u)]
        self.blocks.remove(pos(u))
        self.fixed.discard(pos(u))
        # Destroyed producers lose unfinished prepaid work. Completed units are independent.
        for task in list(self.units.values()):
            if task["job"] and task["job"]["producer"] == u["id"]:
                self.remove(task)
        for r in self.g["rooms"].values():
            if r["repair"] and r["repair"]["id"] == u["id"]:
                r["repair"] = None
        if u["kind"] == "core":
            room = self.g["rooms"][u["home"]]
            room.update(
                core=None,
                credit=0,
                wood=0,
                alloy=0,
                custom={},
                chips=0,
                chipTicks=0,
                autoChips=False,
                repair=None,
            )
            side = u["side"]
            home = capital(self.g, side)
            if u["home"] == home:
                self.g["state"] = "lost" if side == "me" else "won"
            else:
                # A surviving machine needs a live home even when the attacker
                # was wildlife. Fixed facilities cannot serve an invading side.
                for v in list(self.units.values()):
                    if v["id"] not in self.units or v["home"] != room["id"] or v["side"] != side:
                        continue
                    if v["kind"] in MOBILE and not v["job"]:
                        v.update(home=home, order={"action": "home"}, path=[], gather=None)
                    elif self.g["mode"] in BATTLES:
                        self.remove(v)
        self.fx("break", u)

    def freight_bases(self, plan):
        endpoints = []
        for rid in (plan["source"], plan["destination"]):
            room = self.g["rooms"].get(rid)
            core = room and self.units.get(room["core"])
            check(core and core["side"] == self.side, "missingDepot")
            endpoints.append(room)
        return endpoints

    def check_card_context(self, card):
        check_recipes(card, self.team["blueprints"])
        for row in card["rules"]:
            if "route" in row:
                self.freight_bases(row["route"])

    def card(self, key, kind, room):
        check(type(key) is str and key in self.team["library"], "badCard")
        check(self.team["library"][key]["target"] == kind, "wrongKind")
        self.check_card_context(self.team["library"][key])
        check(room["chips"] >= FEE, "needChip")

    def check_space(self):
        # Neither player can exhaust the other player's population budget.
        if self.g["mode"] in BATTLES:
            check(sum(u["side"] == self.side for u in self.units.values()) < 65, "limit")
        else:
            check(len(self.units) < 130, "limit")

    def build(self, cmd):
        p = self.coords(cmd)
        site = self.g["rooms"][self.rid(p)]
        kind = cmd.get("kind")
        check(type(kind) is str and kind in BLUEPRINTS and kind not in ("core", *WILD))
        # A remote beacon belongs to the supplying network, never to the landowner.
        # Resolve its payer from the live graph, not a room ID supplied by the client.
        core = self.units.get(site["core"])
        if kind == "beacon" and (not core or core["side"] != self.side):
            node = self.net.channel(p)
            check(node, "offline")
            room = self.room(node["home"])
        else:
            room = self.room(site["id"])
        check(self.radius == HALF or p in sight(self.g, self.side), "needSight")
        hops = self.net.hops(p, room["id"])
        check(p not in self.blocks, "occupied")
        self.check_space()
        source = production.producer(self, room, kind, p, cmd.get("producer"))
        if kind not in MOBILE and core:
            # Leave a path out of the dock for loaded workers.
            free = [
                n
                for n in neighbors(pos(site))
                if n != p
                and n not in self.tiles
                and (n not in self.at or self.at[n]["kind"] in MOBILE)
            ]
            check(free, "lastDock")
        key = cmd.get("card")
        if key is not None:
            self.card(key, kind, room)
        price = delivered({**BLUEPRINTS[kind], "chips": FEE if key else 0}, hops)
        pay(self.team, room, price)
        if kind in MOBILE:
            self.team["stats"]["spent"] -= FULL
        if key:
            room["chips"] -= FEE
        u = self.add(kind, p, room["id"], key)
        production.commission(u, kind, source["id"])
        return u["id"]

    def load_card(self, cmd, u):
        slot = cmd.get("port")
        key = cmd.get("card")
        check(integer(slot, 0, 2) and u["kind"] in OPS, "wrongKind")
        check(u["cards"][slot] != key, "unchanged")
        if key is not None:
            if u["kind"] == "core" and slot > 0:
                check(type(key) is str and key in self.team["library"], "badCard")
                target = self.team["library"][key]["target"]
            else:
                target = u["kind"]
            room = self.room(u["home"])
            self.card(key, target, room)
            pay(self.team, room, delivered({"chips": FEE}, self.managed(u)["hops"]))
            room["chips"] -= FEE
        u["cards"][slot] = key
        if slot == 0:
            u.update(mode="main" if key else "static", order=None, path=[], status="ready")
        self.event("loaded" if key else "unloaded", slot, u)

    def batch(self, cmd):
        """One seat and revision, independent paid installs in selection order."""
        ids = cmd.get("ids")
        key = cmd.get("card")
        check(type(ids) is list and 1 <= len(ids) <= 130 and all(type(uid) is str for uid in ids))
        check(len(ids) == len(set(ids)))
        check(type(key) is str and key in self.team["library"], "badCard")
        card = self.team["library"][key]
        check(card["target"] == cmd.get("kind"), "wrongKind")
        applied = 0
        skipped = {}
        for uid in ids:
            unit = self.units.get(uid)
            try:
                check(unit and unit["side"] == self.side, "missing")
                check(unit["kind"] == card["target"], "wrongKind")
                self.managed(unit)
                self.load_card({"port": 0, "card": key}, unit)
                applied += 1
            except Invalid as e:
                reason = str(e)
                skipped[reason] = skipped.get(reason, 0) + 1
        return {"applied": applied, "skipped": skipped}

    def register(self, cmd):
        card = parse(cmd["text"]) if "text" in cmd else validate(cmd.get("card"))
        self.check_card_context(card)
        for key, current in self.team["library"].items():
            if card == current:
                return key
        check(len(self.team["library"]) < len(PRESETS) + 80, "limit")
        key = f"user{len(self.team['library'])}"
        self.team["library"][key] = card
        return key

    def recipe(self, cmd, room):
        name = label(cmd.get("name"), 16)
        value, timber, price = cmd.get("value"), cmd.get("wood"), cmd.get("credit")
        check(len(self.team["blueprints"]) < 12, "limit")
        check(
            name.casefold()
            not in [
                s.casefold()
                for s in [
                    *self.team["blueprints"],
                    *LAYERS,
                    "chip",
                    "token",
                    "木材",
                    "晶币",
                    "合金",
                    "芯片",
                    "额度",
                    "__proto__",
                    "constructor",
                    "prototype",
                ]
            ],
            "duplicate",
        )
        check(
            integer(value, 2, 200)
            and integer(price, 1, 200)
            and integer(timber, 0, 12)
            and value < price + 8 * timber,
            "loss",
        )
        self.team["blueprints"][name] = {
            "value": value,
            "wood": timber,
            "credit": price,
            "owner": room["id"],
        }
        self.event("defined")

    def craft(self, op, room, name=None, *, hops=0):
        if op == "smelt":
            check(room["alloy"] < STOCK_LIMIT, "limit")
            pay(self.team, room, delivered(PRICES[op], hops))
            room["alloy"] += 1
            self.team["stats"]["forged"] += 1
            self.fx("alloy", room, 1)
        elif op == "chips":
            check(not room["chipTicks"], "chipBusy")
            check(room["chips"] <= CHIP_LIMIT - CHIP_BATCH, "chipFull")
            pay(self.team, room, PRICES[op])
            room["chipTicks"] = CHIP_TIME
        else:
            check(type(name) is str and name in self.team["blueprints"], "invalid")
            spec = self.team["blueprints"][name]
            current = room["custom"].get(name, 0)
            if op == "make":
                check(current < STOCK_LIMIT, "limit")
                pay(self.team, room, delivered(spec, hops))
                room["custom"][name] = current + 1
            else:
                # Scrapping recovers half the nominal value, less one handling fee.
                recovery = spec["value"] // 2
                check(current > 0 and room["credit"] + recovery - 1 <= CAPACITY, "limit")
                room["credit"] += recovery - 1
                self.team["stats"]["spent"] += 1
                room["custom"][name] = current - 1

    def fabrication(self, room):
        if room["chipTicks"]:
            room["chipTicks"] -= 1
            if room["chipTicks"] == 0:
                room["chips"] += CHIP_BATCH
                self.fx("chips", room, CHIP_BATCH)
        if (
            room["autoChips"]
            and not room["chipTicks"]
            and room["chips"] + CHIP_BATCH <= CHIP_TARGET
            and all(room[k] >= n + CHIP_RESERVE[k] for k, n in PRICES["chips"].items())
        ):
            self.craft("chips", room)

    def repair(self, u):
        node = self.managed(u)
        room = self.room(node["home"])
        check(u["hp"] < max_hp(u), "full")
        check(
            not room["repair"]
            and not any(
                r["repair"] and r["repair"]["id"] == u["id"] for r in self.g["rooms"].values()
            ),
            "repairBusy",
        )
        pay(self.team, room, delivered(PRICES["repair"], node["hops"]))
        room["repair"] = {"id": u["id"], "left": REPAIR_TIME}

    def command(self, cmd):
        check(type(cmd) is dict)
        op = cmd.get("op")
        if op == "register":
            return self.register(cmd)
        if op == "resume":
            check(self.g["state"] == "won" and self.g["mode"] not in BATTLES)
            self.g.update(state="endless", nextWave=None)
            return
        check(self.g["state"] in ("playing", "endless"), "finished")
        if op == "tick":
            check(self.side == "me", "denied")
            count = cmd.get("count", 1)
            check(integer(count, 1, 48))
            self.advance(count)
        elif op == "batch":
            return self.batch(cmd)
        elif op == "build":
            return self.build(cmd)
        elif op == "lesson":
            check(self.g["lesson"] < len(GUIDES.get(self.g["mode"], ())))
            self.g["lesson"] += 1
        elif op == "wave":
            check(self.g["mode"] == "peaceful" or self.g["state"] == "endless")
            check(
                not self.g["inbound"] and not any(u["side"] != "me" for u in self.units.values()),
                "busy",
            )
            self.raiders()
        elif op in ("recipe", "make", "recycle", "chips"):
            room = self.room(cmd.get("room"))
            if op == "chips" and "auto" in cmd:
                check(type(cmd["auto"]) is bool)
                room["autoChips"] = cmd["auto"]
            elif op == "recipe":
                self.recipe(cmd, room)
            else:
                self.craft(op, room, cmd.get("name"))
        elif op == "expand":
            return self.expand(cmd)
        else:
            u = self.own(cmd.get("id"))
            node = self.managed(u)
            room = self.room(u["home"])
            if op == "load":
                self.load_card(cmd, u)
            elif op == "mode":
                check(cmd.get("mode") in ("static", "main") and u["cards"][0], "emptyPort")
                u.update(mode=cmd["mode"], order=None, path=[], status="ready")
            elif op in ("loadCargo", "unload"):
                dock = self.room(cmd.get("room"))
                check(self.rid(pos(u)) == dock["id"], "nearBase")
                if op == "loadCargo":
                    check(type(cmd.get("preset")) is str, "badLoad")
                return production.transfer(u, dock, cmd["preset"] if op == "loadCargo" else None)
            elif op == "supply":
                check(u["kind"] in MOBILE, "wrongKind")
                check(u["fuel"] < FULL, "full")
                n = self.refuel(u)
                check(n > 0, "needCredit")
                return n
            elif op == "repair":
                self.repair(u)
            elif op == "scrap":
                check(u["kind"] != "core", "denied")
                # Dismantling never mints credit, even on a mobile with cargo.
                refund = (
                    BLUEPRINTS[u["kind"]]["credit"] - (FULL if u["kind"] in MOBILE else 0)
                ) // 3
                room["credit"] = min(
                    CAPACITY,
                    room["credit"] + max(0, refund - loss({"credit": refund}, node["hops"]) - 1),
                )
                self.team["stats"]["spent"] += 1
                self.remove(u)
            elif op == "smelt":
                check(u["kind"] == "forge", "wrongKind")
                check(not u["cool"], "busy")
                self.craft(op, room, hops=self.net.hops(pos(u), u["home"]))
                u["cool"] = 6
            elif op == "attack":
                key = cmd.get("target")
                check(type(key) is str and key in self.units, "missing")
                target = self.units[key]
                if self.g["mode"] in BATTLES and target["side"] != self.side:
                    check(pos(target) in sight(self.g, self.side), "missing")
                self.attack(u, target)
            elif op == "order":
                self.order(cmd, u, room)
            else:
                raise Invalid("invalid")

    def order(self, cmd, u, room):
        check(u["kind"] in MOBILE, "wrongKind")
        action = cmd.get("action")
        if action == "cancel":
            u.update(order=None, path=[], status="ready")
            return
        if action == "home":
            u.update(order={"action": "home"}, path=[], status="home")
            return
        p = self.coords(cmd)
        if action == "assault":
            check(u["kind"] == "guard" and self.g["mode"] in BATTLES, "capability")
            check(u["fuel"] >= 2, "reserve")
            reach = BLUEPRINTS["guard"]["range"]
            check(
                any(
                    (p[0] + dx, p[1] + dy) in self.net.cover
                    for dx in range(-reach, reach + 1)
                    for dy in range(-reach, reach + 1)
                    if abs(dx) + abs(dy) <= reach
                ),
                "offline",
            )
            # A ground order, never a lock on an unseen or moving opponent.
            u.update(order={"action": action, "x": p[0], "y": p[1]}, path=[], status=action)
            return
        if action == "move":
            check(p not in self.blocks, "occupied")
            goals = {p}
        else:
            check(u["kind"] == "worker" and action in ("mine", "fell"), "capability")
            check(
                p in self.tiles
                and self.tiles[p]["kind"] == ("tree" if action == "fell" else "crystal"),
                "badTarget",
            )
            check(self.radius == HALF or f"{p[0]},{p[1]}" in self.seen, "fog")
            goals = set(neighbors(p))
        check(any(t in self.net.cover for t in goals), "offline")
        path, _ = self.journey(u, goals, room, 1 if action == "move" else 3)
        u.update(order={"action": action, "x": p[0], "y": p[1]}, path=path, status=action)

    def expand(self, cmd):
        room = self.g["rooms"].get(cmd.get("room")) if type(cmd.get("room")) is str else None
        check(room and room["core"] is None, "occupied")
        ship = self.own(cmd.get("id"))
        check(ship["kind"] == "colonist", "survey")
        self.managed(ship)
        site = pos(room)
        check(dist(pos(ship), site) <= 2, "survey")
        self.net.hops(site)
        occupant = self.at.get(site)
        check(
            site not in self.tiles
            and (
                not occupant
                or (
                    occupant["side"] == self.side
                    and occupant["kind"] in MOBILE
                    and not occupant["job"]
                )
            ),
            "occupied",
        )
        stock = production.foundation(ship["freight"])
        # Never found a sealed base. A friendly survey party can yield its cell.
        landing = next(
            (
                cell
                for cell in neighbors(site)
                if inside(cell, self.radius)
                and (cell not in self.blocks or cell == pos(ship))
                and (not occupant or occupant is ship or cell in self.net.cover)
            ),
            None,
        )
        check(landing is not None, "siteBlocked")
        if occupant and occupant is not ship:
            self.managed(occupant)
        if pos(ship) != site:
            # Vacate the ship's position first, so a friendly occupant can step into it.
            self.blocks.remove(pos(ship))
            del self.at[pos(ship)]
            if occupant:
                self.relocate(occupant, landing)
                occupant.update(path=[], status="ready")
            self.at[site] = ship
            self.blocks.add(site)
            ship.update(x=site[0], y=site[1])
        self.fixed.add(site)
        ship.update(freight=stock, mode="static")
        self.team["stats"]["spent"] += PRICES["expand"]["credit"] + ship["fuel"]
        ship["fuel"] = 0
        production.commission(ship, "core", ship["id"])
        return ship["id"]

    def path(self, u, targets, limit=None):
        return route(
            pos(u),
            targets,
            self.blocks,
            self.radius,
            limit=limit,
            allowed=None if u["side"] == "wild" else self.net.cover,
        )

    def return_path(self, u, start, room):
        return route(
            start,
            set(neighbors(pos(room))),
            self.blocks - {pos(u)},
            self.radius,
            allowed=self.net.cover,
        )

    def journey(self, u, goals, room, fees):
        """Try a live path, then see whether traffic alone prevents the trip."""
        back = None
        for blocks in (self.blocks, self.fixed):
            path = route(pos(u), goals, blocks, self.radius, allowed=self.net.cover)
            if path is None:
                continue
            if u["kind"] in (*CARRIERS, "guard"):
                # Expeditions can top up en route over a live, paid link.
                # Harvesters still have to prove that they can afford the round trip.
                return path, len(path)
            end = path[-1] if path else pos(u)
            back = route(
                end, set(neighbors(pos(room))), self.fixed, self.radius, allowed=self.net.cover
            )
            if back is None:
                continue
            cost = len(path) + len(back) + fees
            if cost <= u["fuel"]:
                # An otherwise affordable route may require waiting one tick.
                return path, cost
        raise Invalid("noPath" if path is None or back is None else "reserve")

    def relocate(self, u, dest):
        old = pos(u)
        self.blocks.remove(old)
        del self.at[old]
        self.at[dest] = u
        self.blocks.add(dest)
        u.update(x=dest[0], y=dest[1])

    def move(self, u, path, status):
        check(path, "noPath")
        dest = path[0]
        check(inside(dest, self.radius) and dist(pos(u), dest) == 1, "outside")
        check(dest not in self.fixed, "noPath")
        check(dest not in self.blocks, "trafficWait")
        if u["side"] != "wild":
            self.managed(u)
            check(dest in self.net.cover, "offline")
            check(u["fuel"] > 0, "reserve")
            u["fuel"] -= 1
            self.team["stats"]["spent"] += 1
        self.relocate(u, dest)
        u.update(path=path[1:], status=status)

    def dock(self, u, room):
        check(dist(pos(u), pos(room)) == 1, "nearBase")
        name, amount = u["material"], u["cargo"]
        if amount:
            accepted = min(amount, (CAPACITY if name == "credit" else STOCK_LIMIT) - room[name])
            check(accepted > 0, "full")
            room[name] += accepted
            u["cargo"] -= accepted
            if u["fuel"]:
                u["fuel"] -= 1
                self.team["stats"]["spent"] += 1
            elif room["credit"]:
                # An empty wallet can still unload, including the first credit shipment.
                pay(self.team, room, {"credit": 1})
            self.team["stats"]["income" if name == "credit" else "timber"] += accepted
            self.fx(name, room, accepted)
            if not u["cargo"]:
                u["material"] = ""
        self.refuel(u)
        u.update(path=[], status="delivered" if amount else "docked")
        if u["order"] and u["order"]["action"] == "home":
            u["order"] = None

    def refuel(self, u):
        node = self.managed(u)
        payer = self.room(node["home"])
        hops = node["hops"]
        n = min(FULL - u["fuel"], payer["credit"] * LOSS_DIVISOR // (LOSS_DIVISOR + hops))
        fee = loss({"credit": n}, hops)
        payer["credit"] -= n + fee
        self.team["stats"]["spent"] += fee
        u["fuel"] += n
        return n

    def home(self, u, room):
        path = self.return_path(u, pos(u), room)
        if path is None:
            direct = route(
                pos(u), set(neighbors(pos(room))), self.fixed, self.radius, allowed=self.net.cover
            )
            raise Invalid("trafficWait" if direct is not None else "noPath")
        if not path:
            self.dock(u, room)
            return
        if len(path) + int(bool(u["cargo"])) > u["fuel"]:
            direct = route(
                pos(u), set(neighbors(pos(room))), self.fixed, self.radius, allowed=self.net.cover
            )
            if len(direct) + int(bool(u["cargo"])) <= u["fuel"] and self.g["tick"] % 4:
                # Hold the short route briefly. At each rescue interval take
                # the live detour even if it will require a tow further along.
                raise Invalid("trafficWait")
        if u["fuel"]:
            self.move(u, path, "home")
        else:
            # Emergency tow only follows a legal route home. No wallet top-up,
            # free orders or movement through other units. One step every four ticks.
            u.update(status="towing", path=path)
            if self.g["tick"] % 4 == 0:
                self.relocate(u, path[0])
                u["path"] = path[1:]

    def harvest(self, u, room, op, target=None):
        if u["cargo"]:
            self.home(u, room)
            return
        kind = "tree" if op == "fell" else "crystal"
        amount = WOOD if op == "fell" else MINE
        name = "wood" if op == "fell" else "credit"
        if room[name] >= (CAPACITY if name == "credit" else STOCK_LIMIT):
            if dist(pos(u), pos(room)) > 1:
                return self.home(u, room)
            raise Invalid("full")
        # Remember a visible destination while walking around a blind corner.
        # Do not query the stock of an out-of-sight source to redirect the trip.
        previous = tuple(u["gather"]) if u.get("gather") else None
        nodes = []
        choices = [(target, self.tiles[target])] if target is not None else self.sources[room["id"]]
        for p, tile in choices:
            if tile["kind"] != kind:
                continue
            in_sight = dist(p, pos(u)) <= BLUEPRINTS["worker"]["sight"]
            if target is None and p != previous and not in_sight:
                continue
            if not in_sight or tile["stock"] >= amount:
                nodes.append(p)
        best = None
        failure = "noPath"
        # Include collection, the route to a free unloading cell, and the
        # hand-off. Re-evaluate after every step, since traffic can change.
        for p in sorted(nodes, key=lambda cell: (cell != previous, dist(pos(u), cell))):
            try:
                path, cost = self.journey(u, set(neighbors(p)), room, 3)
            except Invalid as e:
                if str(e) == "reserve" and failure != "trafficWait":
                    failure = "reserve"
                continue
            if path and path[0] in self.blocks:
                failure = "trafficWait"
                continue
            if best is None or cost < best[0]:
                best = cost, p, path
                if p == previous:
                    break
        if best is None:
            if failure == "trafficWait" and (u["fuel"] == FULL or self.g["tick"] % 4):
                raise Invalid(failure)
            if u["fuel"] < FULL and (dist(pos(u), pos(room)) > 1 or room["credit"]):
                self.home(u, room)
                u["gather"] = None
                return
            raise Invalid("noNode" if not nodes else failure)
        _, p, path = best
        if path:
            self.move(u, path, op)
            u["gather"] = p
        else:
            tile = self.tiles[p]
            check(dist(pos(u), p) == 1 and tile["stock"] >= amount, "noNode")
            u.update(
                cargo=amount, material=name, fuel=u["fuel"] - 2, status=op, path=[], gather=None
            )
            tile["stock"] -= amount
            self.regrowing[p] = tile
            self.team["stats"]["spent"] += 2
            self.fx("harvest", tile, amount, u)

    def _impact(self, u, target):
        """Trace the center-to-center shot against completed walls of the defending side."""

        def cover(x, y):
            v = self.at.get((x, y))
            if v and v["kind"] == "wall" and v["side"] == target["side"] and not v["job"]:
                return v

        x, y = pos(u)
        tx, ty = pos(target)
        dx, dy = abs(tx - x), abs(ty - y)
        sx, sy = (1 if tx > x else -1), (1 if ty > y else -1)
        # Compare the next grid crossings (1/2, 3/2, ... divided by
        # the travel on that axis) by cross multiplication. No float ties.
        next_x, next_y = dy, dx
        while (x, y) != (tx, ty):
            if next_x == next_y:
                # Grazing one corner is open. Two walls meeting here seal it.
                a, b = cover(x + sx, y), cover(x, y + sy)
                if a and b:
                    return min(a, b, key=lambda wall: int(wall["id"]))
            step_x, step_y = next_x <= next_y, next_y <= next_x
            if step_x:
                x += sx
                next_x += 2 * dy
            if step_y:
                y += sy
                next_y += 2 * dx
            if wall := cover(x, y):
                return wall
        return target

    def attack(self, u, target):
        # This boundary is shared by player orders, cards and raiders. A wall
        # has exactly the same allegiance and death rules as a mobile unit.
        check(u["side"] != target["side"], "friendly")
        check(u["side"] in (self.side, "wild"), "denied")
        kind = u["kind"]
        check(kind in ("tower", "guard", *WILD), "capability")
        check(u["id"] in self.units and target["id"] in self.units, "missing")
        check(dist(pos(u), pos(target)) <= BLUEPRINTS[kind]["range"], "tooFar")
        check(not u["cool"], "busy")
        if u["side"] != "wild":
            self.managed(u)
        # Validate the requested shot first. Resolve cover again on every
        # shot, including an existing order, before charging or applying damage.
        target = self._impact(u, target)
        if kind == "tower":
            pay(
                self.team,
                self.room(u["home"]),
                delivered(PRICES["shot"], self.net.hops(pos(u), u["home"])),
            )
        elif kind == "guard":
            check(u["fuel"] >= 2, "reserve")
            u["fuel"] -= 2
            self.team["stats"]["spent"] += 2
        damage = 8 if kind in WILD else 16 if kind == "tower" else 12
        u.update(cool=2, status="fire", path=[])
        target["hp"] -= damage
        self.fx("shot" if u["side"] == "me" else "hit", u, damage, target)
        if target["hp"] <= 0:
            if u["side"] != "wild":
                self.team["stats"]["kills"] += 1
            self.event("fallen", target["kind"], target)
            if self.g["mode"] in BATTLES:
                self.event("fallen", target["kind"], target, side=target["side"])
            self.remove(target)

    def raiders(self):
        self.g["wave"] += 1
        wave = self.g["wave"]
        n = min(7, wave + (1 if self.g["mode"] == "frontier" else 0))
        wildlife.stage(self, n)
        self.event("invasion", wave)
        self.g["nextWave"] = (
            self.g["tick"] + (55 if self.g["mode"] == "tutorial" else 135)
            if wave < self.g["target"]
            and self.g["mode"] != "peaceful"
            and self.g["state"] == "playing"
            else None
        )

    def raid(self, u):
        if u["cool"]:
            return
        adjacent = [
            self.at[n] for n in neighbors(pos(u)) if n in self.at and self.at[n]["side"] == "me"
        ]
        if u["kind"] == "harrier":
            # Intercept visible loaded haulers first. Circle a wall only when
            # there is a short, legal approach. Otherwise join the normal raid.
            reach = BLUEPRINTS["harrier"]["sight"]
            workers = [
                v
                for v in self.units.values()
                if v["side"] == "me" and v["kind"] == "worker" and dist(pos(u), pos(v)) <= reach
            ]
            for v in sorted(workers, key=lambda v: (not v["cargo"], dist(pos(u), pos(v)))):
                if v in adjacent:
                    return self.attack(u, v)
                path = self.path(u, set(neighbors(pos(v))), limit=reach + 2)
                if path:
                    if self.g["tick"] % 2 == 0:
                        self.move(u, path, "hunt")
                    return
        if adjacent:
            self.attack(
                u, min(adjacent, key=lambda v: (v["kind"] not in ("core", "beacon"), v["hp"]))
            )
            return
        if self.g["tick"] % 2:
            return
        targets = [
            v
            for v in self.units.values()
            if v["kind"] in ("beacon", "core") and self.rid(pos(v)) == "0,0"
        ]
        for v in sorted(targets, key=lambda t: t["kind"] != "beacon"):
            path = self.path(u, set(neighbors(pos(v))))
            if path:
                self.move(u, path, "hunt")
                return
        # If walled in, move towards the closest destructible obstruction.
        goals = {n for v in self.units.values() if v["side"] == "me" for n in neighbors(pos(v))}
        path = self.path(u, goals)
        if path:
            self.move(u, path, "hunt")

    def defend(self, u, room, enemies, hunt):
        if u["cool"]:
            return
        reach = BLUEPRINTS[u["kind"]]["range"]
        enemy = min(enemies, key=lambda e: dist(pos(u), pos(e)), default=None)
        if u["kind"] == "guard":
            back = route(
                pos(u), set(neighbors(pos(room))), self.fixed, self.radius, allowed=self.net.cover
            )
            if back is not None and u["fuel"] <= len(back) + 4:
                self.home(u, room)
                return
        if enemy and dist(pos(u), pos(enemy)) <= reach:
            self.attack(u, enemy)
        elif enemy and hunt:
            path = self.path(u, set(neighbors(pos(enemy))))
            if path:
                self.move(u, path, "hunt")
        elif u["kind"] == "guard" and not enemy and dist(pos(u), pos(room)) > 3:
            self.home(u, room)
        else:
            u.update(status="watching", path=[])

    def assault(self, u, room, goal):
        """A deliberate sortie can spend its return reserve. Normal tow still applies."""
        if u["cool"]:
            return
        if u["fuel"] < 2:
            self.refuel(u)
        if u["fuel"] < 2:
            u["order"] = {"action": "home"}
            return self.home(u, room)
        reach = BLUEPRINTS["guard"]["range"]
        # A direct order always covers its ground target. Choosing other
        # opponents on the way requires an actual combat decision on port 0.
        u["trace"] = []
        target = self.at.get(goal)
        if target and target["side"] != u["side"] and dist(pos(u), goal) <= reach:
            return self.attack(u, target)
        contacts = []
        if u["mode"] == "main":
            try:
                row, enemies, _ = self.decision(u, room)
                if row["do"] in ("hunt", "defend"):
                    contacts = enemies
            except Invalid:
                # Failure of the optional escort card cannot cancel a manual order.
                pass
        targets = [v for v in contacts if dist(pos(u), pos(v)) <= reach]
        if targets:
            enemy = min(
                targets,
                key=lambda v: (
                    v["kind"] not in ("guard", "tower"),
                    v["hp"],
                    int(v["id"]),
                ),
            )
            return self.attack(u, enemy)
        # Stop at firing range of the designated point, including a wall or a core.
        cells = {
            (goal[0] + x, goal[1] + y)
            for x in range(-reach, reach + 1)
            for y in range(-reach, reach + 1)
            if abs(x) + abs(y) <= reach
        }
        path = self.path(u, cells)
        if path is None:
            # A closed defensive line must be breached instead of walking through it.
            for obstacle in sorted(contacts, key=lambda v: dist(pos(u), pos(v))):
                path = self.path(u, set(neighbors(pos(obstacle))))
                if path:
                    break
            if not path:
                raise Invalid("noPath")
        if path:
            self.move(u, path, "assault")
        else:
            u.update(status="watching", path=[])

    def haul(self, ship, room, plan):
        """One physical step per tick. The hold itself survives pauses and saves."""
        source, destination = self.freight_bases(plan)
        material = plan["resource"]
        carrying = bool(ship["freight"].get(material))
        dock = destination if carrying else source
        if self.rid(pos(ship)) == dock["id"] and dist(pos(ship), pos(dock)) <= DEPLOY_REACH:
            if carrying:
                production.transfer(ship, dock, resource=material)
                if self.g["mode"] == "frontier":
                    self.g["automation"]["haul"] = True
                ship.update(status="unloadedCargo", path=[])
                return
            space = production.storage_space(destination, material)
            check(space, "noUnload")
            amount = min(plan["amount"], source[material] - plan["reserve"], space)
            check(amount > 0, "noLoad")
            check(HOLD - production.weight(ship["freight"]) >= WEIGHTS[material], "noLoad")
            # Do not drain the dock into the hold before buying the fuel to leave.
            # A severed route waits at the source without withdrawing a shipment.
            _, steps = self.journey(ship, production.dock_tiles(destination), room, 1)
            if ship["fuel"] < min(steps, FULL) and material == "credit":
                check(self.refuel(ship) > 0, "needCredit")
                ship.update(status="refueling", path=[])
                return
            production.transfer(ship, source, resource=material, quantity=amount)
            ship.update(status="loadedCargo", path=[])
            return
        path, _ = self.journey(ship, production.dock_tiles(dock), room, 1)
        if not ship["fuel"]:
            check(self.refuel(ship) > 0, "needCredit")
        self.move(ship, path, "toDestination" if carrying else "toSource")

    def act(self, u):
        self.managed(u)
        room = self.room(u["home"])
        if u["order"]:
            order = u["order"]
            op = order["action"]
            if op == "home":
                return self.home(u, room)
            if op == "assault":
                return self.assault(u, room, pos(order))
            if op == "move":
                if pos(u) == pos(
                    order
                ):  # A new base may have cleared its site onto the destination.
                    u.update(order=None, mode="static", path=[], status="ready")
                    return
                try:
                    path, _ = self.journey(u, {pos(order)}, room, 1)
                except Invalid as exc:
                    if str(exc) != "reserve":
                        raise
                    u["order"] = {"action": "home"}
                    return self.home(u, room)
                if not u["fuel"] and u["kind"] != "worker":
                    check(self.refuel(u) > 0, "needCredit")
                self.move(u, path, "move")
                if len(path) == 1:
                    u.update(order=None, mode="static", status="ready")
                return
            return self.harvest(u, room, op, pos(order))
        if u["mode"] == "static":
            u["status"] = "ready"
            return
        row, enemies, damaged = self.decision(u, room)
        self.perform(u, room, row, enemies, damaged)

    def decision(self, u, room):
        owner = self.units[room["core"]]
        sight = BLUEPRINTS[u["kind"]]["sight"]
        enemies = [
            v
            for v in self.units.values()
            if v["side"] != u["side"] and dist(pos(v), pos(u)) <= sight
        ]
        damaged = [
            v
            for v in self.units.values()
            if v["side"] == u["side"]
            and not v.get("job")
            and v["hp"] < max_hp(v)
            and (source := self.net.connection(v)) is not None
            and source["home"] == u["home"]
        ]

        def query(name, n, recipe):
            if name == "lowGuards":
                # Include commissioned sites, so two barracks cannot both fill the same vacancy.
                return (
                    sum(
                        v["kind"] == "guard" and v["side"] == self.side and v["home"] == u["home"]
                        for v in self.units.values()
                    )
                    < n
                )
            if name == "lowCustom":
                return room["custom"].get(recipe, 0) < n
            return {
                "always": True,
                "cargo": u["cargo"] > 0,
                "danger": bool(enemies),
                "lowHP": u["hp"] * 100 < n * max_hp(u),
                "damaged": bool(damaged),
                "lowFunds": room["credit"] < n,
                "surplus": room["credit"] >= n,
                "lowTimber": room["wood"] < n,
                "lowAlloy": room["alloy"] < n,
            }[name]

        row, trace = decide(u, owner, self.team["library"], query)
        u["trace"] = trace
        return row, enemies, damaged

    def perform(self, u, room, row, enemies, damaged):
        op = row["do"]
        if op == "home":
            self.home(u, room)
        elif op in ("mine", "fell"):
            self.harvest(u, room, op)
        elif op in ("fire", "hunt", "defend"):
            self.defend(u, room, enemies, op == "hunt")
        elif op == "mend" and damaged and not u["cool"] and not room["repair"]:
            self.repair(min(damaged, key=lambda v: v["hp"] / max_hp(v)))
            u.update(cool=REPAIR_TIME, status="mend")
        elif op == "haul":
            self.haul(u, room, row["route"])
        elif op == "train":
            production.train(self, u, row["equip"])
            if self.g["mode"] == "frontier":
                self.g["automation"]["train"] = True
        elif op in ("smelt", "make") and not u["cool"]:
            self.craft(op, room, row.get("recipe"), hops=self.net.hops(pos(u), u["home"]))
            u.update(cool=6, status=op)
        elif not u["cool"]:
            u.update(status="wait", path=[])

    def achievements(self):
        g = self.g
        if g["mode"] in BATTLES:
            return
        base = g["rooms"]["0,0"]
        kinds = {
            u["kind"]
            for u in self.units.values()
            if not u["job"] and (u["kind"] in WILD or self.rid(pos(u)) == "0,0")
        }
        enough = g["mode"] != "frontier" or sum(bool(r["core"]) for r in g["rooms"].values()) >= 2
        won = (
            g["wave"] >= g["target"]
            and not g["inbound"]
            and not kinds.intersection(WILD)
            and "beacon" in kinds
            and base["core"]
            and enough
        )
        if g["mode"] == "tutorial":
            flags = [
                g["stats"]["income"] > 0,
                g["stats"]["timber"] > 0,
                "tower" in kinds,
                "forge" in kinds,
                g["stats"]["forged"] >= 3,
                "beacon" in kinds,
                bool(won),
            ]
        elif g["mode"] == "frontier":
            # Guidance never participates in settlement, construction or victory checks.
            reached = enough or any(
                r is not base and pos(r) in self.net.cover for r in g["rooms"].values()
            )
            flags = [
                g["stats"]["income"] > 0 and g["stats"]["timber"] > 0,
                "beacon" in kinds and reached,
                enough,
                g["automation"]["train"],
                g["automation"]["haul"],
            ]
        else:
            return
        while g["lesson"] < len(flags) and flags[g["lesson"]]:
            g["lesson"] += 1
        if won and g["state"] == "playing":
            g["state"] = "won"
            self.event("won")

    def advance(self, count):
        """Batch the transport only. Preserve per-tick discovery and end checks."""
        effects = []
        for _ in range(count):
            if self.g["state"] in ("won", "lost"):
                break
            self.step()
            self.observe()
            effects.extend(self.g["effects"])
        self.g["effects"] = effects[-32:]

    def step(self):
        g = self.g
        g["tick"] += 1
        g["effects"] = []
        growing = self.tiles.items() if self.size == SIZE else list(self.regrowing.items())
        for p, tile in growing:
            kind = tile["kind"]
            if kind == "crystal":
                tile["stock"] = min(NODE_MAX[kind], tile["stock"] + 5)
            elif kind == "tree" and g["tick"] % 4 == 0:
                tile["stock"] = min(NODE_MAX[kind], tile["stock"] + 1)
            if tile["stock"] == NODE_MAX.get(kind):
                self.regrowing.pop(p, None)
        wildlife.advance(self)
        if g["nextWave"] and g["tick"] >= g["nextWave"]:
            self.raiders()
        for room in g["rooms"].values():
            if room["core"] and (room["chipTicks"] or room["autoChips"]):
                controller = self if self.units[room["core"]]["side"] == self.side else self.other
                controller.fabrication(room)
        production.progress(self)
        if self.other:
            production.progress(self.other)
        if g["mode"] == "rival":
            rival.manage(self.other)
        actors = list(self.units.values())
        if self.other:
            # Alternate initiative in contests for a cell, a resource or a last shot.
            first = "opponent" if g["tick"] % 2 == 0 else "me"
            actors.sort(key=lambda u: u["side"] != first)
        for u in actors:
            if g["state"] in ("won", "lost"):
                break
            if u["id"] not in self.units or u["job"]:
                continue
            if u["side"] != "wild":
                controller = self if u["side"] == self.side else self.other
                if not controller.net.live(u):
                    u.update(status="offline", path=[], trace=[])
                    continue
            u["cool"] = max(0, u["cool"] - 1)
            try:
                if u["side"] == "wild":
                    self.raid(u)
                elif u["kind"] in OPS or u["kind"] in CARRIERS:
                    controller = self if u["side"] == self.side else self.other
                    controller.act(u)
            except Invalid as e:
                u.update(status=str(e), path=[], trace=[])
        self.achievements()

    def run(self, cmd):
        self.g["effects"] = []
        answer = self.command(cmd)
        if cmd["op"] != "tick":
            self.observe()
        self.achievements()
        return answer
