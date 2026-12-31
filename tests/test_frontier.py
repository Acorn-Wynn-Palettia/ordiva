"""Advancement listens to paid actions. The guide never gates play or rewards a skip."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, load
from ordiva.world import FRONTIER_LESSONS, TIMES, WORLD_VERSION, fresh, pos


class FrontierGuide(unittest.TestCase):
    def setUp(self):
        self.book = initial()
        self.g = self.book["saves"]["0"] = fresh("frontier", 3)
        self.s = Game(self.g)
        self.s.observe()
        self.base = self.s.room("0,0")

    def test_optional_guide_has_no_side_effects(self):
        before = deepcopy(self.g)
        for i in range(len(FRONTIER_LESSONS)):
            self.assertEqual(self.g["lesson"], i)
            self.s.run(dict(op="lesson"))
        self.assertEqual(self.g, {**before, "lesson": len(FRONTIER_LESSONS)})
        for g in (self.g, fresh("peaceful"), fresh("rival"), fresh("duel")):
            with self.assertRaises(Invalid):
                Game(g).run(dict(op="lesson"))

    def test_link_must_reach_a_real_flag(self):
        self.g["lesson"] = 1
        self.base.update(wood=12, alloy=6)
        self.s.run(dict(op="build", kind="beacon", x=0, y=-1))
        self.s.advance(TIMES["beacon"])
        self.assertEqual(self.g["lesson"], 1)
        self.s.run(dict(op="build", kind="beacon", x=7, y=1))
        self.s.advance(TIMES["beacon"] - 1)
        self.assertEqual(self.g["lesson"], 1)
        self.s.advance(1)
        self.assertEqual(self.g["lesson"], 2)
        self.assertFalse(self.g["rooms"]["1,0"]["core"])

    def test_training_remembered_out_of_order_only_after_payment(self):
        self.base.update(wood=4)
        uid = self.s.run(dict(op="build", kind="barracks", x=1, y=-1, card="muster"))
        self.s.advance(TIMES["barracks"] + 3)
        self.assertEqual(self.s.units[uid]["status"], "needWood")
        self.assertFalse(self.g["automation"]["train"])
        self.base.update(wood=2)
        self.s.advance(1)
        self.assertTrue(self.g["automation"]["train"])
        self.assertEqual(self.g["lesson"], 0)
        saved, _, _ = restore_save(export_save(self.book, "0"), {})
        s = Game(saved)
        for _ in range(3):
            s.run(dict(op="lesson"))
        self.assertEqual(FRONTIER_LESSONS[saved["lesson"]], "deliver")
        s.advance(TIMES["guard"])
        self.assertEqual(sum(u["kind"] == "guard" and not u["job"] for u in s.units.values()), 1)

    def test_delivery_means_actual_automatic_unload(self):
        self.g["lesson"] = 4
        self.base.update(wood=12)
        dst = self.g["rooms"]["1,0"]
        dst["core"] = self.s.add("core", pos(dst), dst["id"])["id"]
        self.s.add("beacon", (7, 1), "0,0")
        uid = self.s.add("freighter", (-2, 1), "0,0")["id"]
        self.s.run(dict(op="loadCargo", id=uid, room="0,0", preset="third"))
        self.s.run(dict(op="unload", id=uid, room="0,0"))
        self.assertFalse(self.g["automation"]["haul"])
        plan = dict(source="0,0", destination="1,0", resource="wood", amount=3, reserve=9)
        row = dict(when="always", n=0, do="haul", route=plan)
        card = dict(name="Planks", target="freighter", rules=[row])
        key = self.s.run(dict(op="register", card=card))
        self.book["cards"][key] = card
        self.s.run(dict(op="load", id=uid, port=0, card=key))
        self.s.advance(3)
        self.assertEqual(self.s.units[uid]["freight"], {"wood": 3})
        self.assertFalse(self.g["automation"]["haul"])
        saved, _, _ = restore_save(export_save(self.book, "0"), {})
        s = Game(saved)
        s.advance(30)
        self.assertEqual(saved["rooms"]["1,0"]["wood"], 3)
        self.assertTrue(saved["automation"]["haul"])
        self.assertEqual(saved["lesson"], len(FRONTIER_LESSONS))
        self.assertEqual(saved["state"], "playing")

    def test_paid_campaign_still_needs_a_home_beacon_after_both_cards_work(self):
        """Use the same seed and prices as the browser guide, with credits for outpost defense."""
        s, g = self.s, self.g

        def until(tick):
            s.advance(tick - g["tick"])

        def build(kind, x, y, card=None):
            return s.run(dict(op="build", kind=kind, x=x, y=y, card=card))

        build("worker", -1, 0, "miner")
        build("worker", -1, 2, "logger")
        until(18)
        build("tower", 0, 1, "sentry")
        build("forge", -3, 2, "foundry")
        until(36)
        s.run(dict(op="chips", room="0,0"))
        until(68)
        beacon = build("beacon", 7, 1)
        ship = build("colonist", 1, 0)
        until(77)
        s.run(dict(op="loadCargo", room="0,0", id=ship, preset="half"))
        s.run(dict(op="order", action="move", id=ship, x=15, y=1))
        until(98)
        s.run(dict(op="expand", room="1,0", id=ship))
        until(107)
        outpost = s.room("1,0")
        build("tower", 15, 0, "sentry")
        until(126)
        barracks = build("barracks", 1, -1)
        carrier = build("freighter", -2, 1)
        until(133)
        s.run(dict(op="load", id=barracks, port=0, card="muster"))
        until(140)
        plan = dict(source="0,0", destination="1,0", resource="credit", amount=60, reserve=120)
        row = dict(when="always", n=0, do="haul", route=plan)
        key = s.run(dict(op="register", card=dict(name="Supply", target="freighter", rules=[row])))
        s.run(dict(op="load", id=carrier, port=0, card=key))
        before = outpost["credit"]
        until(166)
        self.assertGreater(outpost["credit"], before)
        self.assertEqual(g["lesson"], len(FRONTIER_LESSONS))
        self.assertTrue(all(g["automation"].values()))
        s.run(dict(op="chips", room="0,0"))
        until(190)
        build("tower", 5, -1, "sentry")

        # Explicitly cut the link. Even after the last enemy falls, a replacement
        # must be paid for and actually finished to satisfy the campaign.
        until(240)
        s.run(dict(op="scrap", id=beacon))
        until(700)
        self.assertEqual((g["wave"], g["stats"]["kills"], outpost["core"]), (4, 14, ship))
        self.assertEqual(g["state"], "playing")
        build("beacon", 7, 1)
        s.advance(TIMES["beacon"] - 1)
        self.assertEqual(g["state"], "playing")
        s.advance(1)
        self.assertEqual(g["state"], "won")

    def test_v4_preserves_jobs_economy_and_legacy_cursors(self):
        for mode in ("tutorial", "frontier", "peaceful", "rival", "duel"):
            with self.subTest(mode=mode):
                g = self.book["saves"]["0"] = fresh(mode, 3)
                s = Game(g)
                s.observe()
                if mode == "frontier":
                    s.run(dict(op="build", kind="worker", x=-1, y=0, card="miner"))
                    s.advance(1)
                    del g["automation"]
                if mode == "tutorial":
                    s.run(dict(op="lesson"))
                g["version"] = 4
                backup, _, _ = restore_save(export_save(self.book, "0"), {})
                local = load(json.dumps(self.book))
                self.assertEqual(load(json.dumps(local)), local)
                for updated in (backup, local["saves"]["0"]):
                    self.assertEqual(updated["version"], WORLD_VERSION)
                    for key in ("lesson", "rooms", "tick", "stats", "nextWave"):
                        self.assertEqual(updated[key], g[key])
                    if mode == "frontier":
                        self.assertEqual(updated["automation"], dict(train=False, haul=False))
                        self.assertEqual(updated["units"]["2"]["job"]["left"], 2)
                    else:
                        self.assertNotIn("automation", updated)

    def test_backup_rejects_invalid_progress(self):
        raw = export_save(self.book, "0")
        for change in (
            {"lesson": 6},
            {"automation": {}},
            {"automation": {"train": 1, "haul": True}},
        ):
            data = json.loads(raw)
            data["world"].update(change)
            with self.assertRaisesRegex(Invalid, "badSave"):
                restore_save(json.dumps(data), {})
