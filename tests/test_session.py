import json
import tempfile
import unittest
from pathlib import Path

from ordiva.cards import Invalid
from ordiva.server import Storage
from ordiva.session import apply, initial, request


class SaveTest(unittest.TestCase):
    def test_save_and_reopen_rollback_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "data.sqlite"
            store = Storage(path)
            read = {"op": "read"}
            before = store.handle(read)
            with self.assertRaises(Invalid):
                store.handle({"op": "build", "rev": 0, "x": 0, "y": 0, "kind": "wall"})
            self.assertEqual(store.handle(read), before)
            store.handle({"op": "tick", "rev": 0, "count": 9})
            with self.assertRaisesRegex(Invalid, "stale"):
                store.handle({"op": "tick", "rev": 0})
            after = Storage(path).handle(read)
            self.assertEqual(after["world"]["tick"], 9)
            self.assertGreater(after["world"]["stats"]["income"], 0)

    def test_slot_and_card_isolation(self):
        book = initial()
        card = dict(name="Rest", target="worker", rules=[{"when": "always", "n": 0, "do": "wait"}])
        key = request(book, dict(op="register", rev=0, card=card))["result"]
        request(book, dict(op="tick", count=10, rev=1))
        g = request(book, dict(op="new", mode="peaceful", seed=6, slot=1, rev=2))["world"]
        self.assertIn(key, g["library"])
        self.assertLess(len(g["tiles"]), 120)
        self.assertEqual(g["tick"], 0)
        request(book, dict(op="away", rev=3, enabled=True), now=100)
        self.assertEqual(request(book, dict(op="wake", rev=4), now=900)["result"], 300)
        restored = request(book, dict(op="switch", slot=0, rev=5))
        self.assertEqual(restored["world"]["tick"], 10)
        with self.assertRaisesRegex(Invalid, "confirm"):
            request(book, dict(op="new", rev=6, mode="tutorial", slot=1, seed=4))

    def test_browser_bridge_same_result(self):
        read = json.loads(apply("", '{"op":"read"}'))
        data = json.loads(apply(json.dumps(read["next"]), '{"op":"tick","rev":0,"count":12}'))
        direct = request(initial(), dict(op="tick", rev=0, count=12))
        self.assertEqual(data["data"]["world"], json.loads(json.dumps(direct["world"])))
        conflict = json.loads(apply(json.dumps(data["next"]), '{"op":"tick","rev":0}'))
        self.assertEqual(conflict, {"error": "stale"})
