"""Real freighters, cards, interrupted transfers and opponent authority."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import FEE, Invalid, parse
from ordiva.game import Game
from ordiva.production import weight
from ordiva.session import initial
from ordiva.world import CHIP_LIMIT, FULL, HOLD, STOCK_LIMIT, TIMES, fresh, pos


def freight(**changes):
    plan = dict(source="0,0", destination="1,0", resource="wood", amount=10, reserve=3)
    plan.update(changes)
    return dict(
        name="Delivery", target="freighter", rules=[dict(when="always", n=0, do="haul", route=plan)]
    )


class Freight(unittest.TestCase):
    def setUp(self):
        self.b = initial()
        self.g = self.b["saves"]["0"] = fresh("peaceful", 3)
        self.s = Game(self.g)
        self.src = self.s.room("0,0")
        self.dst = self.g["rooms"]["1,0"]
        self.dst.update(core=self.s.add("core", pos(self.dst), "1,0")["id"], credit=600)
        self.src.update(credit=1800, wood=31)
        self.relay = self.s.add("beacon", (5, 0), "0,0")
        self.forge = self.s.run(dict(op="build", kind="forge", x=0, y=-1))
        self.s.advance(TIMES["forge"])
        uid = self.s.run(dict(op="build", kind="freighter", x=1, y=0))
        self.s.advance(TIMES["freighter"])
        self.u = self.s.units[uid]

    def install(self, **kw):
        card = freight(**kw)
        key = self.s.run(dict(op="register", text=json.dumps(card)))
        self.b["cards"][key] = card
        self.s.run(dict(op="load", id=self.u["id"], port=0, card=key))
        return key

    def test_round_trips_lose_no_stock_and_keep_running_without_factory(self):
        chips = self.src["chips"]
        self.install()
        self.s.run(dict(op="scrap", id=self.forge))
        self.s.advance(1)
        self.assertEqual((self.u["freight"], self.src["wood"]), ({"wood": 10}, 17))
        self.assertFalse(self.dst["wood"])
        self.s.advance(108)
        self.assertEqual((self.src["wood"], self.dst["wood"]), (3, 24))
        self.assertEqual(self.u["status"], "noLoad")
        self.assertEqual(self.src["chips"], chips - FEE)
        self.assertEqual(self.u["mode"], "main")
        self.src["wood"] += 4
        self.s.advance(20)
        self.assertEqual((self.src["wood"], self.dst["wood"]), (3, 28))
        self.assertEqual(self.src["chips"], chips - FEE)

    def test_break_reconnect_restore_and_selective_unload(self):
        self.u["freight"] = {"alloy": 22}
        self.install()
        self.s.advance(8)
        self.assertEqual(weight(self.u["freight"]), HOLD)
        self.assertEqual(self.u["freight"], dict(alloy=22, wood=4))
        self.s.remove(self.relay)
        point, fuel = pos(self.u), self.u["fuel"]
        self.s.advance(10)
        self.assertEqual((pos(self.u), self.u["fuel"], self.u["status"]), (point, fuel, "offline"))
        raw = export_save(self.b, "0")
        g, _, _ = restore_save(raw, {})
        other = Game(g)
        for s in (self.s, other):
            s.add("beacon", (5, 0), "0,0")
            s.advance(12)
            self.assertEqual(s.room("1,0")["wood"], 4)
            self.assertEqual(s.units[self.u["id"]]["freight"], {"alloy": 22})
        self.assertEqual(self.src, other.room("0,0"))
        self.assertEqual(self.dst, other.room("1,0"))

    def test_destination_fills_while_en_route_then_frees_space(self):
        self.install()
        self.dst["wood"] = STOCK_LIMIT
        before = self.src.copy()
        self.s.advance(4)
        self.assertEqual(self.src, before)
        self.assertFalse(self.u["freight"])
        self.dst["wood"] -= 10
        self.s.advance(1)
        self.dst["wood"] += 8
        self.s.advance(26)
        self.assertEqual((self.dst["wood"], self.u["freight"]), (STOCK_LIMIT, {"wood": 8}))
        self.dst["wood"] -= 8
        self.s.advance(1)
        self.assertEqual(self.dst["wood"], STOCK_LIMIT)
        self.assertFalse(self.u["freight"])

    def test_credit_is_cargo_not_fuel(self):
        self.install(resource="credit", amount=80, reserve=100)
        self.u["fuel"] = 0
        self.src["credit"] = 200
        self.s.advance(1)
        self.assertEqual((self.u["fuel"], self.u["freight"]), (FULL, {}))
        self.s.advance(1)
        self.assertEqual((self.src["credit"], self.u["freight"]), (100, {"credit": 52}))
        self.s.advance(19)
        self.assertEqual(self.dst["credit"], 652)
        self.assertLess(self.u["fuel"], FULL)
        self.assertEqual(self.src["credit"], 100)

    def test_chip_capacity_reserves_in_progress_fabrication(self):
        self.install(resource="chips", amount=6, reserve=4)
        self.dst.update(chips=CHIP_LIMIT - 2, chipTicks=20)
        self.s.advance(1)
        self.assertEqual(self.u["freight"], {})
        self.dst["chips"] -= 2
        self.s.advance(1)
        self.assertEqual(self.u["freight"], {"chips": 2})
        self.s.advance(20)
        self.assertEqual(self.dst["chips"], CHIP_LIMIT)
        self.assertEqual(self.src["chips"], 10)

    def test_missing_base_is_not_an_order_or_a_delivery(self):
        key = self.install()
        self.s.advance(4)
        self.s.remove(self.s.units[self.dst["core"]])
        self.s.advance(12)
        self.assertEqual(self.u["status"], "missingDepot")
        self.assertEqual(self.u["freight"], {"wood": 10})
        next_ship = self.s.add("freighter", (0, 0), "0,0")
        out = self.s.run(dict(op="batch", kind="freighter", card=key, ids=[next_ship["id"]]))
        self.assertEqual(out, dict(applied=0, skipped=dict(missingDepot=1)))
        restored, _, _ = restore_save(export_save(self.b, "0"), {})
        s = Game(restored)
        s.advance(1)
        self.assertEqual(s.units[self.u["id"]]["status"], "missingDepot")
        r = restored["rooms"]["1,0"]
        r.update(core=s.add("core", pos(r), "1,0")["id"])
        s.advance(19)
        self.assertEqual(r["wood"], 10)

    def test_enemy_cannot_be_a_depot_even_after_control_changes(self):
        g = fresh("duel", 5)
        s = Game(g)
        with self.assertRaisesRegex(Invalid, "missingDepot"):
            s.command(dict(op="register", card=freight(source="-1,0")))
        home = s.room("-1,0")
        depot = g["rooms"]["0,0"]
        depot.update(core=s.add("core", pos(depot), "0,0")["id"])
        u = s.add("freighter", (-13, 0), "-1,0")
        key = s.run(dict(op="register", card=freight(source="-1,0", destination="0,0")))
        s.run(dict(op="load", id=u["id"], card=key, port=0))
        home.update(wood=20)
        s.advance(1)
        self.assertEqual(u["freight"], {"wood": 10})
        s.remove(s.units[depot["core"]])
        depot.update(core=s.other.add("core", pos(depot), "0,0")["id"])
        s.advance(20)
        self.assertEqual(
            (u["status"], u["freight"], depot["wood"]), ("missingDepot", {"wood": 10}, 0)
        )

    def test_standby_and_manual_orders_override_route(self):
        self.install()
        self.s.run(dict(op="mode", id=self.u["id"], mode="static"))
        self.s.advance(1)
        self.assertFalse(self.u["freight"])
        self.s.run(dict(op="mode", id=self.u["id"], mode="main"))
        self.s.advance(1)
        self.s.run(dict(op="order", id=self.u["id"], action="move", x=2, y=0))
        self.s.advance(19)
        self.assertEqual((pos(self.u), self.u["mode"], self.dst["wood"]), ((2, 0), "static", 0))
        self.s.run(dict(op="mode", id=self.u["id"], mode="main"))
        self.s.advance(19)
        self.assertEqual(self.dst["wood"], 10)
        with self.assertRaisesRegex(Invalid, "survey"):
            self.s.run(dict(op="expand", room="-1,0", id=self.u["id"]))

    def test_validation_and_restore_do_not_grant_extra_capabilities(self):
        for change in (
            dict(source="C2"),
            dict(destination="0,0"),
            dict(source=[]),
            dict(amount=True),
            dict(amount=0),
            dict(resource="chips", amount=17),
            dict(resource="ore"),
            dict(amount=49),
            dict(reserve=-1),
            dict(reserve=1000),
            dict(commission=True),
            dict(source="1,1", destination="2,0"),
        ):
            with self.subTest(change=change), self.assertRaises(Invalid):
                parse(json.dumps(freight(**change)))
        for op in ("expand", "train", "make", "mine", "attack", "smelt"):
            c = freight()
            c["rules"][0] = dict(when="always", n=0, do=op)
            with self.assertRaises(Invalid):
                parse(json.dumps(c))
        for target in ("colonist", "forge", "guard", "barracks"):
            with self.assertRaises(Invalid):
                parse(json.dumps(dict(freight(), target=target)))
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "missingDepot"):
            self.s.command(dict(op="register", card=freight(destination="0,1")))
        self.assertEqual(before, self.g)
        key = self.install()
        raw = json.loads(export_save(self.b, "0"))
        raw["cards"][key]["rules"][0]["route"]["amount"] = 9999
        with self.assertRaisesRegex(Invalid, "badSave"):
            restore_save(json.dumps(raw), {})
