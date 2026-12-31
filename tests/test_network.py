"""Power must be enforced even for direct requests and row evaluation."""

import unittest
from copy import deepcopy

from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.network import loss
from ordiva.session import player_view
from ordiva.world import fresh, pos, sight


class NetworkRules(unittest.TestCase):
    def setUp(self):
        self.g = fresh("peaceful", 3)
        self.s = Game(self.g)
        self.base = self.g["rooms"]["0,0"]
        self.base.update(wood=60, alloy=20, credit=2000)
        self.a = self.s.add("beacon", (5, 0), "0,0")
        self.b = self.s.add("beacon", (5, 6), "0,0")
        self.unit = self.s.add("worker", (7, 7), "0,0", "miner")
        self.unit.update(fuel=8, hp=12)
        self.s.observe()

    def test_two_hops_pay_for_real_amount_and_lose_just_the_fee(self):
        s = self.s
        self.assertEqual(s.net.links[self.b["id"]]["parent"], self.a["id"])
        self.assertEqual(s.net.hops(pos(self.unit)), 2)
        self.assertEqual(s.run(dict(op="supply", id=self.unit["id"])), 40)
        self.assertEqual(
            (self.unit["fuel"], self.base["credit"], self.g["stats"]["spent"]), (48, 1956, 4)
        )
        self.base["credit"] = 11
        self.unit["fuel"] = 0
        self.assertEqual(s.run(dict(op="supply", id=self.unit["id"])), 10)
        self.assertEqual((self.base["credit"], self.g["stats"]["spent"]), (0, 5))
        self.assertEqual([loss({"wood": 2, "credit": 24}, h) for h in range(4)], [0, 2, 4, 6])

    def test_disconnected_but_visible_does_not_authorize_manual_or_card_actions(self):
        s = self.s
        forge = s.add("forge", (7, 6), "0,0", "foundry")
        tower = s.add("tower", (6, 6), "0,0", "sentry")
        wild = s.add("raider", (6, 7), "0,0", side="wild")
        s.remove(self.a)
        self.assertIn(pos(self.unit), sight(self.g, "me"))
        self.assertFalse(player_view(self.g)["units"][self.b["id"]]["online"])
        for cmd in [
            dict(op="load", id=self.unit["id"], card="logger", port=0),
            dict(op="supply", id=self.unit["id"]),
            dict(op="order", id=self.unit["id"], action="home"),
            dict(op="mode", id=self.unit["id"], mode="static"),
            dict(op="repair", id=self.unit["id"]),
            dict(op="scrap", id=self.b["id"]),
            dict(op="build", kind="wall", x=6, y=5),
            dict(op="smelt", id=forge["id"]),
            dict(op="attack", id=tower["id"], target=wild["id"]),
        ]:
            old = deepcopy(self.g)
            with self.assertRaisesRegex(Invalid, "offline"):
                s.command(cmd)
            self.assertEqual(old, self.g)
        with self.assertRaisesRegex(Invalid, "offline"):
            s.attack(tower, wild)
        self.base["alloy"] = 0
        s.advance(1)
        self.assertEqual((self.base["alloy"], wild["hp"], tower["status"]), (0, 30, "offline"))
        s.add("beacon", (5, 0), "0,0")
        s.advance(1)
        self.assertEqual((self.base["alloy"], wild["hp"]), (1, 14))

    def test_redundant_link_survives_but_an_isolated_cycle_does_not(self):
        c = self.s.add("beacon", (0, 6), "0,0")
        self.s.add("beacon", (6, 6), "0,0")
        self.s.remove(self.a)
        self.assertEqual(self.s.net.links[self.b["id"]]["parent"], c["id"])
        self.s.remove(c)
        self.assertFalse(self.s.net.live(self.unit))

    def test_fixed_workshop_uses_its_actual_relay_even_inside_another_base_radius(self):
        g = fresh("peaceful", 2)
        s = Game(g)
        base, other = g["rooms"]["0,0"], g["rooms"]["1,0"]
        base.update(credit=200, chips=4)
        other.update(core=s.add("core", pos(other), other["id"])["id"], credit=300)
        relay = s.add("beacon", (5, 0), base["id"])
        tower = s.add("tower", (7, 1), base["id"])
        enemy = s.add("raider", (8, 0), base["id"], side="wild")
        self.assertEqual(s.net.channel(pos(tower))["home"], other["id"])
        s.run(dict(op="load", id=tower["id"], card="sentry", port=0))
        self.assertEqual((base["credit"], base["chips"]), (196, 2))
        s.run(dict(op="attack", id=tower["id"], target=enemy["id"]))
        self.assertEqual((base["credit"], enemy["hp"]), (193, 14))
        view = player_view(g)
        self.assertEqual(view["units"][tower["id"]]["via"], relay["id"])
        tower["hp"] -= 24
        s.run(dict(op="repair", id=tower["id"]))
        self.assertEqual((base["credit"], other["credit"]), (180, 300))
        self.assertEqual(base["repair"]["id"], tower["id"])
        s.remove(relay)
        self.assertIsNone(player_view(g)["units"][tower["id"]]["via"])
        s.advance(1)
        self.assertEqual(base["repair"]["left"], 6)

    def test_mobiles_use_the_covering_base_without_needing_their_home_link(self):
        g = fresh("peaceful", 2)
        s = Game(g)
        base, other = g["rooms"]["0,0"], g["rooms"]["1,0"]
        base.update(credit=200)
        other.update(core=s.add("core", pos(other), other["id"])["id"], credit=300)
        guard = s.add("guard", (7, 1), base["id"])
        guard.update(fuel=8, hp=45)
        self.assertNotIn((base["id"], pos(guard)), s.net.local)
        self.assertEqual(player_view(g)["units"][guard["id"]]["via"], other["core"])
        s.run(dict(op="supply", id=guard["id"]))
        s.run(dict(op="repair", id=guard["id"]))
        self.assertEqual((base["credit"], other["credit"]), (200, 248))
        self.assertEqual(guard["fuel"], 48)
        s.advance(6)
        self.assertEqual(guard["hp"], 69)

    def test_signal_does_not_grant_room_ownership(self):
        self.assertIn((9, 0), self.s.net.cover)
        with self.assertRaisesRegex(Invalid, "noBase"):
            self.s.command(dict(op="build", kind="wall", x=9, y=0))
        self.assertNotIn("network", self.g)
        self.assertTrue(player_view(self.g)["network"])
