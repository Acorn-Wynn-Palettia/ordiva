"""Decision making, combat cards, and two kinds of wild raid."""

import unittest

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial
from ordiva.world import BLUEPRINTS, dist, fresh, pos


class ExpeditionTest(unittest.TestCase):
    def test_explicit_target_is_free_to_choose_but_escort_requires_running_card(self):
        for card, active, escort in [
            (None, False, False),
            ("patrol", False, False),
            ("patrol", True, True),
            ("escort", True, True),
            ("wait", True, False),
            ("local1", True, False),  # unresolved optional call
        ]:
            with self.subTest(card=card, active=active):
                g = fresh("duel", 3)
                s = Game(g)
                s.observe()
                base = g["rooms"]["-1,0"]
                base["wood"] = 2
                if card in ("wait", "local1"):
                    plan = dict(
                        name=card, target="guard", rules=[dict(when="always", n=0, do=card)]
                    )
                    card = s.run(dict(op="register", card=plan))
                uid = s.run(dict(op="build", kind="guard", x=-13, y=-1, card=card))
                if not active and card:
                    s.run(dict(op="mode", id=uid, mode="static"))
                stock = 12 if card else 14
                self.assertEqual(base["chips"], stock)
                enemy = s.other.add("guard", (-12, 0), "1,0")
                friendly = s.add("wall", (-13, 0), "-1,0")
                guard = s.units[uid]
                s.run(dict(op="order", id=uid, action="assault", x=14, y=1))
                s.advance(1)
                self.assertEqual(enemy["hp"], 63 if escort else 75)
                self.assertEqual(guard["fuel"], 46 if escort else 47)
                self.assertEqual(friendly["hp"], 115)
                s.run(dict(op="order", id=uid, action="assault", x=-12, y=0))
                s.advance(2)
                self.assertEqual(enemy["hp"], 51 if escort else 63)
                self.assertEqual(base["chips"], stock)

    def test_economic_recovery_without_chips_or_timber(self):
        for surviving_miner in (False, True):
            with self.subTest(surviving_miner=surviving_miner):
                g = fresh("rival", 3)
                sim = Game(g)
                sim.observe()
                r = g["rooms"]["1,0"]
                r["chips"] = 0
                if surviving_miner:
                    sim.other.add("worker", (13, 1), r["id"], "miner")
                sim.advance(5)
                worker = next(
                    u for u in sim.units.values() if u["kind"] == "worker" and not u["cards"][0]
                )
                self.assertEqual(worker["order"]["action"], "fell")
                self.assertEqual(r["chips"], 0)
                sim.advance(175)
                self.assertEqual(worker["cards"][0], "balance")
                self.assertGreater(g["opponent"]["stats"]["income"], 0)
                self.assertGreater(g["opponent"]["stats"]["timber"], 0)
                self.assertGreaterEqual(g["opponent"]["stats"]["forged"], 2)
                self.assertIsNotNone(g["rooms"]["0,0"]["core"])

    def test_colony_registers_and_runs_production_card_then_retools_its_logger(self):
        g = fresh("rival", 3)
        sim = Game(g)
        sim.observe()
        sim.advance(21)
        logger = next(u for u in sim.units.values() if u["cards"][0] == "logger")
        forge = next(u for u in sim.units.values() if u["kind"] == "forge")
        key = forge["cards"][0]
        self.assertNotIn(key, g["library"])
        self.assertIn(key, g["opponent"]["library"])
        self.assertEqual(forge["trace"], [(forge["id"], 0)])
        room = g["rooms"]["1,0"]
        for _ in range(120):
            old = room["chips"]
            due = room["chipTicks"] == 1
            sim.advance(1)
            if logger["cards"][0] == "balance":
                self.assertEqual(room["chips"], old + 2 * due - 2)
                break
        else:
            self.fail("No switch from logging to flexible harvesting after expansion")
        self.assertEqual(room["alloy"], 2)
        self.assertTrue(room["autoChips"])

    def test_injured_guard_retreats_and_pays_for_repair(self):
        g = fresh("rival", 3)
        s = Game(g)
        s.observe()
        s.advance(60)
        r = g["rooms"]["1,0"]
        guard = s.other.add("guard", (4, 0), r["id"], "patrol")
        guard["hp"] = 25
        s.other.run(dict(op="order", id=guard["id"], action="assault", x=-14, y=-1))
        s.advance(1)
        self.assertEqual(guard["order"], {"action": "home"})
        self.assertLess(dist(pos(guard), pos(r)), dist((4, 0), pos(r)))
        for _ in range(25):
            s.advance(1)
            if guard["hp"] > 25:
                break
        self.assertEqual(guard["hp"], 65)
        self.assertTrue(any(f["type"] == "mend" and f["n"] == 40 for f in g["effects"]))

    def test_three_sentries_prompt_paid_relay_and_reinforcements(self):
        g = fresh("rival", 3)
        s = Game(g)
        s.observe()
        for tick, x, y, card in (
            (0, -11, -1, "miner"),
            (0, -12, -2, "logger"),
            (6, -11, -1, "sentry"),
            (7, -12, -2, "sentry"),
            (28, -12, 0, "sentry"),
        ):
            s.advance(tick - g["tick"])
            kind = "tower" if card == "sentry" else "worker"
            s.run(dict(op="build", kind=kind, x=x, y=y, card=card))
        east = g["rooms"]["1,0"]
        for _ in range(170):
            s.advance(1)
            last = g["opponent"]["log"][0]
            if last["code"] != "built" or last["tick"] != g["tick"]:
                continue
            if last["n"] == "beacon":
                self.assertGreaterEqual(g["opponent"]["stats"]["forged"], 5)
                self.assertEqual(east["alloy"], 0)
            if last["n"] == "guard":
                u = s.units[str(g["seq"])]
                if u["home"] == "1,0" and dist(last["pos"], pos(east)) > 3:
                    relay = next(v for v in s.units.values() if v["kind"] == "beacon")
                    self.assertEqual(relay["home"], "1,0")
                    self.assertLessEqual(dist(last["pos"], pos(relay)), 3)
                    self.assertEqual(u["cards"][0], "patrol")
                    self.assertEqual(u["order"]["action"], "assault")
                    break
        else:
            self.fail("The colony never reinforced its assault from a beacon")

    def test_capital_sends_one_guard_to_a_threatened_outpost_and_holds_one_back(self):
        for pressure in (False, True):
            g = fresh("rival", 3)
            sim = Game(g)
            sim.observe()
            sim.advance(72)
            if pressure:
                sim.add("guard", (-5, 0), "-1,0")
            sim.advance(1)
            orders = [
                u["order"]
                for u in sim.units.values()
                if u["home"] == "1,0" and u["kind"] == "guard"
            ]
            self.assertEqual(len(orders), 2)
            self.assertIn(None, orders)
            dispatched = [order for order in orders if order]
            self.assertEqual(dispatched, [dict(action="assault", x=-5, y=0)] if pressure else [])

    def test_enemy_claim_does_not_redirect_scout_before_contact(self):
        g = fresh("rival", 3)
        s = Game(g)
        s.observe()
        site = g["rooms"]["0,0"]
        west = g["rooms"]["-1,0"]
        west.update(wood=6, alloy=2)
        guard = s.add("guard", pos(site), west["id"])
        s.run(dict(op="expand", id=guard["id"], room=site["id"]))
        s.advance(25)
        scout = next(
            u for u in s.units.values() if u["side"] == "opponent" and u["kind"] == "guard"
        )
        self.assertEqual(pos(scout["order"]), pos(site))
        self.assertGreater(dist(pos(scout), pos(site)), BLUEPRINTS["guard"]["sight"])
        empty = Game(fresh("rival", 3))
        empty.observe()
        empty.advance(25)
        other_scout = next(u for u in empty.units.values() if u["kind"] == "guard")
        self.assertEqual(scout["order"], other_scout["order"])
        s.advance(50)
        other = g["rooms"]["1,-1"]["core"]
        self.assertEqual(s.units[other]["side"], "opponent")
        self.assertEqual(s.units[site["core"]]["side"], "me")
        s.advance(230)
        self.assertEqual(g["state"], "lost")
        self.assertIsNone(site["core"])  # Clear the outpost and advance to the capital.


