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
            point = (-3, -1)
            west.tiles[point]["stock"] = 59
            a = west.add("worker", (-3, 0), "-1,0")
            b = west.other.add("worker", (-2, -1), "1,0")
            west.observe()
            for sim, u in [(west, a), (west.other, b)]:
                sim.command(dict(op="order", id=u["id"], action="mine", x=-3, y=-1))
            g["tick"] = tick
            west.advance(1)
            self.assertEqual([a["cargo"], b["cargo"]], [64, 0] if tick == 0 else [0, 64])
            self.assertEqual(west.tiles[point]["stock"], 0)
            self.assertEqual(a["fuel"] + b["fuel"], 94)

    def test_enemy_wall_tower_worker_and_outpost_fall_through_same_attack_rule(self):
        g = self.g
        guard = self.west.add("guard", (0, 0), "-1,0")

        def fire(target):
            self.west.command(dict(op="attack", id=guard["id"], target=target["id"]))

        home = g["rooms"]["-1,0"]
        friendly = self.west.add("wall", (-1, 0), home["id"])
        with self.assertRaisesRegex(Invalid, "friendly"):
            fire(friendly)
        for kind in ("wall", "tower", "worker"):
            target = self.east.add(kind, (1, 0), "1,0")
            while target["id"] in g["units"]:
                if guard["fuel"] < 2:
                    self.west.command(dict(op="supply", id=guard["id"]))
                fire(target)
                self.west.advance(2)
            self.assertNotIn((1, 0), self.west.blocks)
        base = g["rooms"]["0,0"]
        # Claim, lose and reclaim a T3. Survivors must never bill the new owner.
        scout = self.east.add("guard", pos(base), "1,0")
        g["rooms"]["1,0"].update(wood=10, alloy=2)
        uid = self.east.command(dict(op="expand", room="0,0", id=scout["id"]))
        outpost = g["units"][uid]
        wall = self.east.add("wall", (1, 0), "0,0")
        self.west.command(dict(op="supply", id=guard["id"]))
        while uid in g["units"]:
            fire(outpost)
            self.west.advance(2)
        self.assertNotIn(wall["id"], g["units"])
        self.assertEqual(scout["home"], "1,0")
        self.assertNotEqual(pos(scout), pos(base))
        self.assertEqual(g["state"], "playing")
        self.assertEqual(base["credit"], 0)
        home.update(wood=6, alloy=2)
        self.west.command(dict(op="expand", room="0,0", id=guard["id"]))
        with self.assertRaisesRegex(Invalid, "noBase"):
            self.east.command(dict(op="chips", room="0,0"))
        self.assertEqual(base["credit"], 80)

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

    def test_ai_funds_development_scouts_and_breaks_an_unprotected_capital(self):
        for seed in (0, 3, 9, 50, 78):
            with self.subTest(seed=seed):
                g = fresh("rival", seed)
                s = Game(g)
                s.observe()
                ai = g["opponent"]
                s.advance(1)
                self.assertEqual(g["rooms"]["1,0"]["chips"], 12)
                self.assertEqual(g["rooms"]["1,0"]["credit"], 395 - 68)
                miner = next(u for u in g["units"].values() if u["kind"] == "worker")
                # The new card acts in the same tick, spending movement or collection fees.
                self.assertEqual(ai["stats"]["spent"] + miner["fuel"], 68)
                self.assertEqual(g["rooms"]["-1,0"]["chips"], 14)
                s.advance(70)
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
                s.advance(150)
                self.assertEqual(g["state"], "lost")
                self.assertEqual(ai["stats"]["kills"], 1)
                self.assertIsNone(g["rooms"]["-1,0"]["core"])
                self.assertEqual(player_view(g, "opponent")["state"], "won")
                before = deepcopy(g)
                s.advance(10)
                self.assertEqual(g["units"], before["units"])
                self.assertEqual(g["tick"], before["tick"])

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
            if guards:
                break
        self.assertTrue(guards)
        ranger = guards[0]
        sim.other.command(dict(op="order", id=ranger["id"], action="assault", x=-14, y=-1))
        intruder = sim.add("guard", (9, 0), "-1,0")
        sim.advance(5)
        self.assertNotEqual((ranger["order"] or {}).get("action"), "assault")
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
        home = g["rooms"]["-1,0"]

        def build(kind, card, x, y):
            return sim.run(dict(op="build", kind=kind, card=card, x=x, y=y))

        # A paid expedition can win without a grant or disabling the AI.
        # Claim B2 first, defend its dock, then send two waves in tandem.
        def until(tick):
            sim.advance(tick - g["tick"])
            self.assertEqual(g["state"], "playing")

        middle = g["rooms"]["0,0"]
        east = g["rooms"]["1,0"]
        build("worker", "miner", -13, -1)
        build("worker", "logger", -15, 1)
        build("worker", "logger", -15, -3)
        until(4)
        scout = build("guard", "patrol", -12, 0)
        sim.run(dict(op="order", action="move", id=scout, x=middle["x"], y=middle["y"]))
        forge = build("forge", None, -16, -2)
        for tick in (6, 12):
            until(tick)
            sim.run(dict(op="smelt", id=forge))
        until(14)
        sim.run(dict(op="expand", room=middle["id"], id=scout))
        build("worker", "balance", -3, 0)
        sim.run(dict(op="mode", id=scout, mode="main"))
        sim.run(dict(op="chips", room=middle["id"], auto=True))
        until(28)
        build("tower", "sentry", 1, 1)
        # Grow income while both islands fabricate. Wait for each island to
        # afford five equipped rangers with a small reserve for the journey.
        for tick in range(29, 250):
            until(tick)
            if tick in (50, 60):
                build("worker", "miner", -17, -1)
            for base in (home, middle):
                if (
                    base["chips"] < 10
                    and not base["chipTicks"]
                    and base["wood"] >= 5
                    and base["credit"] > 160
                ):
                    sim.run(dict(op="chips", room=base["id"]))
            if all(
                r["chips"] >= 10 and r["credit"] >= 520 and r["wood"] >= 10 for r in (home, middle)
            ):
                break
        else:
            self.fail("The two economies did not fund the expedition")
        # A visible claim changes the rival's expansion plan to a flank.
        outpost = g["rooms"]["1,-1"]["core"]
        self.assertEqual(sim.units[outpost]["side"], "opponent")
        for base, sites in (
            (home, [(-11, -1), (-12, -2), (-12, 0), (-13, -2), (-15, -1)]),
            (middle, [(2, 1), (0, 1), (1, 0), (1, 2), (0, 0)]),
        ):
            self.assertEqual(base["chips"], 10)
            for x, y in sites:
                uid = build("guard", "patrol", x, y)
                sim.run(dict(op="order", id=uid, action="assault", x=east["x"], y=east["y"]))
            self.assertEqual(base["chips"], 0)
        sim.advance((-g["tick"]) % 4)
        for _ in range(48):
            if g["state"] != "playing":
                break
            for u in list(sim.units.values()):
                if u["side"] != "me" or u["kind"] != "guard":
                    continue
                if u["fuel"] < 14 and g["rooms"][u["home"]]["credit"] > 90:
                    sim.run(dict(op="supply", id=u["id"]))
            sim.advance(4)
        self.assertEqual(g["state"], "won")
        self.assertGreater(g["opponent"]["stats"]["kills"], 0)
        self.assertIsNone(g["rooms"]["1,0"]["core"])
        self.assertIsNotNone(home["core"])
        with self.assertRaises(Invalid):
            sim.command({"op": "resume"})
