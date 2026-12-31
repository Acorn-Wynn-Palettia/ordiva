"""Approaches come from outside the whole map, or from an actual unseen den."""

import json
import unittest

from ordiva import wildlife
from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, load, player_view, storage
from ordiva.world import SIZES, dist, fresh, neighbors, pos, sight


class EntryTests(unittest.TestCase):
    def test_first_arrival_crosses_one_outer_edge_not_an_island_seam(self):
        for size in SIZES:
            with self.subTest(size=size):
                g = fresh("peaceful", 3, size=size)
                s = Game(g)
                s.observe()
                s.run(dict(op="wave"))
                self.assertFalse(any(u["side"] == "wild" for u in s.units.values()))
                outside = pos(g["inbound"][0])
                gate = wildlife.gate(outside, s.radius)
                self.assertEqual(max(map(abs, outside)), s.radius + 1)
                self.assertEqual(max(map(abs, gate)), s.radius)
                self.assertEqual(dist(outside, gate), 1)
                self.assertIsNone(wildlife.gate((size // 2 + 1, 0), s.radius))
                self.assertNotIn("inbound", player_view(g))
                self.assertFalse(player_view(g)["gates"])
                with self.assertRaisesRegex(Invalid, "busy"):
                    s.command(dict(op="wave"))
                s.advance(wildlife.APPROACH)
                self.assertEqual(
                    pos(next(u for u in s.units.values() if u["side"] == "wild")), gate
                )
                self.assertNotIn(gate, s.tiles)
                self.assertFalse(player_view(g)["effects"])
                self.assertTrue(player_view(g)["raidActive"])

    def test_fully_visible_tutorial_warns_then_walks_in_even_after_restore(self):
        b = initial()
        g = b["saves"]["0"]
        s = Game(g)
        s.raiders()
        self.assertEqual(player_view(g)["gates"], [(7, 0)])
        s.advance(2)
        self.assertFalse(any(u["side"] == "wild" for u in s.units.values()))
        saved = export_save(b, "0")
        restored, _, _ = restore_save(saved, {})
        resumed = Game(restored)
        resumed.advance(1)
        s.advance(1)
        self.assertEqual(restored["units"], g["units"])
        self.assertEqual(s.at[(7, 0)]["kind"], "raider")
        self.assertEqual(g["effects"][0], dict(p=(7, 0), to=(8, 0), type="enter", n=0))
        for x, y in [(7, 0), (8, 8), (23, 0)]:
            attack = json.loads(saved)
            attack["world"]["inbound"][0].update(x=x, y=y)
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(attack), {})

    def test_gate_blocked_after_warning_retries_without_stacking_or_early_win(self):
        g = fresh(seed=3)
        s = Game(g)
        s.add("beacon", (1, 0), "0,0")
        g["target"] = 1
        s.raiders()
        obstacle = s.add("wall", (7, 0), "0,0")
        s.advance(wildlife.APPROACH)
        self.assertEqual(g["state"], "playing")
        self.assertEqual(len(g["inbound"]), 1)
        self.assertIs(s.at[(7, 0)], obstacle)
        self.assertNotEqual(player_view(g)["gates"], [(7, 0)])
        s.advance(wildlife.APPROACH)
        self.assertFalse(g["inbound"])
        self.assertEqual(sum(u["side"] == "wild" for u in s.units.values()), 1)
        self.assertEqual(len(s.at), len(s.units))

    def test_nests_are_seeded_terrain_hidden_from_sensors_and_signal(self):
        for size in SIZES:
            with self.subTest(size=size):
                book = initial()
                g = book["saves"]["0"] = fresh("frontier", 3, size=size)
                s = Game(g)
                s.observe()
                nests = {p for p, t in s.tiles.items() if t.get("nest")}
                self.assertEqual(len(nests), 4)
                self.assertFalse(any(t.get("nest") for t in player_view(g)["tiles"]))
                s.raiders()
                wild = [u for u in s.units.values() if u["side"] == "wild"]
                self.assertEqual(len(wild), 1)
                spawn = pos(wild[0])
                self.assertTrue(set(neighbors(spawn)) & nests)
                self.assertNotIn(spawn, sight(g, "me"))
                self.assertNotIn(spawn, s.net.cover)
                self.assertNotIn(spawn, s.tiles)
                self.assertNotIn(wild[0]["id"], player_view(g)["units"])
                stored = load(json.dumps(storage(book)))["saves"]["0"]
                self.assertEqual(nests, {pos(t) for t in stored["tiles"] if t.get("nest")})
                for point in nests:
                    where = next(p for p in neighbors(point) if p not in s.blocks)
                    s.add("guard", where, "0,0")
                s.observe()
                self.assertEqual(sum(1 for t in player_view(g)["tiles"] if t.get("nest")), 4)
                s.raiders()
                self.assertEqual(sum(u["side"] == "wild" for u in s.units.values()), 1)
                self.assertEqual(len(g["inbound"]), 4)

    def test_natural_pocket_is_invalid(self):
        s = Game(fresh("peaceful", 3))
        p = (17, 0)
        self.assertTrue(wildlife.reachable(s, p))
        for x, y in neighbors(p):
            s.tiles[x, y] = dict(kind="rock", x=x, y=y)
        self.assertFalse(wildlife.reachable(s, p))
