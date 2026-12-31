"""Orders must commission, pay, pause and resume through the same public operations."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.production import weight
from ordiva.session import initial, player_view
from ordiva.world import HOLD, LOADS, REPAIR_TIME, TIMES, fresh, pos


class Industry(unittest.TestCase):
    def setUp(self):
        self.book = initial()
        self.g = self.book["saves"]["0"] = fresh("peaceful", 3)
        self.s = Game(self.g)
        self.base = self.g["rooms"]["0,0"]
        self.base.update(wood=100, alloy=40, credit=2400)
        self.s.observe()

    def build(self, kind, x, y, **extra):
        return self.s.run(dict(op="build", kind=kind, x=x, y=y, **extra))

    def reload(self):
        self.g, _, _ = restore_save(export_save(self.book, "0"), {})
        self.book["saves"]["0"] = self.g
        self.s = Game(self.g)
        self.base = self.g["rooms"]["0,0"]

    def test_commissioning_and_paid_orders(self):
        for kind in ("worker", "tower", "wall", "beacon", "forge", "colonist", "barracks"):
            self.setUp()
            uid = self.build(kind, 1, 0)
            s = self.s
            before = self.base["credit"]
            self.assertLess(before, 2400)
            self.assertNotIn(uid, s.net.links)
            with self.assertRaisesRegex(Invalid, "occupied"):
                self.build("wall", 1, 0)
            for op in ("order", "smelt", "scrap", "mode", "supply", "load", "attack"):
                with self.assertRaisesRegex(Invalid, "building"):
                    s.command(dict(op=op, id=uid))
            s.advance(TIMES[kind] - 1)
            self.assertEqual(s.units[uid]["job"]["left"], 1)
            self.assertNotIn(uid, s.net.links)
            self.assertEqual(self.g["log"], [])
            s.advance(1)
            self.assertIsNone(s.units[uid]["job"])
            self.assertEqual(uid in s.net.links, kind == "beacon")
            self.assertEqual(self.base["credit"], before)
            self.assertEqual(self.g["log"][0]["n"], kind)

    def test_producer_and_destruction(self):
        for unit, building, error in (
            ("guard", "barracks", "needBarracks"),
            ("freighter", "forge", "needForge"),
        ):
            self.setUp()
            with self.assertRaisesRegex(Invalid, error):
                self.build(unit, 2, 0)
            uid = self.build(building, 1, 0)
            with self.assertRaisesRegex(Invalid, error):
                self.build(unit, 2, 0)
            self.s.advance(TIMES[building])
            with self.assertRaisesRegex(Invalid, error):
                self.build(unit, -5, 0)
            with self.assertRaisesRegex(Invalid, error):
                self.build(unit, 2, 0, producer="1")
            a = self.build(unit, 2, 0)
            with self.assertRaisesRegex(Invalid, "producerBusy"):
                self.build(unit, 3, 0)
            self.s.advance(TIMES[unit])
            b = self.build(unit, 3, 0)
            self.s.run(dict(op="scrap", id=uid))
            self.assertIn(a, self.s.units)
            self.assertNotIn(b, self.s.units)
            self.assertNotIn((3, 0), self.s.blocks)

    def test_assembly_and_repairs_freeze_across_save_then_finish_once(self):
        relay = self.build("beacon", 5, 0)
        self.s.advance(TIMES["beacon"])
        unit = self.s.add("guard", (8, 0), "0,0")
        unit.update(hp=24)
        self.s.run(dict(op="repair", id=unit["id"]))
        with self.assertRaisesRegex(Invalid, "repairBusy"):
            self.s.command(dict(op="repair", id=unit["id"]))
        task = self.build("tower", 7, -2, card="sentry")
        self.s.advance(1)
        self.s.remove(self.s.units[relay])
        stock = self.base["credit"], self.base["chips"]
        self.s.advance(15)
        self.reload()
        self.assertFalse(player_view(self.g)["units"][task]["online"])
        self.s.advance(18)
        self.assertEqual(self.s.units[task]["job"]["left"], TIMES["tower"] - 1)
        self.assertEqual(self.base["repair"]["left"], REPAIR_TIME - 1)
        self.assertEqual(self.s.units[unit["id"]]["hp"], 24)
        self.assertEqual((self.base["credit"], self.base["chips"]), stock)
        self.s.add("beacon", (5, 0), "0,0")
        self.s.advance(REPAIR_TIME - 1)
        self.assertIsNone(self.base["repair"])
        self.assertEqual(self.s.units[unit["id"]]["hp"], 48)
        self.assertIsNone(self.s.units[task]["job"])
        self.assertEqual((self.base["credit"], self.base["chips"]), stock)

    def test_one_automatic_repair_per_base_bounded_over_time(self):
        self.s.run(dict(op="load", id="1", card="care", port=0))
        wall = self.s.add("wall", (0, 0), "0,0")
        wall["hp"] = 1
        self.s.advance(REPAIR_TIME)
        self.assertEqual(wall["hp"], 1)
        self.s.advance(1)
        self.assertEqual(wall["hp"], 25)
        self.s.advance(REPAIR_TIME)
        self.assertEqual(wall["hp"], 49)
        self.s.remove(wall)
        self.assertIsNone(self.base["repair"])

    def test_presets_are_capped_and_allow_partial_load_and_unload(self):
        self.assertTrue(all(weight(load) == HOLD for load in LOADS.values()))
        ship = self.build("colonist", 1, 0)
        self.s.advance(TIMES["colonist"])
        self.base.update(wood=3, alloy=0, chips=0)

        def load(preset):
            return self.s.run(dict(op="loadCargo", room="0,0", id=ship, preset=preset))

        with self.assertRaisesRegex(Invalid, "badLoad"):
            load({"credit": 9999})
        self.assertEqual(load("half"), {"credit": 192, "wood": 3})
        self.assertEqual(load("funds"), {"credit": 168})
        self.assertEqual(weight(self.s.units[ship]["freight"]), HOLD)
        self.reload()
        with self.assertRaisesRegex(Invalid, "noLoad"):
            load("kits")
        self.base["credit"] = 9995
        moved = self.s.run(dict(op="unload", room="0,0", id=ship))
        self.assertEqual(moved, {"credit": 4, "wood": 3})
        self.assertEqual(self.s.units[ship]["freight"], {"credit": 356})

    def test_cannot_forge_jobs_or_freight_in_a_backup(self):
        uid = self.build("barracks", 1, 0)
        raw = json.loads(export_save(self.book, "0"))
        for key, value in (
            ("freight", {"chips": 1}),
            ("job", {"kind": "core", "producer": uid, "left": 2}),
            ("job", {"kind": "barracks", "producer": "1", "left": 0}),
            ("job", {"kind": "barracks", "producer": uid, "left": 2}),
        ):
            data = deepcopy(raw)
            data["world"]["units"][uid][key] = value
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(data), {})

    def test_mid_repair_charter_resumes_and_survivors_can_use_a_living_base(self):
        self.build("beacon", 7, 1)
        uid = self.build("colonist", 1, 0)
        self.s.advance(TIMES["colonist"])
        self.s.run(dict(op="loadCargo", id=uid, room="0,0", preset="third"))
        self.s.run(dict(op="order", id=uid, action="move", x=15, y=1))
        self.s.advance(28)
        enemy = self.s.add("raider", (15, 0), "0,0", side="wild")
        self.s.attack(enemy, self.s.units[uid])
        self.s.run(dict(op="repair", id=uid))
        self.s.run(dict(op="expand", id=uid, room="1,0"))
        paid = self.base["credit"]
        self.reload()
        self.s.remove(self.s.units[enemy["id"]])
        self.s.advance(TIMES["core"])
        colony = self.s.units[uid]
        self.assertEqual((colony["kind"], colony["hp"]), ("core", 180))
        self.assertIsNone(self.base["repair"])
        self.assertEqual(self.base["credit"], paid)
        worker = self.build("worker", 14, 0)
        self.s.advance(TIMES["worker"])
        enemy = self.s.add("raider", (15, 0), "0,0", side="wild")
        colony["hp"] = 1
        self.s.attack(enemy, colony)
        self.assertIsNone(self.g["rooms"]["1,0"]["core"])
        self.reload()
        survivor = self.s.units[worker]
        self.assertEqual(survivor["home"], "0,0")
        self.assertTrue(self.s.net.live(survivor))
        self.s.run(dict(op="order", action="move", id=worker, x=13, y=0))
        self.s.advance(1)
        self.assertEqual(pos(survivor), (13, 0))

    def test_legacy_survivor_keeps_inventory_after_outpost_falls(self):
        worker = self.s.add("worker", (1, 0), "1,0", "miner")
        worker.update(cargo=64, material="credit", fuel=11)
        raw = json.loads(export_save(self.book, "0"))
        old = raw["world"]
        raw["version"] = old["version"] = 3
        del old["size"], old["inbound"]
        for room in old["rooms"].values():
            del room["repair"]
        for u in old["units"].values():
            del u["job"], u["freight"]
        restored, _, _ = restore_save(json.dumps(raw), {})
        u = restored["units"][worker["id"]]
        self.assertEqual((u["home"], u["fuel"], u["cargo"]), ("0,0", 11, 64))
        self.assertEqual(u["order"], {"action": "home"})

    def test_foundation_consumes_only_manifest_and_can_start_a_worker(self):
        self.g = self.book["saves"]["0"] = fresh("peaceful", 20)
        self.s = Game(self.g)
        self.s.observe()
        home = self.g["rooms"]["0,0"]
        home.update(credit=900, wood=12, alloy=5, chips=0)
        relay = self.build("beacon", 7, 0)
        ship = self.build("colonist", 2, 0)
        self.s.advance(TIMES["colonist"])
        self.s.run(dict(op="loadCargo", id=ship, preset="third", room="0,0"))
        self.s.run(dict(op="order", id=ship, action="move", x=14, y=1))
        self.s.advance(24)
        self.assertEqual(pos(self.s.units[ship]), (14, 1))
        self.s.run(dict(op="expand", id=ship, room="1,0"))
        self.s.advance(2)
        self.s.remove(self.s.units[relay])
        self.reload()
        self.s.advance(12)
        colony = self.g["rooms"]["1,0"]
        self.assertFalse(colony["core"])
        self.s.add("beacon", (7, 0), "0,0")
        self.s.advance(TIMES["core"] - 2)
        self.assertEqual(colony["core"], ship)
        self.assertEqual(self.s.units[ship]["kind"], "core")
        self.assertEqual([colony[k] for k in ("credit", "wood", "alloy", "chips")], [83, 0, 0, 0])
        self.s.remove(self.s.at[7, 0])
        worker = self.build("worker", 13, 1)
        self.s.advance(TIMES["worker"])
        self.assertTrue(self.s.net.live(self.s.units[worker]))
        self.assertEqual(colony["credit"], 15)
        self.reload()
