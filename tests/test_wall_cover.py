"""Resolve shots against the actual wall, including deliberate assaults and decisions by the AI."""

import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, player_view
from ordiva.world import BLUEPRINTS, PRICES, TIMES, fresh, pos


class WallCover(unittest.TestCase):
    def setUp(self):
        self.book = initial()
        self.g = self.book["saves"]["0"] = fresh("duel", 5)
        self.west = Game(self.g)
        self.east = self.west.other
        # Bring the opposing network into A2 without giving it room authority.
        for x in (8, 1, -6):
            self.east.add("beacon", (x, 0), "1,0")
        self.tower = self.west.add("tower", (-13, 0), "-1,0")
        self.wall = self.west.add("wall", (-12, 0), "-1,0")
        self.guard = self.east.add("guard", (-10, 0), "1,0", "patrol")
        self.west.observe()

    def fire(self, target):
        self.east.command(dict(op="attack", id=self.guard["id"], target=target["id"]))

    def test_direct_and_return_fire_charge_once_and_show_the_real_hit(self):
        self.fire(self.tower)
        self.assertEqual((self.tower["hp"], self.wall["hp"], self.guard["fuel"]), (95, 103, 46))
        self.assertEqual(self.g["opponent"]["stats"]["spent"], 2)
        for side, effect in (("me", "hit"), ("opponent", "shot")):
            self.assertEqual(
                player_view(self.g, side)["effects"],
                [dict(type=effect, p=pos(self.guard), to=pos(self.wall), n=12)],
            )
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "busy"):
            self.fire(self.tower)
        self.assertEqual(self.g, before)
        with self.assertRaisesRegex(Invalid, "friendly"):
            self.west.attack(self.tower, self.wall)
        self.assertEqual(self.g, before)
        home = self.west.room("-1,0")
        credits = home["credit"]
        self.west.run(dict(op="attack", id=self.tower["id"], target=self.guard["id"]))
        self.assertEqual(self.guard["hp"], 59)
        self.assertEqual(self.wall["hp"], 103)
        self.assertEqual(credits - home["credit"], PRICES["shot"]["credit"])

    def test_order_breaks_nearest_wall_first_without_overkill_leaking_across_reload(self):
        outer = self.west.add("wall", (-11, 0), "-1,0")
        outer["hp"] = self.wall["hp"] = 1
        self.east.run(dict(op="order", id=self.guard["id"], action="assault", x=-13, y=0))
        self.west.advance(1)
        self.assertNotIn(outer["id"], self.west.units)
        self.assertNotIn(pos(outer), self.west.blocks)
        self.assertEqual((self.wall["hp"], self.tower["hp"]), (1, 95))
        self.assertEqual(self.g["opponent"]["stats"]["kills"], 1)
        for team in (self.g, self.g["opponent"]):
            self.assertEqual(team["log"][0]["n"], "wall")
        restored, _, _ = restore_save(export_save(self.book, "0"), {})
        s = Game(restored)
        s.advance(2)
        self.assertNotIn(self.wall["id"], s.units)
        self.assertEqual(s.units[self.tower["id"]]["hp"], 95)
        s.advance(2)
        self.assertEqual(s.units[self.tower["id"]]["hp"], 83)
        self.assertEqual(s.units[self.guard["id"]]["fuel"], 42)
        self.assertEqual(restored["opponent"]["stats"]["kills"], 2)

    def test_guard_escort_cannot_prioritize_a_tower_through_a_wall(self):
        # Aim beyond the tower so the card, not the explicit tile, chooses the target.
        self.east.run(dict(op="order", id=self.guard["id"], action="assault", x=-14, y=0))
        self.west.advance(1)
        self.assertTrue(self.guard["trace"])
        self.assertEqual((self.wall["hp"], self.tower["hp"]), (103, 95))

    def test_invalid_shot_at_original_target_never_retargets_to_an_easier_wall(self):
        core = self.west.units[self.west.room("-1,0")["core"]]
        for target, error in ((core, "tooFar"), (self.guard, "friendly")):
            before = deepcopy(self.g)
            with self.assertRaisesRegex(Invalid, error):
                self.fire(target)
            self.assertEqual(self.g, before)
        self.guard["fuel"] = 1
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "reserve"):
            self.fire(self.tower)
        self.assertEqual(self.g, before)

    def test_site_does_not_shield_until_complete(self):
        self.west.remove(self.wall)
        self.west.room("-1,0")["wood"] = 1
        uid = self.west.run(dict(op="build", kind="wall", x=-12, y=0))
        self.fire(self.tower)
        self.assertEqual(self.tower["hp"], 83)
        self.east.run(dict(op="mode", id=self.guard["id"], mode="static"))
        self.west.advance(TIMES["wall"])
        self.fire(self.tower)
        self.assertEqual((self.west.units[uid]["hp"], self.tower["hp"]), (103, 83))

    def test_offline_wall_still_covers_a_machine_across_a_room_seam(self):
        s = Game(fresh("duel", 5, size=31))
        for x in (22, 14, 6, -2, -10):
            s.other.add("beacon", (x, 0), "1,0")
        relay = s.add("beacon", (-22, 0), "-1,0")
        ship = s.add("freighter", (-18, 0), "-1,0")
        wall = s.add("wall", (-16, 0), "-1,0")
        shooter = s.other.add("guard", (-15, 0), "1,0")
        s.remove(relay)
        self.assertFalse(s.net.live(wall))
        s.other.run(dict(op="attack", id=shooter["id"], target=ship["id"]))
        self.assertEqual((wall["hp"], ship["hp"]), (103, 55))

    def test_flank_and_corner_do_not_create_a_global_target_priority(self):
        # A single corner leaves the diagonal open. A pair seals the gap.
        self.west.remove(self.guard)
        self.guard = self.east.add("guard", (-11, 1), "1,0")
        gun = self.west.add("tower", (-10, 0), "-1,0")
        first = self.west.add("wall", (-11, 0), "-1,0")
        self.fire(gun)
        self.assertEqual((first["hp"], gun["hp"]), (115, 83))
        other = self.west.add("wall", (-10, 1), "-1,0")
        self.west.advance(2)
        self.fire(gun)
        self.assertEqual((first["hp"], other["hp"], gun["hp"]), (103, 115, 83))

    def test_slanted_shot_crosses_both_rows_but_misses_an_off_axis_wall(self):
        self.west.remove(self.guard)
        self.guard = self.east.add("guard", (-11, 1), "1,0")
        self.fire(self.tower)
        self.assertEqual((self.wall["hp"], self.tower["hp"]), (103, 95))
        self.west.remove(self.wall)
        self.west.advance(2)
        flank = self.west.add("wall", (-11, 0), "-1,0")
        self.fire(self.tower)
        self.assertEqual((flank["hp"], self.tower["hp"]), (115, 83))

    def test_real_ai_keeps_its_assault_order_but_hits_a_newly_completed_wall(self):
        g = fresh("rival", 5, difficulty="normal")
        s = Game(g)
        s.observe()
        worker = s.run(dict(op="build", kind="worker", card="logger", x=-15, y=0))
        s.advance(20)
        s.run(dict(op="scrap", id=worker))
        gun = s.units[s.run(dict(op="build", kind="tower", x=-13, y=0))]
        while gun["hp"] == 95 and g["tick"] < 500:
            s.advance(1)
        self.assertEqual(gun["hp"], 83)
        self.assertTrue(any(f["p"] == (-10, 0) and f["to"] == pos(gun) for f in g["effects"]))
        wall = s.units[s.run(dict(op="build", kind="wall", x=-12, y=0))]
        s.advance(TIMES["wall"])
        self.assertIsNone(wall["job"])
        self.assertEqual(gun["hp"], 83)
        self.assertLess(wall["hp"], BLUEPRINTS["wall"]["hp"])


