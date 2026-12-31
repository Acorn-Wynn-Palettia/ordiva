"""Regression cases from actual blocked docks, stranded machines and survey sites."""

import unittest
from copy import deepcopy

from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.world import FULL, TIMES, dist, fresh, neighbors, pos


class Expansion(unittest.TestCase):
    def setUp(self):
        self.g = fresh("peaceful", 3)
        self.game = Game(self.g)
        self.base = self.g["rooms"]["0,0"]
        self.base.update(wood=8, alloy=3)
        self.site = self.g["rooms"]["1,0"]
        self.p = pos(self.site)
        self.cmd = dict(op="expand", room="1,0")
        self.game.add("beacon", (7, 1), "0,0")

    def test_enter_exact_site_and_found_without_overlap(self):
        game = self.game
        unit = game.add("colonist", (1, 0), "0,0")
        game.run(dict(op="loadCargo", id=unit["id"], room="0,0", preset="half"))
        game.run(dict(op="order", id=unit["id"], action="move", x=self.p[0], y=self.p[1]))
        game.advance(20)
        self.assertEqual(pos(unit), self.p)
        siteid = game.run({**self.cmd, "id": unit["id"]})
        self.assertEqual(game.at[self.p]["id"], siteid)
        self.assertEqual(len(game.at), len(game.units))
        self.assertFalse(self.site["core"])
        game.advance(TIMES["core"])
        self.assertEqual(unit["home"], self.site["id"])
        self.assertEqual(pos(unit), self.p)
        self.assertEqual(unit["kind"], "core")
        self.assertEqual(self.base["credit"], 203)
        self.assertEqual(self.site["credit"], 147)
        self.assertEqual(self.site["chips"], 2)
        with self.assertRaisesRegex(Invalid, "occupied"):
            game.run(dict(op="build", kind="wall", x=self.p[0], y=self.p[1]))

    def test_worker_and_guard_cannot_settle_but_yield_the_site_without_losing_cargo(self):
        worker = self.game.add("worker", self.p, "0,0")
        worker.update(cargo=4, material="wood")
        guard = self.game.add("guard", (13, 1), "0,0")
        freighter = self.game.add("freighter", (12, 0), "0,0")
        for u in (worker, guard, freighter):
            with self.assertRaisesRegex(Invalid, "survey"):
                self.game.command({**self.cmd, "id": u["id"]})
        ship = self.game.add("colonist", (14, 1), "0,0")
        cmd = {**self.cmd, "id": ship["id"]}
        for stock, err in [
            ({"wood": 1}, "needCargo"),
            ({"wood": 6, "alloy": 2, "credit": 112}, "startFunds"),
        ]:
            ship["freight"] = stock
            before = deepcopy(self.g)
            with self.assertRaisesRegex(Invalid, err):
                self.game.command(cmd)
            self.assertEqual(self.g, before)
        ship["freight"] = {"wood": 6, "credit": 125, "alloy": 2}
        self.game.run(cmd)
        self.assertEqual((worker["home"], worker["cargo"], guard["fuel"]), ("0,0", 4, 48))
        self.assertEqual(dist(pos(worker), self.p), 1)
        self.assertEqual(len(self.game.units), len(self.game.at))
        self.game.advance(TIMES["core"])
        self.assertEqual(self.site["credit"], 80)
        self.assertEqual(self.site["chips"], 0)

    def test_never_displace_a_hostile_or_pay_for_a_blocked_site(self):
        enemy = self.game.add("raider", self.p, "0,0", side="wild")
        ship = self.game.add("colonist", (13, 1), "0,0")
        ship["freight"] = {"wood": 6, "credit": 125, "alloy": 2}
        cmd = {**self.cmd, "id": ship["id"]}
        with self.assertRaisesRegex(Invalid, "occupied"):
            self.game.run(cmd)
        self.game.remove(enemy)
        self.game.add("guard", self.p, "0,0")
        for p in neighbors(self.p):
            self.game.add("worker", p, "0,0")
        before = deepcopy(self.g)
        with self.assertRaisesRegex(Invalid, "siteBlocked"):
            self.game.command(cmd)
        self.assertEqual(before, self.g)


