"""Combat, two independent T3 accounts, and the ordinary economic AI loop."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import PRESETS, Invalid
from ordiva.game import Game
from ordiva.session import apply, initial, player_view, request
from ordiva.world import BLUEPRINTS, CAPITALS, fresh, pos, room_id


class ConflictTest(unittest.TestCase):
    def setUp(self):
        self.g = fresh("duel", 3)
        self.west = Game(self.g)
        self.east = self.west.other
        self.west.observe()

    def test_duel_opening_equal_rotated_and_private(self):
        g = self.g
        self.assertIsNone(g["rooms"]["0,0"]["core"])
        views = []
        for side, rid in CAPITALS.items():
            view = player_view(g, side)
            self.assertEqual(view["capital"], rid)
            self.assertEqual(view["rooms"][rid]["credit"], 395)
            self.assertEqual(len(view["units"]), 1)
            self.assertEqual(next(iter(view["units"].values()))["side"], "me")
            self.assertEqual(view["rooms"][rid]["chips"], 14)
            self.assertNotIn("opponent", view)
            self.assertNotIn("seq", view)
            tiles = {(t["x"], t["y"], t["kind"]) for t in g["tiles"] if room_id(*pos(t)) == rid}
            views.append(tiles)
        self.assertEqual(views[0], {(-x, -y, k) for x, y, k in views[1]})
        self.west.run(dict(op="build", kind="worker", x=-13, y=0, card="miner"))
        self.west.advance(10)
        other = player_view(g, "opponent")
        self.assertEqual(other["effects"], [])
        self.assertEqual(other["log"], [])
        self.assertEqual(other["stats"]["income"], 0)
        self.assertGreater(g["stats"]["income"], 0)
        self.assertEqual(len(other["units"]), 1)

    def test_guest_custom_cards_owner_calls_and_recipes_are_local(self):
        g = self.g
        for controller, rid, uid, name in [
            (self.west, "-1,0", "1", "west"),
            (self.east, "1,0", "2", "east"),
        ]:
            controller.command(dict(op="recipe", room=rid, name=name, credit=20, wood=0, value=15))
            controller.command(dict(op="make", room=rid, name=name))
            key = controller.command(dict(op="register", card={**PRESETS["miner"], "name": name}))
            controller.command(dict(op="load", id=uid, card=key, port=1))
            x = -13 if controller is self.west else 13
            controller.command(dict(op="build", kind="worker", card="relay", x=x, y=0))
        self.west.advance(16)
        for side, rid in CAPITALS.items():
            view = player_view(g, side)
            name = "west" if side == "me" else "east"
            self.assertEqual(set(view["blueprints"]), {name})
            self.assertEqual(view["rooms"][rid]["custom"], {name: 1})
            self.assertEqual(view["library"][key]["name"], name)
            self.assertEqual(view["rooms"][rid]["chips"], 10)
            self.assertGreater(view["stats"]["income"], 0)
            worker = next(u for u in view["units"].values() if u["kind"] == "worker")
            self.assertEqual(worker["trace"][-1], (view["rooms"][rid]["core"], 1))

    def test_contested_deposit_is_finite_and_initiative_alternates(self):
        # Arrange a single remaining shipment beside two haulers in neutral territory.
        for tick in (0, 1):
            g = fresh("duel", 3)
            west = Game(g)
            # The east has already settled B2. The west reaches its crystal via the border.
            west.add("beacon", (-8, -1), "-1,0")
            outpost = g["rooms"]["0,0"]
            outpost["core"] = west.other.add("core", pos(outpost), "0,0")["id"]
            point = (-3, -1)
            west.tiles[point]["stock"] = 59
            a = west.add("worker", (-3, 0), "-1,0")
            b = west.other.add("worker", (-2, -1), "0,0")
            west.observe()
            for sim, u in [(west, a), (west.other, b)]:
                sim.command(dict(op="order", id=u["id"], action="mine", x=-3, y=-1))
            g["tick"] = tick
            west.advance(1)
            self.assertEqual([a["cargo"], b["cargo"]], [64, 0] if tick == 0 else [0, 64])
            self.assertEqual(west.tiles[point]["stock"], 0)
            self.assertEqual(a["fuel"] + b["fuel"], 94)

    def test_enemy_wall_tower_worker_and_outpost_fall_through_same_attack_rule(self):
        # Both factions have a legal line to this seed's neutral flag.
        g = fresh("duel", 5)
        west = Game(g)
        east = west.other
        west.add("beacon", (-8, 1), "-1,0")
        east.add("beacon", (8, 1), "1,0")
        guard = west.add("guard", (-1, 1), "-1,0")

        def fire(target):
            west.command(dict(op="attack", id=guard["id"], target=target["id"]))

        friendly = west.add("wall", (-1, 2), "-1,0")
        with self.assertRaisesRegex(Invalid, "friendly"):
            fire(friendly)
        for kind in ("wall", "tower", "worker"):
            target = east.add(kind, (1, 1), "1,0")
            while target["id"] in g["units"]:
                if guard["fuel"] < 2:
                    west.command(dict(op="supply", id=guard["id"]))
                fire(target)
                west.advance(2)
            self.assertNotIn((1, 1), west.blocks)
        base = g["rooms"]["0,0"]
        scout = east.add("guard", pos(base), "1,0")
        ship = east.add("colonist", (1, 1), "1,0")
        ship["freight"] = dict(credit=128, wood=12, alloy=4, chips=4)
        uid = east.command(dict(op="expand", room="0,0", id=ship["id"]))
        self.assertNotEqual(pos(scout), pos(base))
        west.advance(8)
        outpost = g["units"][uid]
        self.assertEqual(outpost["kind"], "core")
        wall = east.add("wall", (0, 0), "0,0")
        survivor = east.add("worker", (1, 2), "0,0")
        west.command(dict(op="supply", id=guard["id"]))
        while uid in g["units"]:
            fire(outpost)
            west.advance(2)
        self.assertNotIn(wall["id"], g["units"])
        self.assertEqual(survivor["home"], "1,0")
        self.assertEqual(g["state"], "playing")
        self.assertEqual(base["credit"], 0)
        ship = west.add("colonist", (-2, 1), "-1,0")
        ship["freight"] = dict(credit=128, wood=12, alloy=4, chips=4)
        west.command(dict(op="expand", room="0,0", id=ship["id"]))
        west.advance(8)
        with self.assertRaisesRegex(Invalid, "noBase"):
            east.command(dict(op="chips", room="0,0"))
        self.assertEqual((base["credit"], base["chips"]), (83, 4))

    def test_tower_card_charges_its_own_t3_and_fog_blocks_target_ids(self):
        g = self.g
        tower = self.east.add("tower", (12, 0), "1,0", "sentry")
        with self.assertRaisesRegex(Invalid, "missing"):
            self.east.command(dict(op="attack", id=tower["id"], target="1"))
        target = self.west.add("worker", (11, 0), "-1,0", "miner")
        target["mode"] = "static"
        self.west.advance(1)
        self.assertEqual(target["hp"], BLUEPRINTS["worker"]["hp"] - 16)
        self.assertEqual(g["rooms"]["1,0"]["credit"], 393)
        self.assertEqual(g["rooms"]["-1,0"]["credit"], 395)
        self.assertEqual(g["opponent"]["stats"]["spent"], 2)
        self.assertEqual(player_view(g, "opponent")["effects"][-1]["type"], "shot")
        self.assertEqual(player_view(g)["effects"][-1]["type"], "hit")

    def test_suggested_duel_seed_supports_a_paid_attack_from_either_capital(self):
        # Run each opening against an idle seat. Geometric range alone is not
        # sufficient: a central outpost and a passable route must actually work.
        for side in ("me", "opponent"):
            with self.subTest(side=side):
                self._play_crossing(side)

    def _play_crossing(self, side):
        g = fresh("duel", 5)
        host = Game(g)
        host.observe()
        east = side == "opponent"
        seat = host.other if east else host
        sign = 1 if east else -1
        home = CAPITALS[side]
        target = g["rooms"]["-1,0" if east else "1,0"]

        def build(kind, x, y, card=None):
            return seat.run(dict(op="build", kind=kind, x=x, y=y, card=card))

        def until(t):
            host.advance(t - g["tick"])

        build("worker", 13 * sign, 0, "logger")
        build("worker", 14 * sign, -sign, "miner")
        until(16)
        build("forge", 16 * sign, sign, "foundry")
        until(66)
        build("beacon", 8 * sign, 1)
        build("barracks", 13 * sign, sign)
        ship = build("colonist", 11 * sign, 0)
        until(102)
        for preset in ("metal", "funds"):
            seat.run(dict(op="loadCargo", id=ship, room=home, preset=preset))
        flag = g["rooms"]["0,0"]
        seat.run(dict(op="order", id=ship, action="move", x=flag["x"], y=flag["y"]))
        until(127)
        seat.run(dict(op="expand", id=ship, room=flag["id"]))
        until(139)
        self.assertEqual((flag["core"], flag["chips"]), (ship, 0))
        build("beacon", -6 * sign, -1 if east else 0)
        until(160)
        front = build("guard", 11 * sign, sign, "patrol")
        until(168)
        rear = build("guard", 12 * sign, 0, "patrol")
        until(176)
        for uid in (front, rear):
            seat.run(dict(op="order", id=uid, action="assault", x=target["x"], y=target["y"]))
        until(270)
        self.assertIsNone(target["core"])
        self.assertEqual(player_view(g, side)["state"], "won")

    def test_ai_funds_development_scouts_and_breaks_an_unprotected_capital(self):
        for seed in (5, 7, 78):
            with self.subTest(seed=seed):
                g = fresh("rival", seed)
                s = Game(g)
                s.observe()
                ai = g["opponent"]
                s.advance(1)
                self.assertEqual(g["rooms"]["1,0"]["chips"], 12)
                self.assertEqual(g["rooms"]["1,0"]["credit"], 395 - 68)
                miner = next(u for u in g["units"].values() if u["kind"] == "worker")
                self.assertIsNotNone(miner["job"])
                self.assertFalse(miner["trace"])
                self.assertEqual(ai["stats"]["spent"] + miner["fuel"], 68)
                self.assertEqual(g["rooms"]["-1,0"]["chips"], 14)
                for _ in range(300):
                    s.advance(1)
                    if g["rooms"]["0,0"]["core"]:
                        break
                forward = g["rooms"]["0,0"]
                self.assertEqual(g["units"][forward["core"]]["side"], "opponent")
                self.assertIn(f"{forward['x']},{forward['y']}", ai["seen"])
                self.assertGreater(ai["stats"]["income"], 0)
                self.assertGreater(ai["stats"]["timber"], 0)
                self.assertGreaterEqual(ai["stats"]["forged"], 2)
                self.assertTrue(
                    {"worker", "tower", "forge", "guard"}
                    <= {u["kind"] for u in g["units"].values()}
                )
                s.advance(435)
                self.assertEqual(g["state"], "lost")
                self.assertEqual(ai["stats"]["kills"], 1)
                self.assertIsNone(g["rooms"]["-1,0"]["core"])
                self.assertEqual(player_view(g, "opponent")["state"], "won")
                before = deepcopy(g)
                s.advance(10)
                self.assertEqual(g["units"], before["units"])
                self.assertEqual(g["tick"], before["tick"])

    def test_ai_occupies_a_reachable_flank_where_center_cannot_be_linked(self):
        for seed in (0, 3, 9, 50):
            with self.subTest(seed=seed):
                g = fresh("rival", seed)
                s = Game(g)
                s.observe()
                s.advance(300)
                self.assertTrue(any(g["rooms"][k]["core"] for k in ("1,-1", "1,1")))
                self.assertTrue(
                    any(
                        u["kind"] == "worker" and u["home"] != "1,0" and u["side"] == "opponent"
                        for u in s.units.values()
                    )
                )
                self.assertGreater(g["opponent"]["stats"]["forged"], 2)
                self.assertGreater(g["opponent"]["stats"]["spent"], 0)

    def test_no_ai_build_without_funds_and_defense_responds_to_sight(self):
        g = fresh("rival", 3)
        sim = Game(g)
        sim.observe()
        r = g["rooms"]["1,0"]
        r["credit"] = 0
        sim.advance(12)
        self.assertEqual(len(g["units"]), 2)
        self.assertEqual(r["chips"], 14)
        r["credit"] = 395
        for _ in range(80):
            sim.advance(1)
            guards = [u for u in g["units"].values() if u["home"] == "1,0" and u["kind"] == "guard"]
            if guards and not guards[0]["job"]:
                break
        self.assertTrue(guards)
        ranger = guards[0]
        sim.other.command(dict(op="order", id=ranger["id"], action="assault", x=14, y=6))
        intruder = sim.add("guard", (9, 0), "-1,0")
        sim.advance(5)
        self.assertNotEqual(ranger["order"], dict(action="assault", x=14, y=6))
        self.assertLess(intruder["hp"], BLUEPRINTS["guard"]["hp"])

    def test_two_account_backups_continue_and_reject_cross_team_forgery(self):
        for mode in ("duel", "rival"):
            book = initial()
            request(book, dict(op="new", mode=mode, seed=3, slot=1, rev=0))
            g = book["saves"]["1"]
            if mode == "duel":
                key = request(
                    book,
                    dict(op="register", card={**PRESETS["miner"], "name": "East"}, rev=1),
                    side="opponent",
                    joined=True,
                )["result"]
                request(
                    book,
                    dict(op="build", kind="worker", x=13, y=0, card=key, rev=2),
                    side="opponent",
                    joined=True,
                )
            Game(g).advance(90)
            text = export_save(book, "1")
            copy, deck, _ = restore_save(text, {})
            self.assertFalse(deck)
            self.assertEqual(
                json.loads(export_save({**book, "saves": {"1": copy}}, "1")), json.loads(text)
            )
            Game(g).advance(120)
            Game(copy).advance(120)
            self.assertEqual(copy["state"], g["state"])
            self.assertEqual(copy["stats"], g["stats"])
            self.assertEqual(copy["opponent"]["stats"], g["opponent"]["stats"])
            restore_save(export_save(book, "1"), {})
            for edit in (
                lambda w: w["units"]["2"].update(side="me"),
                lambda w: w["opponent"].update(chips=-1),
                lambda w: w["rooms"]["1,0"].update(chips=-1),
                lambda w: w["opponent"]["library"].update(sentry=PRESETS["miner"]),
                lambda w: w["units"]["1"].update(home="1,0"),
                lambda w: w.update(nextWave=1),
            ):
                raw = json.loads(text)
                edit(raw["world"])
                with self.assertRaisesRegex(Invalid, "badSave"):
                    restore_save(json.dumps(raw), {})
            if mode == "duel":
                out = json.loads(
                    apply(None, json.dumps(dict(op="restore", rev=0, slot=1, text=text)))
                )
                self.assertEqual(out, {"error": "desktopOnly"})

    def test_player_can_defeat_a_working_colony_with_paid_expeditions(self):
        g = fresh("rival", 3)
        sim = Game(g)
        sim.observe()
        home, middle, east = (g["rooms"][rid] for rid in ("-1,0", "0,0", "1,0"))

        def cmd(op, **fields):
            return sim.run(dict(op=op, **fields))

        def build(kind, x, y, card=None):
            return cmd("build", kind=kind, x=x, y=y, card=card)

        def order(uid, point, action="assault"):
            cmd("order", id=uid, action=action, x=point[0], y=point[1])

        def until(tick):
            sim.advance(tick - g["tick"])
            self.assertEqual(g["state"], "playing")

        # Ordinary opening without grants. Escort a charter, then deliver
        # reinforcements using a separate ship from the western foundry.
        build("worker", -13, -1, "miner")
        build("worker", -15, 1, "logger")
        build("worker", -15, -3, "miner")
        until(14)
        build("forge", -16, -2, "foundry")
        cmd("chips", room=home["id"], auto=True)
        cmd("chips", room=home["id"])
        until(54)
        build("beacon", -8, 1)
        build("barracks", -12, -2)
        ship = build("colonist", -11, -1)
        until(88)
        for preset in ("metal", "third"):
            cmd("loadCargo", id=ship, room=home["id"], preset=preset)
        order(ship, pos(middle), "move")
        first = build("guard", -12, 0, "patrol")
        until(94)
        order(first, pos(middle))
        second = build("guard", -11, -1, "patrol")
        until(100)
        order(second, pos(middle))
        until(110)
        cmd("expand", room=middle["id"], id=ship)
        until(120)
        self.assertEqual(middle["core"], ship)
        for uid in (first, second):
            order(uid, (4, 1))
        build("worker", -1, 0, "balance")
        cmd("chips", room=middle["id"], auto=True)
        relief = build("freighter", -15, 0)
        until(125)
        for preset in ("metal", "funds"):
            cmd("loadCargo", id=relief, room=home["id"], preset=preset)
        order(relief, (-2, 1), "move")
        until(135)
        cmd("chips", room=middle["id"])
        until(153)
        delivered = cmd("unload", id=relief, room=middle["id"])
        self.assertGreater(delivered["alloy"], 0)
        order(relief, (-15, -2), "move")
        barracks = build("barracks", 4, -1)
        until(160)
        tower = build("tower", 5, -1, "sentry")
        until(180)
        outpost = g["rooms"]["1,-1"]["core"]
        self.assertEqual(sim.units[outpost]["side"], "opponent")

        # Hold the forward base. Both barracks train paid units, issuing
        # ground orders directly when no chips are available for escorts.
        docks = [
            (home, [(-11, -1), (-12, 0), (-13, -2), (-12, -3), (-11, 0)]),
            (middle, [(7, -1), (6, -1), (6, 0), (5, -2), (5, 0), (3, -2), (4, -2), (3, 0)]),
        ]
        relay = None
        for tick in range(180, 500):
            for r, _ in docks:
                if not r["chipTicks"] and r["chips"] < 14 and r["wood"] >= 4 and r["credit"] > 160:
                    cmd("chips", room=r["id"])
            if tick == 188:
                build("worker", -3, 0, "miner")
            if tick == 260:
                relay = build("beacon", 6, 0)
            if tick >= 190 and tick % 6 == 0:
                for r, sites in docks:
                    if r["credit"] <= 120 or r["wood"] < 2:
                        continue
                    for p in sites:
                        if p not in sim.blocks and (r["id"], p) in sim.net.local:
                            build("guard", *p, "patrol" if r["chips"] >= 2 else None)
                            break
            if not middle["repair"] and middle["credit"] > 65:
                for uid in (relay, tower, barracks, ship):
                    u = sim.units.get(uid)
                    if u and not u["job"] and u["hp"] + 16 <= BLUEPRINTS[u["kind"]]["hp"]:
                        cmd("repair", id=uid)
                        break
            goal = (7, 0)
            if tick >= 264:
                # Once the forward relay is online, focus any visible sentry
                # covering the approach before committing to the capital.
                goal = next(
                    (
                        pos(v)
                        for v in player_view(g)["units"].values()
                        if v["side"] == "enemy"
                        and v["kind"] == "tower"
                        and room_id(*pos(v)) == east["id"]
                        and pos(v) in sim.net.cover
                    ),
                    pos(east),
                )
            for u in sim.units.values():
                if u["side"] != "me" or u["kind"] != "guard" or u["job"]:
                    continue
                if u["fuel"] < 10:
                    cmd("supply", id=u["id"])
                if not u["order"] or pos(u["order"]) != goal:
                    order(u["id"], goal)
            sim.advance(1)
            if g["state"] != "playing":
                break
        self.assertEqual(g["state"], "won")
        self.assertGreater(g["opponent"]["stats"]["kills"], 0)
        self.assertIsNone(g["rooms"]["1,0"]["core"])
        self.assertIsNotNone(home["core"])
        with self.assertRaises(Invalid):
            sim.command({"op": "resume"})
