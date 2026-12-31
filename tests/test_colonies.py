"""Settlement, deployment, real-time fabrication and portable saves."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, load, player_view, request
from ordiva.world import CHIP_LIMIT, CHIP_TIME, TIMES, WORLD_VERSION, fresh, pos, sight


class ColonyTest(unittest.TestCase):
    def setUp(self):
        self.g = fresh("peaceful", 3)
        self.sim = Game(self.g)
        self.sim.observe()
        self.base = self.g["rooms"]["0,0"]
        self.base.update(credit=1000, wood=30, alloy=10)

    def put(self, kind, x, y, card=None):
        return self.sim.run(dict(op="build", kind=kind, x=x, y=y, card=card))

    def settle(self):
        r = self.g["rooms"]["1,0"]
        self.sim.add("beacon", (7, 1), "0,0")
        ship = self.sim.add("colonist", pos(r), "0,0")
        ship["freight"] = {"wood": 6, "credit": 125, "alloy": 2, "chips": 4}
        self.sim.run(dict(op="expand", room="1,0", id=ship["id"]))
        self.sim.advance(TIMES["core"])
        return r, self.sim.add("guard", (15, 0), r["id"])

    def test_further_relay_needs_management_and_a_finished_barracks(self):
        self.put("wall", -6, 0)
        self.put("worker", 6, 0)
        with self.assertRaisesRegex(Invalid, "needSight"):
            self.put("wall", 7, -2)
        beacon = self.put("beacon", 5, 0)
        self.sim.advance(TIMES["beacon"])
        second = self.put("beacon", 6, -1)
        self.put("wall", 7, -2)
        with self.assertRaisesRegex(Invalid, "noBase"):
            self.put("worker", 8, 0)
        with self.assertRaisesRegex(Invalid, "needBarracks"):
            self.put("guard", 7, -3)
        self.put("barracks", 6, -2)
        self.sim.advance(TIMES["barracks"])
        ranger = self.put("guard", 7, -1, "patrol")
        self.sim.advance(TIMES["guard"])
        self.assertEqual(self.g["units"][ranger]["home"], "0,0")
        self.assertEqual(self.base["chips"], 12)
        self.sim.run(dict(op="scrap", id=beacon))
        self.assertIn(ranger, self.g["units"])
        self.assertFalse(self.sim.net.live(self.sim.units[second]))
        with self.assertRaisesRegex(Invalid, "offline"):
            self.put("tower", 7, -3)

    def test_lost_sight_is_not_permission_to_probe_occupancy(self):
        beacon = self.put("beacon", 5, 0)
        self.sim.advance(TIMES["beacon"])
        self.sim.run(dict(op="scrap", id=beacon))
        self.assertIn("7,-3", self.g["seen"])
        self.assertNotIn((7, -3), sight(self.g, "me"))
        self.sim.add("raider", (7, -3), "0,0", side="wild")
        for x in (6, 7):
            with self.assertRaisesRegex(Invalid, "needSight"):
                self.put("wall", x, -3)

    def test_delivered_chips_can_automate_with_exhausted_parent(self):
        self.base["chips"] = 0
        r, guard = self.settle()
        self.assertEqual((r["chips"], r["credit"]), (4, 80))
        self.put("worker", 14, 0, "balance")
        self.assertEqual((r["chips"], r["credit"]), (2, 12))
        self.sim.run(dict(op="load", id=guard["id"], port=0, card="patrol"))
        self.assertEqual(r["chips"], 0)
        self.sim.advance(90)
        self.assertGreater(r["credit"], 100)
        self.assertGreaterEqual(r["wood"], 4)
        self.assertEqual((self.base["chips"], r["chips"]), (0, 0))

    def test_remote_install_uses_only_home_stock_and_failures_are_atomic(self):
        r, guard = self.settle()
        self.sim.relocate(guard, (1, 0))
        r["chips"] = 0
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "needChip"):
            self.sim.command(dict(op="load", id=guard["id"], card="patrol", port=0))
        with self.assertRaisesRegex(Invalid, "needChip"):
            self.sim.command(dict(op="build", kind="worker", x=14, y=0, card="miner"))
        self.assertEqual(before, self.g)
        r["chips"] = 2
        self.sim.run(dict(op="load", id=guard["id"], card="patrol", port=0))
        self.sim.run(dict(op="load", id=guard["id"], card=None, port=0))
        self.assertEqual((r["chips"], self.base["chips"]), (0, 14))

    def test_no_instant_production_or_parallel_batches_per_room(self):
        r, _ = self.settle()
        r["wood"] = 2
        self.sim.run(dict(op="chips", room=r["id"]))
        self.sim.run(dict(op="chips", room="0,0"))
        self.assertEqual((r["credit"], r["wood"], r["chips"], r["chipTicks"]), (32, 0, 4, 24))
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "chipBusy"):
            self.sim.command(dict(op="chips", room="0,0"))
        self.assertEqual(self.g, before)
        self.sim.advance(23)
        self.assertEqual((r["chips"], self.base["chips"]), (4, 14))
        self.sim.advance(1)
        self.assertEqual((r["chips"], self.base["chips"]), (6, 16))
        self.assertEqual(r["chipTicks"], 0)
        self.base["chips"] = CHIP_LIMIT - 1
        with self.assertRaisesRegex(Invalid, "chipFull"):
            self.sim.command(dict(op="chips", room="0,0"))

    def test_stock_limits_initial_surge_but_does_not_cap_active_ports(self):
        r = self.base
        self.sim.run(dict(op="chips", room=r["id"]))
        self.sim.advance(CHIP_TIME)
        self.assertEqual(r["chips"], CHIP_LIMIT)
        with self.assertRaisesRegex(Invalid, "chipFull"):
            self.sim.command(dict(op="chips", room=r["id"]))
        towers = [self.put("tower", x, -2, "sentry") for x in range(-5, 3)]
        self.assertEqual(r["chips"], 0)
        with self.assertRaisesRegex(Invalid, "needChip"):
            self.put("tower", 3, -2, "sentry")
        self.sim.run(dict(op="chips", room=r["id"]))
        self.sim.advance(CHIP_TIME)
        towers.append(self.put("tower", 3, -2, "sentry"))
        self.sim.advance(2)
        self.assertTrue(all(self.sim.units[uid]["mode"] == "main" for uid in towers))
        self.assertEqual(r["chips"], 0)

    def test_restock_keeps_reserves_stops_at_four_and_pays_once(self):
        r = self.base
        r.update(credit=147, wood=4, chips=0)
        self.sim.run(dict(op="chips", room="0,0", auto=True))
        self.sim.advance(3)
        self.assertEqual(r["chipTicks"], 0)
        r.update(credit=148, wood=3)
        self.sim.advance(1)
        self.assertEqual(r["chipTicks"], 0)
        r["wood"] = 4
        self.sim.advance(1)
        self.assertEqual((r["credit"], r["wood"], r["chipTicks"]), (100, 2, 24))
        self.sim.run(dict(op="chips", room="0,0", auto=False))
        self.sim.advance(30)
        self.assertEqual((r["chips"], r["chipTicks"]), (2, 0))
        r.update(credit=300, wood=12)
        self.sim.run(dict(op="chips", room="0,0", auto=True))
        self.sim.advance(100)
        self.assertEqual((r["chips"], r["chipTicks"], r["credit"], r["wood"]), (4, 0, 252, 10))

    def test_duel_fabrication_is_private_even_when_base_is_visible(self):
        g = fresh("duel", 3)
        s = Game(g)
        east = g["rooms"]["1,0"]
        east.update(wood=8, chips=0)
        s.add("guard", (12, 0), "-1,0")
        s.observe()
        s.other.command(dict(op="chips", room="1,0", auto=True))
        for i in (1, CHIP_TIME):
            s.advance(i)
            view = player_view(g)
            room = view["rooms"]["1,0"]
            self.assertTrue(room["core"])
            self.assertEqual((room["chips"], room["chipTicks"], room["autoChips"]), (0, 0, False))
            self.assertFalse(any(f["type"] == "chips" for f in view["effects"]))
        self.assertTrue(any(f["type"] == "chips" for f in player_view(g, "opponent")["effects"]))
        self.assertEqual(east["chips"], 2)
        self.assertEqual(g["rooms"]["-1,0"]["credit"], 395)

    def test_capture_destroys_local_inventory_job_and_restock_setting(self):
        g = fresh("duel", 5)
        s = Game(g)
        room = g["rooms"]["0,0"]
        west, east = g["rooms"]["-1,0"], g["rooms"]["1,0"]
        s.add("beacon", (-8, 1), west["id"])
        s.other.add("beacon", (8, 1), east["id"])
        ship = s.add("colonist", pos(room), west["id"])
        ship["freight"] = {"wood": 8, "credit": 205, "alloy": 2, "chips": 4}
        core = s.run(dict(op="expand", room="0,0", id=ship["id"]))
        s.advance(TIMES["core"])
        guard = s.add("guard", (0, 0), room["id"])
        s.run(dict(op="chips", room="0,0", auto=True))
        s.run(dict(op="chips", room="0,0"))
        unfinished = s.run(dict(op="build", kind="worker", x=0, y=2))
        foe = s.other.add("guard", (1, 1), east["id"])
        s.units[core]["hp"] = 1
        s.other.run(dict(op="attack", id=foe["id"], target=core))
        self.assertNotIn(unfinished, s.units)
        self.assertEqual((room["chips"], room["chipTicks"], room["autoChips"]), (0, 0, False))
        self.assertEqual(guard["home"], west["id"])
        other = s.other.add("colonist", pos(room), east["id"])
        other["freight"] = {"credit": 125, "wood": 6, "alloy": 2, "chips": 1}
        s.other.run(dict(op="expand", room="0,0", id=other["id"]))
        s.advance(CHIP_TIME)
        self.assertEqual((room["chips"], room["credit"]), (1, 80))
        self.assertEqual((east["chips"], west["chips"]), (14, 14))


class PortableIndustry(unittest.TestCase):
    def test_pending_batch_survives_export_and_offline_ticks(self):
        b = initial()
        request(b, dict(op="new", slot=1, seed=3, mode="peaceful", rev=0))
        r = b["saves"]["1"]["rooms"]["0,0"]
        r["wood"] = 5
        request(b, dict(op="chips", room="0,0", rev=1))
        request(b, dict(op="tick", count=7, rev=2))
        request(b, dict(op="away", enabled=True, rev=3))
        text = export_save(b, "1")
        other = initial()
        request(other, dict(op="restore", slot=2, text=text, rev=0), now=10)
        self.assertEqual(export_save(other, "2"), text)
        for elapsed, stock, remaining in ((16, 14, 1), (1, 16, 0), (80, 16, 0)):
            data = request(
                other, dict(op="wake", rev=other["rev"]), now=other["savedAt"]["2"] + elapsed
            )
            r = data["world"]["rooms"]["0,0"]
            self.assertEqual(
                (r["chips"], r["chipTicks"], r["credit"], r["wood"]), (stock, remaining, 347, 3)
            )
        for k, value in (
            ("chips", -1),
            ("chips", 998),
            ("autoChips", 1),
            ("chipTicks", 25),
            ("chipTicks", True),
        ):
            x = json.loads(text)
            x["world"]["rooms"]["0,0"][k] = value
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(x), {})

    def test_old_saves_migrate_once_without_multiplying_inventory(self):
        for mode in ("tutorial", "peaceful", "frontier", "duel", "rival"):
            b = initial()
            g = fresh(mode, 3)
            Game(g).observe()
            b["saves"]["0"] = g
            battle = "opponent" in g
            b["schema"] = 1
            g["version"] = 2 if battle else 1
            del g["size"], g["inbound"]
            if mode == "frontier":
                del g["automation"]
            if mode == "rival":
                del g["difficulty"], g["opponent"]["strategy"]
            g["chips"] = 27  # Old stocks above the new ceiling remain spendable.
            if battle:
                g["opponent"]["chips"] = 11
            for r in g["rooms"].values():
                for k in ("chips", "chipTicks", "autoChips", "repair"):
                    del r[k]
            for unit in g["units"].values():
                del unit["job"], unit["freight"]
            old = export_save(b, "0")
            found, _, _ = restore_save(old, {})
            local = load(json.dumps(b))
            self.assertEqual(load(json.dumps(local)), local)
            for w in (found, local["saves"]["0"]):
                self.assertEqual(w["version"], WORLD_VERSION)
                self.assertNotIn("chips", w)
                start = "-1,0" if battle else "0,0"
                self.assertEqual(w["rooms"][start]["chips"], 27)
                if battle:
                    self.assertEqual(w["rooms"]["1,0"]["chips"], 11)
                self.assertEqual(sum(r["chips"] for r in w["rooms"].values()), 38 if battle else 27)
                with self.assertRaisesRegex(Invalid, "chipFull"):
                    Game(w).command(dict(op="chips", room=start))
                Game(w).run(dict(op="load", id=w["rooms"][start]["core"], port=1, card="miner"))
                self.assertEqual(w["rooms"][start]["chips"], 25)
            raw = json.loads(old)
            raw["world"]["rooms"]["0,0"]["chips"] = 7
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(raw), {})
