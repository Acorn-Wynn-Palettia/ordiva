import json
import unittest
from copy import deepcopy

from ordiva.cards import FEE, PRESETS, Invalid, parse
from ordiva.game import Game
from ordiva.world import FULL, TIMES, absolute, fresh, local, pos, region, room_id, route


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.g = fresh(seed=3)
        self.sim = Game(self.g)
        self.room = self.g["rooms"]["0,0"]
        self.worker = self.g["units"]["2"]

    def build(self, kind, x, y, card=None):
        uid = self.sim.run(dict(op="build", kind=kind, x=x, y=y, card=card))
        return self.g["units"][uid]

    def test_coordinates_and_movement_do_not_use_edges_as_walls(self):
        for x in range(-45, 46):
            self.assertIn(local(x), range(-7, 8))
            self.assertEqual(absolute(region(x), local(x)), x)
        self.assertEqual([local(7), local(8), local(15), local(-8)], [7, -7, 0, 7])
        self.assertEqual(room_id(-8, 8), "-1,1")
        self.assertEqual(route((7, 0), {(8, 0)}, set(), 22), [(8, 0)])
        self.assertEqual(len(route((0, 0), {(2, 0)}, {(1, 0)}, 7)), 4)
        self.assertIsNone(route((0, 0), {(8, 0)}, set(), 7))
        self.assertEqual(len(fresh("frontier")["rooms"]), 9)

    def test_round_trip_safety_over_seeds(self):
        locations = set()
        for seed in range(18):
            g = fresh(seed=seed)
            sim = Game(g)
            room = g["rooms"]["0,0"]
            locations.add(pos(room))
            for _ in range(300):
                sim.step()
                u = g["units"]["2"]
                self.assertGreaterEqual(u["fuel"], 1)
                self.assertGreaterEqual(room["credit"], 0)
                self.assertLessEqual(u["fuel"], FULL)
                self.assertEqual(len(sim.at), len(g["units"]))
            self.assertGreater(g["stats"]["income"], 500)
            self.assertGreater(room["credit"], 285)
        self.assertGreater(len(locations), 1)

    def test_reserve_and_atomic_failures(self):
        self.worker["fuel"] = 2
        self.room["credit"] = 0
        before = deepcopy(self.g)
        with self.assertRaises(Invalid):
            self.sim.harvest(self.worker, self.room, "mine")
        self.assertEqual(before, self.g)
        for cmd in [
            dict(op="build", kind="forge", x=1, y=1),
            dict(op="load", id="2", card="sentry", port=0),
            dict(op="order", id="2", action="move", x=5, y=5),
        ]:
            with self.assertRaises(Invalid):
                self.sim.command(cmd)
            self.assertEqual(before, self.g)

    def test_friendly_immunity_and_wall_destruction(self):
        self.room["wood"] = 20
        gun = self.build("tower", 1, 1, "sentry")
        wall = self.build("wall", 2, 1)
        forge = self.build("forge", 1, -1)
        for target in (wall, forge, self.worker, self.g["units"]["1"], gun):
            before = deepcopy(self.g)
            with self.assertRaisesRegex(Invalid, "friendly"):
                self.sim.attack(gun, target)
            self.assertEqual(before, self.g)
        self.sim.advance(TIMES["tower"])
        enemy = self.sim.add("raider", (2, 0), "0,0", side="wild")
        for _ in range(15):
            enemy["cool"] = 0
            self.sim.attack(enemy, wall)
        self.assertNotIn(wall["id"], self.g["units"])
        self.assertNotIn((2, 1), self.sim.blocks)
        self.sim.attack(gun, enemy)
        self.assertLess(enemy["hp"], 30)
        with self.assertRaisesRegex(Invalid, "denied"):
            self.sim.run(dict(op="scrap", id=enemy["id"]))

    def test_real_game_victory(self):
        self.build("worker", 0, -1, "logger")
        for t in range(280):
            if t == 10:
                self.build("tower", 1, 0, "sentry")
            if t == 15:
                self.build("forge", 1, 1, "foundry")
            if t == 58:
                self.build("beacon", -1, 1)
            self.sim.run(dict(op="tick"))
            if self.g["state"] != "playing":
                break
        self.assertEqual(self.g["state"], "won")
        self.assertEqual(self.g["stats"]["kills"], 6)
        self.assertEqual(self.g["lesson"], 7)
        self.assertFalse(self.g["blueprints"])
        self.sim.run({"op": "resume"})
        self.assertEqual(self.g["state"], "endless")

    def test_all_lessons_skip_including_first(self):
        for i in range(7):
            self.assertEqual(self.g["lesson"], i)
            self.sim.run({"op": "lesson"})
        self.assertEqual(self.g["lesson"], 7)

    def test_old_lessons_map_to_same_objective(self):
        from ordiva.world import LESSONS, upgrade_world

        self.assertNotIn("recipe", LESSONS)
        for before, now in enumerate((0, 1, 2, 3, 4, 5, 5, 6, 7)):
            g = fresh(seed=3)
            g.update(version=3, lesson=before)
            del g["size"], g["inbound"]
            del g["rooms"]["0,0"]["repair"]
            for u in g["units"].values():
                del u["job"], u["freight"]
            upgrade_world(g)
            upgrade_world(g)
            self.assertEqual(g["lesson"], now)

    def test_undefended_game_loses(self):
        g = fresh("frontier", 20)
        sim = Game(g)
        for _ in range(360):
            sim.step()
            if g["state"] == "lost":
                break
        self.assertEqual(g["state"], "lost")

    def test_immutable_card_registration_and_ports(self):
        rules = [{"when": "always", "n": 0, "do": "local1"}]
        card = {"name": "Chain", "target": "worker", "rules": rules}
        initial = self.room["chips"]
        cardid = self.sim.run({"op": "register", "text": json.dumps(card)})
        self.assertEqual(self.room["chips"], initial)
        for port, key in enumerate([cardid, "logger"]):
            self.sim.run({"op": "load", "id": "2", "port": port, "card": key})
        self.sim.run({"op": "tick"})
        self.assertEqual(self.worker["trace"], [("2", 0), ("2", 1)])
        self.assertEqual(self.worker["status"], "fell")
        self.sim.run({"op": "tick", "count": 20})
        self.assertEqual(self.room["chips"], initial - 2 * FEE)
        self.assertGreater(self.g["stats"]["timber"], 0)
        self.sim.run({"op": "load", "id": "2", "port": 1, "card": cardid})
        before = self.worker["fuel"]
        self.sim.run({"op": "tick"})
        self.assertEqual(self.worker["status"], "cycle")
        self.assertEqual(before, self.worker["fuel"])

    def test_static_owner_can_serve_without_changing_actor(self):
        self.sim.run(dict(op="load", id="1", port=1, card="logger"))
        self.sim.run(dict(op="load", id="2", port=0, card="relay"))
        self.sim.run(dict(op="tick"))
        self.assertEqual(self.g["units"]["1"]["mode"], "static")
        self.assertEqual(self.worker["trace"], [("2", 0), ("1", 1)])
        self.assertEqual(self.worker["status"], "fell")
        self.sim.run(dict(op="mode", id="2", mode="static"))
        before = pos(self.worker)
        self.sim.run(dict(op="tick"))
        self.assertEqual(pos(self.worker), before)

    def test_import_validation(self):
        card = json.dumps(PRESETS["miner"])
        self.assertEqual(parse("```json\n" + card + "\n```"), PRESETS["miner"])
        for broken in (
            card.replace('mine"', 'fire"'),
            card.replace("miner", "sk-secret"),
            card.replace('"n": 0', '"n": false'),
            card.replace("cargo", "always"),
            card.replace('"n": 0', '"n": 0,"n": 0'),
            card + "!",
            "[]",
        ):
            with self.subTest(broken=broken), self.assertRaises(Invalid):
                parse(broken)

    def test_recipe_loss_and_capacity(self):
        cfg = dict(op="recipe", name="Cell", wood=0, credit=12, value=12, room="0,0")
        with self.assertRaisesRegex(Invalid, "loss"):
            self.sim.run(cfg)
        self.sim.run({**cfg, "value": 11})
        self.assertFalse(self.room["custom"])
        for op in ("make", "recycle"):
            self.sim.run(dict(op=op, room="0,0", name="Cell"))
        self.assertEqual(self.room["credit"], 285 - 12 + 5 - 1)
        self.assertEqual(self.room["custom"]["Cell"], 0)

    def test_site_survey_required(self):
        g = fresh("peaceful", 1)
        sim = Game(g)
        base = g["rooms"]["0,0"]
        base.update(wood=10, alloy=3)
        site = g["rooms"]["1,0"]
        guard = sim.add("guard", (site["x"] - 1, site["y"]), "0,0")
        with self.assertRaisesRegex(Invalid, "survey"):
            sim.run(dict(op="expand", room="1,0", id=guard["id"]))
        ship = sim.add("colonist", pos(site), "0,0")
        with self.assertRaisesRegex(Invalid, "offline"):
            sim.run(dict(op="expand", room="1,0", id=ship["id"]))
        self.assertIsNone(site["core"])
        self.assertEqual(base["credit"], 395)

    def test_batch_resolves_every_tick_and_reveals_intermediate_cells(self):
        single = fresh("peaceful", 3)
        sim = Game(single)
        sim.observe()
        sim.add("beacon", (7, 1), "0,0")
        unit = sim.add("guard", (1, 0), "0,0")
        sim.run(dict(op="order", id=unit["id"], action="move", x=14, y=0))
        batched = deepcopy(single)
        for _ in range(14):
            sim.run({"op": "tick"})
        Game(batched).run({"op": "tick", "count": 14})
        self.assertIn("8,8", batched["seen"])
        self.assertEqual(batched, single)

    def test_batch_stops_on_losing_tick(self):
        sim = Game(fresh("frontier", 20))
        while sim.g["state"] == "playing":
            sim.run(dict(op="tick", count=48))
        tick = sim.g["tick"]
        other = Game(fresh("frontier", 20))
        for _ in range(tick):
            self.assertEqual(other.g["state"], "playing")
            other.step()
        self.assertEqual(other.g["state"], "lost")
