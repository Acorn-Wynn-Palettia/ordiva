"""Difficulty changes decisions, never the starting kit, rules or sight."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, player_view, request
from ordiva.world import DIFFICULTIES, fresh


class Difficulty(unittest.TestCase):
    def test_only_rival_allows_choices_and_same_economy(self):
        book = initial()
        reference = fresh("rival", 3)
        Game(reference).observe()
        for level in DIFFICULTIES:
            view = request(
                book,
                dict(
                    op="new",
                    slot=1,
                    mode="rival",
                    seed=3,
                    difficulty=level,
                    overwrite=True,
                    rev=book["rev"],
                ),
            )
            self.assertEqual(view["world"]["difficulty"], level)
            self.assertEqual(view["slots"][1]["difficulty"], level)
            self.assertEqual({**book["saves"]["1"], "difficulty": "normal"}, reference)
            self.assertNotIn("strategy", view["world"])
            self.assertNotIn("strategy", player_view(book["saves"]["1"], "opponent"))
        for mode, level in (
            ("duel", "hard"),
            ("tutorial", "easy"),
            ("rival", "custom"),
            ("rival", []),
        ):
            with self.assertRaisesRegex(Invalid, "badDifficulty"):
                fresh(mode, 3, difficulty=level)

    def test_sighting_expires_and_visible_empty_cell_clears_it_early(self):
        from ordiva import rival
        from ordiva.world import sight

        for level, remember in (("easy", False), ("normal", False), ("hard", True)):
            g = fresh("rival", 3, difficulty=level)
            s = Game(g)
            other = s.other
            intruder = s.add("guard", (13, 0), "-1,0")
            live = sight(g, other.side)
            plan = other.team["strategy"]
            self.assertFalse(rival.observe(other, set()))
            self.assertEqual(plan["reports"], [])
            rival.observe(other, live)
            self.assertEqual(plan["reports"], [dict(kind="guard", x=13, y=0, tick=0)])
            s.remove(intruder)
            g["tick"] = 34
            self.assertFalse(rival.observe(other, set()))
            self.assertEqual(bool(plan["reports"]), remember)
            rival.observe(other, live)
            self.assertFalse(plan["reports"])

    def test_plan_is_private_bounded_and_restorable(self):
        book = initial()
        g = book["saves"]["0"] = fresh("rival", 3, difficulty="hard")
        Game(g).observe()
        plan = g["opponent"]["strategy"]
        plan.update(goal="1,-1", reports=[dict(kind="tower", x=-1, y=0, tick=0)])
        raw = export_save(book, "0")
        restored, _, _ = restore_save(raw, {})
        self.assertEqual(restored["opponent"]["strategy"], plan)
        self.assertEqual(restored["difficulty"], "hard")
        for changes in (
            dict(goal="missing"),
            dict(since=30),
            dict(reports=plan["reports"] * 25),
            dict(reports=[dict(kind="worker", x=-100, y=0, tick=0)]),
        ):
            data = json.loads(raw)
            data["world"]["opponent"]["strategy"].update(deepcopy(changes))
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(data), {})
