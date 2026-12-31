"""A relay may cross a border. Authority and invoices do not change hands."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.network import delivered
from ordiva.session import initial, player_view
from ordiva.world import BLUEPRINTS, TIMES, fresh, pos


class BeaconBuild(unittest.TestCase):
    def setUp(self):
        self.b = initial()
        self.g = self.b["saves"]["0"] = fresh("peaceful", 3, size=31)
        self.s = Game(self.g)
        self.base = self.s.room("0,0")
        self.base.update(credit=4000, wood=100, alloy=100)
        self.other = self.g["rooms"]["1,0"]

    def relay(self, x, finish=True):
        before = self.base.copy()
        price = delivered(BLUEPRINTS["beacon"], self.s.net.hops((x, -1)))
        uid = self.s.run(dict(op="build", kind="beacon", x=x, y=-1))
        u = self.s.units[uid]
        self.assertEqual((u["home"], u["job"]["producer"]), ("0,0", self.base["core"]))
        self.assertNotIn(uid, self.s.net.links)
        if finish:
            self.s.advance(TIMES["beacon"])
            self.assertIn(uid, self.s.net.links)
        for k in ("credit", "wood", "alloy"):
            self.assertEqual(before[k] - self.base[k], price[k])
        return uid

    def test_foreign_sites_keep_bills_and_pause_across_a_save(self):
        foreign = deepcopy(self.other)
        self.relay(5)
        cut = self.relay(12)
        with self.assertRaisesRegex(Invalid, "offline"):
            self.s.command(dict(op="build", kind="beacon", x=21, y=-1))
        for kind in (
            "wall",
            "tower",
            "forge",
            "barracks",
            "guard",
            "worker",
            "colonist",
            "freighter",
        ):
            with self.assertRaisesRegex(Invalid, "noBase"):
                self.s.command(dict(op="build", kind=kind, x=19, y=-1))
        uid = self.relay(19, False)
        self.s.advance(1)
        self.s.run(dict(op="scrap", id=cut))
        raw = export_save(self.b, "0")
        g, _, _ = restore_save(raw, {})
        s = Game(g)
        s.advance(4)
        self.assertEqual(s.units[uid]["job"]["left"], 3)
        self.assertFalse(player_view(g)["units"][uid]["online"])
        s.run(dict(op="build", x=12, y=-1, kind="beacon"))
        s.advance(TIMES["beacon"] + 3)
        self.assertEqual(s.net.links[uid]["hops"], 3)
        self.assertEqual(g["rooms"]["1,0"], foreign)
        bad = json.loads(raw)
        bad["world"]["units"][uid]["home"] = "1,0"
        with self.assertRaisesRegex(Invalid, "badSave"):
            restore_save(json.dumps(bad), {})

    def test_colonist_founds_the_only_base_and_old_beacon_keeps_its_sponsor(self):
        for x in (5, 12, 19, 25):
            last = self.relay(x)
        self.assertIsNone(self.other["core"])
        ship = self.s.run(dict(op="build", x=1, y=0, kind="colonist"))
        self.s.advance(TIMES["colonist"])
        self.s.run(dict(op="loadCargo", id=ship, room="0,0", preset="third"))
        self.s.run(dict(op="order", id=ship, action="move", x=self.other["x"], y=self.other["y"]))
        self.s.advance(34)
        self.assertEqual(pos(self.s.units[ship]), pos(self.other))
        self.s.run(dict(op="expand", id=ship, room="1,0"))
        self.s.advance(TIMES["core"])
        self.assertEqual(self.other["core"], ship)
        self.assertEqual(self.s.net.links[last]["home"], "0,0")
        self.s.run(dict(op="build", kind="wall", x=31, y=0))
        restored, _, _ = restore_save(export_save(self.b, "0"), {})
        self.assertEqual(Game(restored).net.links[last]["home"], "0,0")

    def test_enemy_land_neither_pays_nor_gets_a_switch(self):
        g = self.b["saves"]["0"] = fresh("duel", 5)
        s = Game(g)
        home = s.room("-1,0")
        home.update(credit=2000, wood=100, alloy=100)
        enemy = deepcopy(g["rooms"]["1,0"])
        for x in (-7, 0):
            s.run(dict(op="build", kind="beacon", x=x, y=0))
            s.advance(TIMES["beacon"])
        for kind, producer, error in (
            ("wall", None, "noBase"),
            ("beacon", enemy["core"], "wrongKind"),
        ):
            with self.assertRaisesRegex(Invalid, error):
                s.command(dict(op="build", kind=kind, producer=producer, x=8, y=0))
        uid = s.run(dict(op="build", kind="beacon", x=8, y=0, room="1,0"))
        s.advance(TIMES["beacon"])
        self.assertEqual(s.net.links[uid]["home"], "-1,0")
        self.assertNotIn(uid, s.other.net.links)
        with self.assertRaisesRegex(Invalid, "denied"):
            s.other.run(dict(op="scrap", id=uid))
        self.assertEqual(g["rooms"]["1,0"], enemy)
        self.assertNotIn("home", player_view(g, "opponent")["units"][uid])
        restore_save(export_save(self.b, "0"), {})

    def test_home_beacon_goal_depends_on_location_not_who_paid(self):
        g = fresh("frontier", 41)
        s = Game(g)
        s.room("0,0").update(credit=1000, wood=30, alloy=9)
        for x in (5, 10):
            uid = s.run(dict(op="build", kind="beacon", x=x, y=0))
            if x == 5:
                home = uid
            s.advance(4)
        destination = g["rooms"]["1,0"]
        destination["core"] = s.add("core", pos(destination), "1,0")["id"]
        g.update(wave=4, nextWave=None)
        s.run(dict(op="scrap", id=home))
        self.assertEqual(g["state"], "playing")
        s.run(dict(op="build", kind="beacon", x=5, y=0))
        s.advance(4)
        self.assertEqual(g["state"], "won")

    def test_large_room_opponent_uses_paid_foreign_relays(self):
        g = fresh("rival", 3, size=31)
        sim = Game(g)
        sim.observe()
        sim.advance(250)
        self.assertTrue(g["rooms"]["0,0"]["core"])
        self.assertTrue(
            any(
                n["home"] == "1,0" and sim.rid(pos(n)) == "0,0" and n["hops"] > 1
                for n in sim.other.net.nodes
            )
        )
