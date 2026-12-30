"""End-to-end simulations. Only legal build and order commands are used."""

import unittest

from ordiva.game import Game
from ordiva.world import fresh, neighbors, pos


class Campaign(unittest.TestCase):
    def test_opening_routes_across_seeds(self):
        for mode in ("frontier", "tutorial"):
            for seed in range(100):
                with self.subTest(mode=mode, seed=seed):
                    g = fresh(mode, seed)
                    sim = Game(g)
                    sim.observe()
                    base = g["rooms"]["0,0"]
                    spots = [p for p in neighbors(pos(base)) if p not in sim.blocks]
                    cards = ("miner", "logger") if mode == "frontier" else ("logger",)
                    for i, key in enumerate(cards):
                        x, y = spots[i]
                        sim.run(dict(op="build", kind="worker", card=key, x=x, y=y))
                    for _ in range(145):
                        sim.step()
                    self.assertGreater(g["stats"]["timber"], 0)
                    self.assertGreaterEqual(g["stats"]["income"], 128)
                    self.assertGreater(base["credit"], 0)
                    self.assertTrue(
                        all(u["fuel"] > 0 for u in g["units"].values() if u["kind"] == "worker")
                    )

    def test_frontier_victory_with_exploration(self):
        g = fresh("frontier", 3)
        sim = Game(g)
        sim.observe()
        self.assertNotIn("14,0", g["seen"])
        builds = [
            (0, "worker", -1, 0, "miner"),
            (0, "worker", -1, 2, "logger"),
            (12, "tower", 0, 1, "sentry"),
            (13, "forge", 0, 2, "foundry"),
            (51, "beacon", 1, 1, None),
            (70, "guard", 1, 0, "patrol"),
            (147, "tower", 1, -1, "sentry"),
        ]
        for t in range(680):
            for tick, kind, x, y, key in builds:
                if t != tick:
                    continue
                uid = sim.run(dict(op="build", kind=kind, x=x, y=y, card=key))
                if kind == "guard":
                    sim.run(dict(op="order", action="move", id=uid, x=14, y=0))
            if t == 109:
                self.assertIn("14,0", g["seen"])
                sim.run(dict(op="expand", room="1,0"))
            sim.run({"op": "tick"})
            if g["state"] != "playing":
                break
        self.assertEqual(g["state"], "won")
        self.assertEqual(g["wave"], 4)
        self.assertEqual(g["stats"]["kills"], 14)
        self.assertEqual(g["rooms"]["1,0"]["credit"], 80)