class WildlifeTest(unittest.TestCase):
    def test_harrier_skirts_a_wall_for_loaded_worker_but_raider_hits_the_wall(self):
        for kind in ("harrier", "raider"):
            g = fresh("peaceful", 3)
            s = Game(g)
            wall = s.add("wall", (1, 0), "0,0")
            target = s.add("worker", (0, 0), "0,0")
            target.update(material="credit", cargo=64)
            beast = s.add(kind, (2, 0), "0,0", side="wild")
            s.advance(6)
            if kind == "harrier":
                self.assertEqual(wall["hp"], 115)
                self.assertNotEqual(pos(beast), (2, 0))
                s.advance(1)
                self.assertEqual(target["hp"], 27)
            else:
                self.assertEqual(wall["hp"], 91)
                self.assertEqual(target["hp"], 35)

    def test_visible_cargo_outranks_an_empty_worker_but_not_beyond_sight(self):
        for target in ((2, 2), (-6, 0)):
            g = fresh("peaceful", 3)
            s = Game(g)
            cargo = s.add("worker", target, "0,0")
            cargo.update(material="wood", cargo=4)
            empty = s.add("worker", (2, -1), "0,0")
            s.add("harrier", (2, 0), "0,0", side="wild")
            s.advance(3)
            if target == (2, 2):
                self.assertEqual((cargo["hp"], empty["hp"]), (27, 35))
            else:
                self.assertEqual((cargo["hp"], empty["hp"]), (35, 19))

    def test_mixed_waves_keep_count_and_backup_without_changing_tutorial(self):
        for mode in ("peaceful", "frontier", "tutorial"):
            b = initial()
            g = b["saves"]["0"] = fresh(mode, 3)
            s = Game(g)
            s.observe()
            s.raiders()
            s.advance(3)
            self.assertNotIn("harrier", [u["kind"] for u in s.units.values()])
            for u in list(s.units.values()):
                if u["side"] == "wild":
                    s.remove(u)
            s.raiders()
            s.advance(3)
            kinds = [u["kind"] for u in s.units.values() if u["side"] == "wild"]
            self.assertEqual(len(kinds), 2 + int(mode == "frontier"))
            self.assertEqual(kinds.count("harrier"), int(mode != "tutorial"))
            with self.assertRaises(Invalid):
                s.run(dict(op="build", kind="harrier", x=1, y=0))
            w, _, _ = restore_save(export_save(b, "0"), {})
            Game(w).advance(10)
            s.advance(10)
            self.assertEqual(w["units"], g["units"])

    def test_remaining_harrier_blocks_victory(self):
        g = fresh("frontier", 3)
        s = Game(g)
        s.observe()
        r = g["rooms"]["1,0"]
        g["rooms"]["0,0"].update(wood=20, alloy=8)
        s.run(dict(op="build", kind="beacon", x=7, y=1))
        uid = s.run(dict(op="build", kind="colonist", x=1, y=0))
        s.advance(6)
        s.run(dict(op="loadCargo", room="0,0", id=uid, preset="third"))
        s.run(dict(op="order", action="move", id=uid, x=r["x"], y=r["y"]))
        s.advance(22)
        s.run(dict(op="expand", room=r["id"], id=uid))
        s.advance(8)
        g["wave"] = g["target"]
        last = s.add("harrier", (2, 0), "0,0", side="wild")
        s.achievements()
        self.assertEqual(g["state"], "playing")
        s.remove(last)
        s.achievements()
        self.assertEqual(g["state"], "won")