class TowerRange(unittest.TestCase):
    def setUp(self):
        self.s = Game(fresh("duel", 5))
        for x in (8, 1, -6):
            self.s.other.add("beacon", (x, -1), "1,0")
        self.tower = self.s.add("tower", (-13, 0), "-1,0", "sentry")
        self.home = self.s.room("-1,0")

    def test_sentry_sees_six_but_only_fires_within_five(self):
        s = self.s
        credits = self.home["credit"]
        guard = s.other.add("guard", (-7, 0), "1,0")
        self.assertIn(guard, s.decision(self.tower, self.home)[1])
        with self.assertRaisesRegex(Invalid, "tooFar"):
            s.run(dict(op="attack", id=self.tower["id"], target=guard["id"]))
        s.advance(1)
        self.assertEqual((guard["hp"], self.home["credit"], self.tower["cool"]), (75, credits, 0))
        s.remove(guard)
        guard = s.other.add("guard", (-8, 0), "1,0")
        s.advance(1)
        self.assertEqual((guard["hp"], credits - self.home["credit"]), (59, 2))
        s.advance(1)
        self.assertEqual((guard["hp"], credits - self.home["credit"]), (59, 2))
        s.advance(1)
        self.assertEqual((guard["hp"], credits - self.home["credit"]), (43, 4))

    def test_five_tile_shot_passes_own_wall_but_stops_at_opposing_wall(self):
        s = self.s
        friendly = s.add("wall", (-12, 0), "-1,0")
        enemy = s.other.add("wall", (-10, 0), "1,0")
        guard = s.other.add("guard", (-8, 0), "1,0")
        s.run(dict(op="attack", id=self.tower["id"], target=guard["id"]))
        self.assertEqual((friendly["hp"], enemy["hp"], guard["hp"]), (115, 99, 75))
        self.assertEqual(s.g["effects"][-1]["to"], pos(enemy))

    def test_ranger_still_needs_to_close_to_three(self):
        s = self.s
        guard = s.other.add("guard", (-9, 0), "1,0")
        with self.assertRaisesRegex(Invalid, "tooFar"):
            s.other.run(dict(op="attack", id=guard["id"], target=self.tower["id"]))
        s.other.run(dict(op="order", id=guard["id"], action="assault", x=-13, y=0))
        s.advance(1)
        self.assertEqual((pos(guard), self.tower["hp"]), ((-10, 0), 95))
        s.advance(1)
        self.assertEqual(self.tower["hp"], 83)