class Logistics(unittest.TestCase):
    def setUp(self):
        self.g = fresh(seed=3)
        self.game = Game(self.g)
        self.home = self.g["rooms"]["0,0"]
        self.game.remove(self.g["units"]["2"])
        self.w = self.game.add("worker", (2, 0), "0,0", "miner")
        self.w.update(fuel=2, cargo=64, material="credit")
        self.cmd = dict(op="supply", id=self.w["id"])

    def test_blocked_short_route_saves_reserve_and_retries(self):
        blocker = self.game.add("guard", (1, 0), "0,0")
        self.game.advance(2)
        self.assertEqual((self.w["status"], self.w["fuel"]), ("trafficWait", 2))
        self.game.run(dict(op="order", id=blocker["id"], action="move", x=1, y=1))
        self.game.advance(3)
        self.assertEqual(self.w["cargo"], 0)
        self.assertEqual(self.g["stats"]["income"], 64)
        self.assertEqual(self.w["fuel"], FULL)

    def test_parked_creep_cannot_starve_a_legal_return_detour(self):
        blocker = self.game.add("guard", (1, 0), "0,0")
        self.home["credit"] = 0
        for _ in range(16):
            self.game.step()
            self.assertNotEqual(pos(self.w), pos(blocker))
            if not self.w["cargo"]:
                break
        self.assertEqual(self.g["stats"]["income"], 64)
        self.assertEqual(self.w["fuel"], FULL)
        self.assertEqual(self.home["credit"] + self.w["fuel"], 63)

    def test_full_source_store_does_not_cancel_return(self):
        self.home["credit"] = 9999
        self.w.update(fuel=0, cargo=0, material="")
        self.game.advance(4)
        self.assertEqual(dist(pos(self.w), pos(self.home)), 1)

    def test_pay_for_affordable_detour_or_once_only_supply_from_home(self):
        self.game.add("guard", (1, 0), "0,0")
        before = self.home["credit"]
        self.assertEqual(self.game.run(self.cmd), 46)
        with self.assertRaisesRegex(Invalid, "full"):
            self.game.run(self.cmd)
        self.assertEqual(self.home["credit"], before - 46)
        self.game.advance(4)
        self.assertEqual(self.w["cargo"], 0)
        self.assertEqual(self.home["credit"], before - 46 + 64 - 4)
        with self.assertRaisesRegex(Invalid, "wrongKind"):
            self.game.run(dict(op="supply", id="1"))

    def test_no_cash_tow_never_crosses_a_wall_or_mints_fuel(self):
        self.game.add("wall", (1, 0), "0,0")
        self.w.update(fuel=0)
        self.home.update(credit=0)
        with self.assertRaisesRegex(Invalid, "needCredit"):
            self.game.run(self.cmd)
        self.game.advance(3)
        self.assertEqual((pos(self.w), self.w["status"]), ((2, 0), "towing"))
        for _ in range(9):
            self.game.step()
            self.assertNotEqual(pos(self.w), (1, 0))
            self.assertEqual(self.w["fuel"], 0)
        self.assertEqual(dist(pos(self.w), pos(self.home)), 1)
        self.game.step()
        self.assertEqual(self.home["credit"] + self.w["fuel"], 63)
        self.assertEqual(self.w["cargo"], 0)

    def test_full_dock_is_not_a_wallet_error(self):
        for p in neighbors(pos(self.home)):
            self.game.add("guard", p, "0,0")
        self.game.step()
        self.assertEqual(self.w["status"], "trafficWait")
        self.assertEqual(self.w["fuel"], 2)
        for p in neighbors(pos(self.home)):
            self.game.remove(self.game.at[p])
            self.game.add("wall", p, "0,0")
        self.game.step()
        self.assertEqual(self.w["status"], "noPath")
        self.game.remove(self.game.at[(1, 0)])
        self.game.advance(2)
        self.assertEqual(self.w["cargo"], 0)

    def test_no_outbound_trip_on_emergency_power(self):
        self.w.update(fuel=0, cargo=0, material="")
        with self.assertRaisesRegex(Invalid, "reserve"):
            self.game.run(dict(op="order", id=self.w["id"], action="move", x=2, y=1))
        self.game.advance(5)
        self.assertEqual(dist(pos(self.w), pos(self.home)), 1)
        self.assertEqual(self.w["fuel"], FULL)
