"""Use two real loopback HTTP listeners. Never bind a network adapter in tests."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlsplit

from ordiva.lan import allowed_address
from ordiva.server import create_server


class CoopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        server = create_server(0, Path(tmp.name) / "test.sqlite")
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.shutdown)
        self.host = server.server_port
        self.post("new", rev=0, mode="peaceful", slot=1, seed=3)
        card = {
            "name": "private",
            "target": "worker",
            "rules": [{"when": "always", "n": 0, "do": "mine"}],
        }
        self.card = self.post("register", rev=1, card=card)["result"]

    def post(
        self, op, *, guest=False, expected=200, auth=True, path="/api/play", headers=None, **cmd
    ):
        port = self.visitor if guest else self.host
        conn = HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            h = {
                "Content-Type": "application/json",
                "Origin": f"http://127.0.0.1:{port}",
                "X-Ordiva": "1",
            }
            if guest and auth:
                h["X-Ordiva-Seat"] = self.seat
            h.update(headers or {})
            conn.request("POST", path, json.dumps({"op": op, **cmd}), headers=h)
            res = conn.getresponse()
            data = json.loads(res.read())
            self.assertEqual(res.status, expected, op)
            return data
        finally:
            conn.close()

    def start(self):
        data = self.post("lanStart", ip="127.0.0.1", rev=self.post("read")["rev"])
        self.visitor = urlsplit(data["lan"]["url"]).port
        code = data["lan"]["code"]
        self.assertEqual(self.post("read", guest=True, auth=False), {"needsInvite": True})
        self.post("build", guest=True, auth=False, expected=400)
        self.post("join", code="wrong", guest=True, auth=False, expected=400)
        self.seat = self.post("join", guest=True, auth=False, code=code)["seat"]
        self.post("join", guest=True, auth=False, code=code, expected=400)
        self.assertIsNone(self.post("read")["lan"]["code"])

    def test_access_scope_and_revoke(self):
        for bad in ["0.0.0.0", "8.8.8.8", "::1", "127.1", "localhost", None]:
            self.assertFalse(allowed_address(bad))
            self.post("lanStart", ip=bad, rev=2, expected=400)
        self.assertTrue(allowed_address("192.168.1.20"))
        self.start()
        view = self.post("read", guest=True)
        self.assertTrue(view["lan"]["guest"])
        self.assertFalse(view["slots"])
        self.assertNotIn("host", view)
        self.assertNotIn(self.card, view["world"]["library"])
        self.assertNotIn(self.seat, json.dumps(view))
        for op in (
            "lanStart",
            "lanAddresses",
            "lanStop",
            "new",
            "switch",
            "export",
            "tick",
            "host",
            "register",
            "away",
            "wake",
            "scrap",
            "recipe",
        ):
            self.assertEqual(self.post(op, guest=True, expected=400, rev=2)["error"], "guestDenied")
        self.post("read", guest=True, headers={"Origin": "https://example.invalid"}, expected=403)
        self.post("restore", guest=True, rev=2, path="/api/restore", expected=403)
        self.post("load", guest=True, id="1", port=1, card=self.card, rev=2, expected=400)
        self.post("switch", slot=0, rev=2, expected=400)
        self.post("load", id="1", port=1, card=self.card, rev=2)
        self.assertIn(self.card, self.post("read", guest=True)["world"]["library"])
        self.assertNotIn(self.seat, self.post("export", slot=1, rev=3)["result"])
        self.post("lanStop")
        with self.assertRaises(OSError):
            self.post("read", guest=True)
        previous = self.seat
        self.start()
        self.post("read", guest=True, headers={"X-Ordiva-Seat": previous}, expected=400)
        self.post("lanStop")
        self.assertEqual(self.post("switch", slot=0, rev=3)["slot"], "0")

    def test_clock_and_edits_cross_once_without_duplication(self):
        self.start()
        self.assertTrue(self.post("sync", rev=2, joined=False)["lan"]["joined"])
        self.assertIsNone(self.post("sync", guest=True, rev=2))
        self.post("tick", rev=2, count=3)
        build = dict(guest=True, rev=2, kind="worker", x=1, y=0, card="miner")
        reply = self.post("build", **build)
        self.assertEqual(reply["world"]["tick"], 3)
        self.post("build", **build, expected=409)
        self.post("tick", rev=3, count=1)
        self.post("tick", rev=3, count=1, expected=409)
        host = self.post("read")
        visitor = self.post("sync", guest=True, rev=4)
        self.assertEqual(host["world"]["tick"], 4)
        self.assertEqual(visitor["world"]["units"], host["world"]["units"])
        self.assertEqual(len(host["world"]["units"]), 2)

    def test_restore_is_owner_only_with_separate_limit(self):
        text = self.post("export", rev=2, slot=1)["result"]
        self.post("restore", slot=2, text=text, rev=2, expected=400)
        self.post("read", path="/api/restore", expected=400)
        padded = text + " " * 40000
        self.post("register", text=padded, rev=2, expected=400)
        restored = self.post("restore", slot=2, text=padded, rev=2, path="/api/restore")
        self.assertEqual(restored["slot"], "2")
