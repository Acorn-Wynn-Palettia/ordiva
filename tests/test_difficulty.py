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

    def test_unopposed_easy_patrol_and_coordinated_columns_pay_for_their_machines(self):
        peaks = {}
        for level in DIFFICULTIES:
            g = fresh("rival", 5, difficulty=level)
            s = Game(g)
            s.observe()
            peaks[level] = 0
            for _ in range(500):
                s.advance(1)
                if g["state"] != "playing":
                    break
                if g["rooms"]["0,0"]["core"]:
                    orders = [
                        u
                        for u in s.units.values()
                        if u["side"] == "opponent" and (u["order"] or {}).get("action") == "assault"
                    ]
                    self.assertTrue(all(not u["job"] and s.other.net.live(u) for u in orders))
                    peaks[level] = max(peaks[level], len(orders))
            self.assertGreater(g["opponent"]["stats"]["spent"], 395)
            self.assertEqual(g["state"], "lost")
        self.assertEqual(peaks["easy"], 1)
        self.assertGreater(peaks["normal"], 1)
        self.assertGreater(peaks["hard"], 1)

    def test_forward_scouts_do_not_block_the_attack_behind_their_own_relay(self):
        # Three paid towers on seed 78. The eastern front used to stall:
        # a tower six steps from a beacon put every island into relief mode,
        # leaving the only vanguard watching an obsolete survey point.
        g = fresh("rival", 78)
        s = Game(g)
        s.observe()
        for x, y, card in ((-15, 0, "miner"), (-15, 2, "logger")):
            s.run(dict(op="build", kind="worker", x=x, y=y, card=card))
        s.advance(35)
        for x, y in ((-12, 2), (-11, 0), (-13, -1)):
            s.run(dict(op="build", kind="tower", x=x, y=y, card="sentry"))
            s.advance(10)
        s.advance(535)
        self.assertGreater(g["opponent"]["stats"]["kills"], 0)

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
