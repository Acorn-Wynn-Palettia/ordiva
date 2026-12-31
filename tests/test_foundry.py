import json
import unittest
from copy import deepcopy

from ordiva.cards import Invalid, parse
from ordiva.game import Game
from ordiva.world import TIMES, fresh

GLASS = {
    "name": "Keep glass",
    "target": "forge",
    "rules": [
        {"when": "lowCustom", "n": 2, "do": "make", "recipe": "日光玻璃"},
        {"when": "always", "n": 0, "do": "wait"},
    ],
}


class FoundryTest(unittest.TestCase):
    def setUp(self):
        self.g = fresh("peaceful", 3)
        self.sim = Game(self.g)
        self.sim.observe()
        self.room = self.g["rooms"]["0,0"]
        self.room.update(wood=10, alloy=3)
        self.forge = self.sim.run(dict(op="build", x=1, y=0, kind="forge"))
        self.sim.advance(TIMES["forge"])
        self.sim.run(dict(op="recipe", room="0,0", name="日光玻璃", value=14, credit=10, wood=1))

    def install(self, card=GLASS, slot=0):
        key = self.sim.run(dict(op="register", text=json.dumps(card, ensure_ascii=False)))
        self.sim.run(dict(op="load", id=self.forge, port=slot, card=key))
        return key

    def test_auto_refill_and_cooldown(self):
        f = self.g["units"][self.forge]
        chips = self.room["chips"]
        self.install()
        credit = self.room["credit"]
        self.sim.advance(6)
        self.assertEqual(self.room["custom"]["日光玻璃"], 1)
        with self.assertRaisesRegex(Invalid, "busy"):
            self.sim.command(dict(op="smelt", id=self.forge))
        self.sim.advance(25)
        self.assertEqual((self.room["custom"]["日光玻璃"], f["status"]), (2, "wait"))
        self.assertEqual(
            (self.room["credit"], self.room["wood"], self.room["alloy"]), (credit - 20, 6, 3)
        )
        self.sim.run(dict(op="recycle", room="0,0", name="日光玻璃"))
        self.sim.advance(1)
        self.assertEqual(self.room["custom"]["日光玻璃"], 2)
        self.assertEqual(self.room["chips"], chips - 2)
        self.assertEqual(self.g["stats"]["forged"], 0)

    def test_shortage_is_atomic_and_resumes_via_local_port(self):
        self.install(GLASS, 1)
        self.install(
            dict(target="forge", name="Line", rules=[dict(when="always", n=0, do="local1")])
        )
        self.room.update(wood=0)
        before = deepcopy(self.room)
        self.sim.advance(7)
        self.assertEqual(self.room, before)
        self.assertEqual(self.g["units"][self.forge]["status"], "needWood")
        self.room.update(wood=1)
        self.sim.advance(1)
        self.assertEqual(self.room["custom"]["日光玻璃"], 1)
        self.assertEqual(self.g["units"][self.forge]["trace"], [(self.forge, 0), (self.forge, 1)])

    def test_reject_invalid_and_foreign_recipes(self):
        for row in (
            {"when": "always", "n": 0, "do": "make"},
            {"when": "always", "n": 0, "do": "smelt", "recipe": "日光玻璃"},
            {"when": "always", "n": 0, "do": "make", "recipe": []},
            {"when": "always", "n": 0, "do": "make", "recipe": "日光玻璃", "credit": 0},
        ):
            with self.subTest(row=row), self.assertRaises(Invalid):
                parse(json.dumps({**GLASS, "rules": [row]}))
        with self.assertRaisesRegex(Invalid, "wrongKind"):
            self.install({**GLASS, "target": "worker"})
        with self.assertRaisesRegex(Invalid, "missingRecipe"):
            self.sim.run(
                dict(
                    op="register",
                    text=json.dumps(GLASS, ensure_ascii=False).replace("日光玻璃", "unknown"),
                )
            )
        self.g["library"]["user9"] = GLASS
        del self.g["blueprints"]["日光玻璃"]
        before = self.room["chips"]
        with self.assertRaisesRegex(Invalid, "missingRecipe"):
            self.sim.run(dict(op="load", id=self.forge, port=0, card="user9"))
        self.assertEqual(before, self.room["chips"])

    def test_output_is_local_and_does_not_exceed_storage(self):
        site = self.g["rooms"]["1,0"]
        site["core"] = self.sim.add("core", (site["x"], site["y"]), "1,0")["id"]
        site.update(credit=100, wood=2, chips=4)
        self.forge = self.sim.add("forge", (14, 0), "1,0")["id"]
        self.install({**GLASS, "rules": [dict(when="always", n=0, do="make", recipe="日光玻璃")]})
        site["custom"]["日光玻璃"] = 998
        self.sim.advance(13)
        self.assertEqual(site["custom"]["日光玻璃"], 999)
        self.assertEqual((site["credit"], site["wood"]), (90, 1))
        self.assertEqual(self.room["custom"], {})
