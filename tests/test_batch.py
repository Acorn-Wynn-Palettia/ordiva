"""A batch is the same paid port-zero transaction for each eligible recipient."""

import unittest
from copy import deepcopy

from ordiva.cards import PRESETS, Invalid
from ordiva.game import Game
from ordiva.world import fresh


class Batch(unittest.TestCase):
    def setUp(self):
        self.g = fresh("peaceful", 3)
        self.s = Game(self.g)
        self.r = self.g["rooms"]["0,0"]
        self.s.observe()
        self.a = self.s.add("worker", (1, 0), "0,0")
        self.b = self.s.add("worker", (2, 0), "0,0")
        self.cmd = dict(op="batch", kind="worker", card="miner", ids=[self.a["id"], self.b["id"]])

    def test_mixed_selection_breakdown_and_no_double_charge(self):
        offline = self.s.add("worker", (14, 0), "0,0")
        task = self.s.command(dict(op="build", kind="worker", x=0, y=1))
        command = {**self.cmd, "ids": self.cmd["ids"] + ["1", task, offline["id"], "404"]}
        self.r["chips"] = 2
        out = self.s.run(command)
        self.assertEqual(
            out,
            dict(
                applied=1, skipped=dict(needChip=1, wrongKind=1, offline=1, building=1, missing=1)
            ),
        )
        self.assertEqual(self.a["cards"][0], "miner")
        self.assertEqual(self.b["cards"][0], None)
        self.r["chips"] = 4
        out = self.s.run(self.cmd)
        self.assertEqual(out, dict(applied=1, skipped=dict(unchanged=1)))
        self.assertEqual(self.r["chips"], 2)
        self.assertEqual(self.b["mode"], "main")

    def test_single_and_batch_identical_for_custom_card_over_relay(self):
        self.s.add("beacon", (5, 0), "0,0")
        self.s.relocate(self.a, (7, -1))
        key = self.s.run(dict(op="register", card={**PRESETS["miner"], "name": "Quartz"}))
        prior = deepcopy(self.g)
        self.s.run({**self.cmd, "card": key})
        singles = Game(prior)
        for uid in self.cmd["ids"]:
            singles.run(dict(op="load", id=uid, port=0, card=key))
        self.assertEqual(prior, self.g)
        self.assertEqual(self.r["credit"], 391)

    def test_reject_duplicate_recipient_type_mismatch_and_foreign_side(self):
        for change in [
            dict(ids=["2", "2"]),
            dict(ids=[]),
            dict(ids=[True]),
            dict(kind="core"),
            dict(card="sentry"),
        ]:
            before = deepcopy(self.g)
            with self.assertRaises(Invalid):
                self.s.command({**self.cmd, **change})
            self.assertEqual(before, self.g)
        duel = Game(fresh("duel", 3))
        out = duel.other.run(dict(op="batch", ids=["1", "2", "88"], kind="core", card="care"))
        self.assertEqual(out, dict(applied=1, skipped=dict(missing=2)))
        self.assertIsNone(duel.units["1"]["cards"][0])
        self.assertEqual(duel.units["2"]["cards"][0], "care")
