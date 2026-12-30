"""Slot backups must survive migration without replacing the destination collection."""

import json
import unittest
from copy import deepcopy

from ordiva.backup import MAX_BYTES, export_save, restore_save
from ordiva.cards import PRESETS, Invalid
from ordiva.session import apply, initial, request


class SaveTransferTest(unittest.TestCase):
    def test_round_trip_and_continue_in_all_modes(self):
        for mode in ("tutorial", "peaceful", "frontier"):
            with self.subTest(mode=mode):
                book = initial()
                request(book, dict(op="new", mode=mode, slot=1, seed=3, rev=0))
                if mode != "tutorial":
                    request(book, dict(op="build", x=1, y=0, kind="worker", card="miner", rev=1))
                    request(book, dict(op="away", enabled=True, rev=2))
                request(book, dict(op="tick", count=7, rev=book["rev"]))
                request(book, dict(op="switch", slot=0, rev=book["rev"]))
                before = deepcopy(book)
                text = request(book, dict(op="export", slot=1, rev=book["rev"]))["result"]
                self.assertEqual(book, before)
                self.assertNotIn("saves", json.loads(text))
                self.assertNotIn("library", json.loads(text)["world"])
                other = initial()
                response = request(other, dict(op="restore", slot=3, text=text, rev=0), now=999)
                self.assertEqual(response["slot"], "3")
                self.assertEqual(other["savedAt"]["3"], 999)
                self.assertEqual(response["away"], mode != "tutorial")
                self.assertEqual(json.loads(export_save(other, "3")), json.loads(text))
                request(book, dict(op="switch", slot=1, rev=book["rev"]))
                for save in (book, other):
                    request(save, dict(op="tick", count=20, rev=save["rev"]))
                self.assertEqual(
                    json.loads(export_save(other, "3")), json.loads(export_save(book, "1"))
                )

    def test_custom_deck_merge_remaps_ports_and_preserves_existing_cards(self):
        a, b = initial(), initial()
        for name, book in (("A", a), ("B", b)):
            key = request(
                book, dict(op="register", card={**PRESETS["miner"], "name": name}, rev=0)
            )["result"]
            request(book, dict(op="load", id="2", port=0, card=key, rev=1))
        old = deepcopy(b["saves"]["0"])
        text = export_save(a, "0")
        for i in (1, 2):
            request(b, dict(op="restore", text=text, slot=i, rev=b["rev"]))
            k = b["saves"][str(i)]["units"]["2"]["cards"][0]
            self.assertNotEqual(k, key)
            self.assertEqual(b["cards"][k]["name"], "A")
            self.assertEqual(len(b["cards"]), 2)
            self.assertEqual(b["saves"]["0"], old)
        full = {f"user{i + len(PRESETS)}": {**PRESETS["miner"], "name": str(i)} for i in range(80)}
        with self.assertRaisesRegex(Invalid, "deckFull"):
            restore_save(text, full)

    def test_invalid_backup_rejected_before_slot_or_cards_change(self):
        book = initial()
        copy = deepcopy(book)
        raw = export_save(book, "0")
        bad_texts = [
            "{",
            "null",
            raw.replace('"version":1', '"version":1,"version":1', 1),
            " " * (MAX_BYTES + 1),
        ]
        for edit in (
            lambda w: w["rooms"]["0,0"].update(credit=10000),
            lambda w: w["rooms"]["0,0"].update(core="2"),
            lambda w: w["units"]["2"].update(x=w["rooms"]["0,0"]["x"]),
            lambda w: w["units"]["2"].update(cards=["sentry", None, None]),
            lambda w: w["units"]["2"].update(order={"action": "unsafe"}),
            lambda w: w.update(state=[], tick=-5),
            lambda w: w.update(seen=["0,61"]),
            lambda w: w.update(library={"unsafe": {}}),
        ):
            p = json.loads(raw)
            edit(p["world"])
            bad_texts.append(json.dumps(p))
        for text in bad_texts:
            with self.assertRaisesRegex(Invalid, "badSave"):
                request(book, dict(op="restore", slot=0, text=text, overwrite=True, rev=0))
            self.assertEqual(book, copy)
        with self.assertRaisesRegex(Invalid, "confirm"):
            request(book, dict(op="restore", slot=0, text=raw, rev=0))
        self.assertEqual(book, copy)

    def test_browser_worker_export_read_only_and_restore_requires_current_revision(self):
        serialized = json.dumps(initial())
        reply = json.loads(apply(serialized, json.dumps(dict(op="export", slot=0, rev=0))))
        self.assertIsNone(reply["next"])
        restore = dict(op="restore", slot=1, text=reply["data"]["result"], rev=1)
        self.assertEqual(json.loads(apply(serialized, json.dumps(restore))), {"error": "stale"})
        restore["rev"] = 0
        self.assertEqual(json.loads(apply(serialized, json.dumps(restore)))["next"]["slot"], "1")
