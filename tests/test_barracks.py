"""Training cards go through the same paid, interruptible job as manual orders."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import export_save, restore_save
from ordiva.cards import FEE, PRESETS, Invalid, parse
from ordiva.game import Game
from ordiva.network import delivered
from ordiva.session import initial, load
from ordiva.world import BLUEPRINTS, DEPLOY_REACH, TIMES, dist, fresh, pos


def muster(count=2, equip=None):
    card = deepcopy(PRESETS["muster"])
    card["rules"][0].update(n=count, equip=equip)
    card["name"] = "Watch"
    return card


class Barracks(unittest.TestCase):
    def setUp(self):
        self.b = initial()
        self.g = self.b["saves"]["0"] = fresh("peaceful", 3)
        self.s = Game(self.g)
        self.s.observe()
        self.room = self.s.room("0,0")
        self.room.update(credit=1500, wood=40, alloy=10)
        self.uid = self.s.run(dict(op="build", kind="barracks", x=1, y=0))
        self.u = self.s.units[self.uid]
        self.s.advance(TIMES["barracks"])

    def guards(self):
        return [u for u in self.s.units.values() if u["kind"] == "guard"]

    def install(self, card):
        key = self.s.run(dict(op="register", text=json.dumps(card)))
        self.b["cards"][key] = card
        self.s.run(dict(op="load", id=self.uid, port=0, card=key))
        return key

    def test_prepaid_jobs_and_replacements(self):
        chips = self.room["chips"]
        self.install(muster(equip="escort"))
        before = self.room.copy()
        self.s.advance(1)
        (guard,) = self.guards()
        self.assertEqual(guard["job"], dict(kind="guard", producer=self.uid, left=TIMES["guard"]))
        self.assertEqual(guard["cards"][0], "escort")
        self.assertLessEqual(dist(pos(self.u), pos(guard)), DEPLOY_REACH)
        self.assertEqual(chips - self.room["chips"], 2 * FEE)
        for name in ("wood", "credit"):
            self.assertEqual(before[name] - self.room[name], BLUEPRINTS["guard"][name])
        with self.assertRaisesRegex(Invalid, "producerBusy"):
            self.s.command(dict(op="build", kind="guard", x=0, y=0, producer=self.uid))
        self.s.advance(TIMES["guard"] - 1)
        self.assertEqual(len(self.guards()), 1)
        restored, _, _ = restore_save(export_save(self.b, "0"), {})
        self.s = Game(restored)
        self.s.advance(10)
        self.assertEqual(len(self.guards()), 2)
        self.assertFalse(any(u["job"] for u in self.guards()))
        self.assertEqual(self.s.room("0,0")["chips"], chips - 3 * FEE)
        self.s.remove(self.guards()[0])
        self.s.advance(TIMES["guard"] + 1)
        self.assertEqual(len(self.guards()), 2)
        self.assertEqual(self.s.room("0,0")["chips"], chips - 4 * FEE)
        with self.assertRaisesRegex(Invalid, "survey"):
            self.s.run(dict(op="expand", id=self.guards()[0]["id"], room="1,0"))

    def test_two_barracks_count_a_job_once_and_do_not_mint_chips(self):
        self.s.run(dict(op="build", kind="barracks", x=-2, y=0, card="muster"))
        self.s.run(dict(op="load", id=self.uid, port=0, card="muster"))
        self.room.update(chips=0)
        before = self.room.copy()
        self.s.advance(12)
        self.assertEqual(self.room, before)
        self.assertEqual(self.u["status"], "needChip")
        self.room.update(chips=2 * FEE, wood=0)
        self.s.advance(2)
        self.assertEqual(self.u["status"], "needWood")
        self.assertEqual(self.room["chips"], 2 * FEE)
        self.room.update(wood=6)
        self.s.advance(12)
        self.assertEqual(len(self.guards()), 1)
        self.assertEqual(self.room["chips"], FEE)
        self.assertEqual(self.guards()[0]["cards"][0], "patrol")

    def test_standby_busy_and_unarmed_training_do_not_charge_repeatedly(self):
        self.install(muster())
        self.s.run(dict(op="mode", id=self.uid, mode="static"))
        self.room.update(chips=0, credit=98, wood=2)
        self.s.advance(4)
        self.assertFalse(self.guards())
        self.s.run(dict(op="mode", id=self.uid, mode="main"))
        self.s.advance(20)
        (first,) = self.guards()
        self.assertEqual((first["mode"], first["cards"][0]), ("static", None))
        self.assertEqual(self.u["status"], "needCredit")
        self.assertEqual((self.room["credit"], self.room["wood"], self.room["chips"]), (0, 0, 0))
        self.room.update(credit=98, wood=2)
        self.s.advance(1)
        second = self.guards()[1]
        self.s.remove(self.u)
        self.assertIn(first["id"], self.s.units)
        self.assertNotIn(second["id"], self.s.units)

    def test_prefer_connected_deployment_over_a_sealed_tile(self):
        for seed in (0, 10, 20, 24):
            with self.subTest(seed=seed):
                g = fresh("duel", seed)
                s = Game(g)
                home = s.room("-1,0")
                home.update(wood=6)
                s.run(dict(op="build", kind="barracks", x=-17, y=-2, card="muster"))
                s.advance(TIMES["barracks"] + TIMES["guard"])
                unit = next(u for u in s.units.values() if u["kind"] == "guard")
                self.assertIsNotNone(s.return_path(unit, pos(unit), home))
                self.assertNotEqual(pos(unit), (-18, -2))

    def test_no_space_is_retried_and_only_on_home_island(self):
        self.install(muster())
        blockers = []
        for a in range(-2, 5):
            for b in range(-3, 4):
                if dist((a, b), pos(self.u)) <= DEPLOY_REACH and (a, b) not in self.s.blocks:
                    blockers.append(self.s.add("wall", (a, b), "0,0"))
        before = self.room.copy()
        self.s.advance(4)
        self.assertEqual(self.u["status"], "noDeployment")
        self.assertEqual(before, self.room)
        self.s.remove(blockers[0])
        self.s.advance(1)
        self.assertEqual(pos(self.guards()[0]), pos(blockers[0]))

    def test_relay_required_for_automatic_and_manual_assembly(self):
        relay = self.s.add("beacon", (5, 0), "0,0")
        other = self.s.add("beacon", (5, 6), "0,0")
        factory = self.s.run(dict(op="build", kind="barracks", x=7, y=7, card="muster"))
        self.s.advance(5)
        self.s.remove(relay)
        before = self.room.copy()
        self.s.advance(6)
        self.assertEqual(self.room, before)
        self.assertFalse(self.guards())
        self.s.add("beacon", (5, 0), "0,0")
        self.s.advance(1)
        (guard,) = self.guards()
        self.assertEqual(guard["job"]["producer"], factory)
        self.assertEqual(self.s.rid(pos(guard)), "0,0")
        price = delivered({**BLUEPRINTS["guard"], "chips": FEE}, self.s.net.hops(pos(guard), "0,0"))
        self.assertEqual(before["credit"] - self.room["credit"], price["credit"])
        self.s.remove(other)
        self.s.advance(4)
        self.assertEqual(guard["job"]["left"], TIMES["guard"])

    def test_dsl_capability_and_legacy_duel_library(self):
        for change in (
            dict(equip="miner"),
            dict(equip=[]),
            dict(n=True),
            dict(x=0),
            dict(do="mine"),
        ):
            card = muster()
            card["rules"][0].update(**change)
            with self.assertRaises(Invalid):
                parse(json.dumps(card))
        for target in ("guard", "worker", "forge", "core", "colonist"):
            with self.assertRaises(Invalid):
                parse(json.dumps(dict(muster(), target=target)))
        old = initial()
        g = old["saves"]["0"] = fresh("duel", 5)
        del g["opponent"]["library"]["muster"]
        g["opponent"]["library"]["user9"] = {**PRESETS["patrol"], "name": "saved"}
        deck = load(json.dumps(old))["saves"]["0"]["opponent"]["library"]
        self.assertEqual(deck["muster"], PRESETS["muster"])
        self.assertEqual(deck["user9"]["name"], "saved")
