"""Decision making, combat cards, and two kinds of wild raid."""

import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial
from ordiva.world import dist, fresh, neighbors, pos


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
                base["wood"] = 6
                s.run(dict(op="build", kind="barracks", x=-15, y=-1))
                s.advance(6)
                if card in ("wait", "local1"):
                    plan = dict(
                        name=card, target="guard", rules=[dict(when="always", n=0, do=card)]
                    )
                    card = s.run(dict(op="register", card=plan))
                uid = s.run(dict(op="build", kind="guard", x=-13, y=-1, card=card))
                s.advance(5)
                if not active and card:
                    s.run(dict(op="mode", id=uid, mode="static"))
                stock = 12 if card else 14
                self.assertEqual(base["chips"], stock)
                enemy = s.other.add("guard", (-12, 0), "1,0")
                friendly = s.add("wall", (-13, 0), "-1,0")
                guard = s.units[uid]
                s.run(dict(op="order", id=uid, action="assault", x=-6, y=-1))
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
                sim.advance(350)
                self.assertEqual(worker["cards"][0], "balance")
                self.assertGreater(g["opponent"]["stats"]["income"], 0)
                self.assertGreater(g["opponent"]["stats"]["timber"], 0)
                self.assertGreaterEqual(g["opponent"]["stats"]["forged"], 2)
                self.assertIsNotNone(g["rooms"]["1,-1"]["core"])

    def test_colony_registers_and_runs_production_card_then_retools_its_logger(self):
        g = fresh("rival", 3)
        sim = Game(g)
        sim.observe()
        sim.advance(36)
        logger = next(u for u in sim.units.values() if u["cards"][0] == "logger")
        forge = next(u for u in sim.units.values() if u["kind"] == "forge")
        key = forge["cards"][0]
        self.assertNotIn(key, g["library"])
        self.assertIn(key, g["opponent"]["library"])
        self.assertEqual(forge["trace"], [(forge["id"], 0)])
        room = g["rooms"]["1,0"]
        for _ in range(220):
            old = room["chips"]
            due = room["chipTicks"] == 1
            sim.advance(1)
            if logger["cards"][0] == "balance":
                self.assertEqual(room["chips"], old + 2 * due - 2)
                break
        else:
            self.fail("No switch from logging to flexible harvesting after expansion")
        self.assertGreaterEqual(g["opponent"]["stats"]["forged"], 8)
        self.assertTrue(room["autoChips"])

    def test_injured_guard_retreats_and_pays_for_repair(self):
        g = fresh("rival", 3)
        s = Game(g)
        s.observe()
        s.advance(60)
        r = g["rooms"]["1,0"]
        guard = s.other.add("guard", (14, -10), r["id"], "patrol")
        guard["hp"] = 25
        s.other.run(dict(op="order", id=guard["id"], action="assault", x=14, y=-14))
        s.advance(1)
        self.assertEqual(guard["order"], {"action": "home"})
        # Step around the beacon before resuming the journey to the dock.
        s.advance(5)
        self.assertLess(dist(pos(guard), pos(r)), dist((14, -10), pos(r)))
        for _ in range(25):
            s.advance(1)
            if guard["hp"] > 25:
                break
        self.assertEqual(guard["hp"], 49)
        self.assertTrue(any(f["type"] == "mend" and f["n"] == 24 for f in g["effects"]))

    def test_battery_changes_mobilization_and_reinforcements_use_a_paid_barracks(self):
        g = fresh("rival", 5, difficulty="hard")
        s = Game(g)
        s.observe()
        s.advance(60)
        east = g["rooms"]["1,0"]
        guards = [u for u in s.units.values() if u["kind"] == "guard"]
        self.assertTrue(guards)
        self.assertGreaterEqual(g["opponent"]["stats"]["forged"], 3)
        self.assertTrue(any(node["hops"] for node in s.other.net.nodes))
        # Visible battery covers the expansion route. The commander must not
        # issue free builds or treat a beacon as a barracks.
        battery = []
        for p in ((1, 0), (2, 0), (2, 1)):
            battery.append(s.add("tower", p, "-1,0"))
        previous = set(s.units)
        trained = 0
        seen = False
        for _ in range(216):
            s.advance(1)
            notes = g["opponent"]["strategy"]["reports"]
            seen |= len([r for r in notes if r["kind"] == "tower"]) >= 2
            for u in s.units.values():
                if u["id"] in previous or u["kind"] != "guard":
                    continue
                trained += 1
                job = u["job"]
                self.assertIsNotNone(job)
                factory = s.units[job["producer"]]
                self.assertEqual(factory["kind"], "barracks")
                self.assertIsNone(factory["job"])
                self.assertLessEqual(dist(pos(u), pos(factory)), 3)
                self.assertTrue(s.other.net.live(factory))
                self.assertEqual(u["cards"][0], "patrol")
            previous = set(s.units)
        self.assertTrue(seen)
        self.assertGreaterEqual(trained, 2)
        self.assertGreater(g["opponent"]["stats"]["spent"], 2 * 98)
        self.assertTrue(any(u["hp"] < 95 for u in battery))
        self.assertLess(east["chips"], 14)

    def test_capital_sends_one_guard_to_a_threatened_outpost_and_holds_one_back(self):
        g = fresh("rival", 3)
        sim = Game(g)
        sim.observe()
        sim.advance(176)
        outpost = g["rooms"]["1,-1"]
        self.assertIsNotNone(outpost["core"])
        guards = [
            u
            for u in sim.units.values()
            if u["home"] == "1,0" and u["kind"] == "guard" and not u["job"]
        ]
        self.assertGreaterEqual(len(guards), 2)
        intruder = sim.add("guard", (13, -14), "-1,0")
        sim.advance(1)
        orders = [u["order"] for u in guards]
        self.assertIn(None, orders)
        self.assertIn(dict(action="assault", x=intruder["x"], y=intruder["y"]), orders)

    def test_enemy_claim_does_not_redirect_scout_before_contact(self):
        # One pair of identical maps. An unseen, already settled B2 must not
        # change resource allocation, commands or the private report list.
        g = fresh("rival", 5, difficulty="hard")
        s = Game(g)
        s.observe()
        site = g["rooms"]["0,0"]
        s.add("beacon", (-8, 1), "-1,0")
        ship = s.add("colonist", (-1, 1), "-1,0")
        ship["freight"] = dict(credit=128, wood=12, alloy=4, chips=4)
        s.run(dict(op="expand", id=ship["id"], room=site["id"]))
        other = Game(fresh("rival", 5, difficulty="hard"))
        other.observe()
        for sim in (s, other):
            sim.advance(25)
            self.assertEqual(sim.other.team["strategy"]["goal"], site["id"])
            self.assertNotIn("0,1", sim.other.seen)
        self.assertEqual(g["opponent"]["strategy"], other.other.team["strategy"])
        self.assertEqual(g["opponent"]["stats"], other.other.team["stats"])
        for _ in range(260):
            s.advance(1)
            if g["opponent"]["strategy"]["goal"] in ("1,-1", "1,1"):
                break
        self.assertIn("0,1", s.other.seen)
        self.assertTrue(any(r["kind"] == "core" for r in g["opponent"]["strategy"]["reports"]))
        self.assertIn(g["opponent"]["strategy"]["goal"], ("1,1", "1,-1"))

    def test_hard_commander_delivers_and_returns_and_escalates_on_an_ambush(self):
        g = fresh("rival", 3, difficulty="hard")
        s = Game(g)
        s.observe()
        for _ in range(400):
            s.advance(1)
            carrier = next(
                (u for u in s.units.values() if u["kind"] == "freighter" and u["freight"]), None
            )
            if carrier:
                break
        self.assertIsNotNone(carrier)
        self.assertGreater(carrier["freight"]["credit"], 0)
        self.assertGreater(carrier["freight"]["chips"], 0)
        self.assertIsNone(carrier["job"])
        # A destination lost while loading cancels departure, returning the
        # shipment to the dock rather than stranding a loaded freighter.
        recall = Game(deepcopy(g))
        lost = recall.g["rooms"]["1,-1"]["core"]
        recall.remove(recall.units[lost])
        recall.advance(2)
        self.assertFalse(recall.units[carrier["id"]]["freight"])
        self.assertIsNone(recall.units[carrier["id"]]["order"])

        # Replay the departure with an intruder next to the lane. The
        # commander can withdraw the shipment but cannot unload it remotely.
        alert = Game(deepcopy(g))
        retreat = alert.units[carrier["id"]]
        alert.advance(7)
        p = next(p for p in neighbors(pos(retreat)) if p not in alert.blocks)
        threat = alert.add("guard", p, "-1,0")
        alert.advance(1)
        self.assertEqual(retreat["freight"], carrier["freight"])
        self.assertLessEqual(dist(pos(retreat["order"]), pos(g["rooms"]["1,0"])), 3)
        self.assertTrue(
            any(
                u["kind"] == "guard"
                and u["side"] == "opponent"
                and u["order"] == dict(action="assault", x=threat["x"], y=threat["y"])
                for u in alert.units.values()
            )
        )
        for _ in range(36):
            s.advance(1)
            if not carrier["freight"]:
                break
        self.assertFalse(carrier["freight"])
        self.assertLessEqual(dist(pos(carrier), pos(g["rooms"]["1,-1"])), 3)
        for _ in range(36):
            s.advance(1)
            if dist(pos(carrier), pos(g["rooms"]["1,0"])) <= 3:
                break
        self.assertLessEqual(dist(pos(carrier), pos(g["rooms"]["1,0"])), 3)
        self.assertFalse(carrier["freight"])

    def test_hard_colony_crosses_a_narrow_lane_and_develops_both_flanks(self):
        # Seed 0 has a one-cell passage on the southern approach. An escort
        # must make room without being teleported out of the colonizer's path.
        b = initial()
        g = b["saves"]["0"] = fresh("rival", 0, difficulty="hard")
        s = Game(g)
        s.observe()
        s.advance(225)
        restored, _, _ = restore_save(export_save(b, "0"), {})
        self.assertEqual(restored["opponent"]["strategy"], g["opponent"]["strategy"])
        sim = Game(restored)
        sim.advance(425)
        for rid in ("1,1", "0,1", "1,-1", "0,-1"):
            room = restored["rooms"][rid]
            core = sim.units[room["core"]]
            self.assertEqual(core["side"], "opponent")
            self.assertTrue(
                any(
                    u["kind"] == "worker" and u["home"] == rid and not u["job"]
                    for u in sim.units.values()
                )
            )
            self.assertTrue(sim.other.net.live(core))
        self.assertGreater(restored["opponent"]["stats"]["forged"], 10)
        self.assertEqual(restored["rooms"]["-1,0"]["credit"], 395)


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
