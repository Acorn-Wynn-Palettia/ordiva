"""Use two real loopback HTTP listeners. Never bind a network adapter in tests."""

import json
import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from ordiva.cards import Invalid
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
        self.directory = Path(tmp.name)
        self.host = server.server_port
        self.storage = server.storage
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
        conn = (
            HTTPSConnection("127.0.0.1", port, timeout=4, context=self.tls)
            if guest and hasattr(self, "tls")
            else HTTPConnection("127.0.0.1", port, timeout=4)
        )
        try:
            h = {
                "Content-Type": "application/json",
                "Origin": f"{'https' if isinstance(conn, HTTPSConnection) else 'http'}://127.0.0.1:{port}",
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

    def start(self, duel=False):
        data = self.post("lanStart", ip="127.0.0.1", rev=self.post("read")["rev"])
        self.visitor = urlsplit(data["lan"]["url"]).port
        code = data["lan"]["code"]
        self.assertEqual(
            self.post("read", guest=True, auth=False),
            {"needsInvite": True, **({"duel": True} if duel else {})},
        )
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
        self.post(
            "batch", guest=True, ids=["1"], kind="worker", card=self.card, rev=2, expected=400
        )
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

    def test_inflight_sync_after_stop_cannot_rejoin_a_closed_or_replaced_room(self):
        self.start()
        previous = self.storage.coop.server
        token = self.seat
        self.post("lanStop")
        with self.assertRaisesRegex(Invalid, "lanGone"):
            self.storage.handle({"op": "sync", "rev": 2}, previous, token)
        self.start()
        with self.assertRaisesRegex(Invalid, "lanGone"):
            self.storage.handle({"op": "sync", "rev": 2}, previous, token)
        self.assertEqual(
            self.post("sync", guest=True, headers={"X-Ordiva-Seat": token}, expected=400)["error"],
            "lanGone",
        )
        self.assertIsNone(self.post("sync", guest=True, rev=2))
        self.post("lanStop")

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

    def test_duel_guest_can_fund_only_its_own_fabricator(self):
        self.post("new", mode="duel", slot=2, seed=3, rev=2)
        self.start(duel=True)
        self.post("chips", room="-1,0", auto=True, guest=True, rev=3, expected=400)
        worker = self.post("build", kind="worker", x=13, y=0, card="logger", guest=True, rev=3)
        tick = self.post("tick", count=12, rev=worker["rev"])
        before = self.post("read", guest=True)["world"]["rooms"]["1,0"]
        cmd = dict(room="1,0", guest=True, rev=tick["rev"])
        job = self.post("chips", **cmd)
        queued = job["world"]["rooms"]["1,0"]
        self.assertEqual(queued["credit"], before["credit"] - 48)
        self.assertEqual(queued["wood"], before["wood"] - 2)
        self.assertEqual((queued["chips"], queued["chipTicks"]), (12, 24))
        self.post("chips", **cmd, expected=409)
        self.assertEqual(
            self.post("chips", room="1,0", guest=True, rev=job["rev"], expected=400)["error"],
            "chipBusy",
        )
        host = self.post("tick", count=24, rev=job["rev"])
        self.assertEqual(host["world"]["rooms"]["1,0"]["chips"], 0)
        self.assertEqual(host["world"]["rooms"]["-1,0"]["chips"], 14)
        self.assertFalse(host["world"]["rooms"]["-1,0"]["autoChips"])
        done = self.post("sync", guest=True, rev=job["rev"])["world"]["rooms"]["1,0"]
        self.assertEqual((done["chips"], done["chipTicks"]), (14, 0))

    def test_lan_duel_separate_authority_and_real_victory(self):
        self.post("new", mode="duel", slot=2, seed=5, rev=2)
        self.assertEqual(self.post("tick", rev=3, expected=400)["error"], "awaitGuest")
        self.start(duel=True)
        host = self.post("read")
        guest = self.post("read", guest=True)
        self.assertEqual(host["world"]["capital"], "-1,0")
        self.assertEqual(guest["world"]["capital"], "1,0")
        self.assertNotIn("opponent", guest["world"])
        self.assertNotIn(self.card, guest["world"]["library"])
        self.assertNotIn("1", guest["world"]["units"])
        self.assertEqual(guest["world"]["rooms"]["-1,0"]["credit"], 0)
        self.assertNotIn("2", host["world"]["units"])
        for command in (
            dict(op="scrap", id="1"),
            dict(op="load", id="1", card="care", port=0),
            dict(op="chips", room="-1,0"),
            dict(op="build", x=-13, y=0, kind="worker"),
            dict(op="recipe", room="-1,0", name="glass", value=5, wood=1, credit=2),
            dict(op="tick"),
            dict(op="export", slot=2),
            dict(op="host"),
        ):
            self.post(**command, guest=True, expected=400, rev=3, side="me")
        self.post("export", slot=2, rev=3, expected=400)
        self.assertEqual(host, self.post("read"))
        # Simultaneous edits of independent teams do not race the shared revision.
        self.post("load", id="1", card="care", port=1, rev=3)
        g = self.post("build", x=13, y=0, kind="worker", card="logger", rev=3, guest=True)
        self.assertEqual(g["world"]["rooms"]["1,0"]["chips"], 12)
        self.assertEqual(self.post("read")["world"]["stats"]["spent"], 0)
        self.post("build", x=14, y=0, kind="worker", rev=3, guest=True, expected=409)

        def advance_to(tick):
            nonlocal g
            current = g["world"]["tick"]
            while current < tick:
                self.post("tick", rev=g["rev"], count=min(tick - current, 48))
                g = self.post("read", guest=True)
                current = g["world"]["tick"]

        def play(op, **fields):
            nonlocal g
            g = self.post(op, guest=True, rev=g["rev"], **fields)
            return g["result"]

        play("build", x=14, y=-1, kind="worker", card="miner")
        advance_to(16)
        self.assertGreaterEqual(g["world"]["rooms"]["1,0"]["wood"], 6)
        play("build", x=16, y=1, kind="forge", card="foundry")
        advance_to(66)
        play("build", x=8, y=1, kind="beacon")
        play("build", x=13, y=1, kind="barracks")
        ship = play("build", x=11, y=0, kind="colonist")
        advance_to(102)
        for preset in ("metal", "funds"):
            play("loadCargo", id=ship, room="1,0", preset=preset)
        play("order", action="move", id=ship, x=0, y=1)
        advance_to(127)
        play("expand", id=ship, room="0,0")
        advance_to(139)
        self.assertEqual(g["world"]["rooms"]["0,0"]["chips"], 0)
        play("build", x=-6, y=-1, kind="beacon")
        advance_to(160)
        one = play("build", kind="guard", x=11, y=1, card="patrol")
        advance_to(168)
        two = play("build", kind="guard", x=12, y=0, card="patrol")
        advance_to(176)
        for uid in (one, two):
            play("order", action="assault", id=uid, x=-14, y=0)
        host = self.post("tick", rev=g["rev"], count=24)
        enemies = [u for u in host["world"]["units"].values() if u["side"] == "enemy"]
        self.assertTrue(enemies)
        for u in enemies:
            self.assertFalse(any(u["cards"]))
            self.assertFalse(u["trace"])
            self.assertNotIn("order", u)
        result = self.post("tick", rev=host["rev"], count=40)
        self.assertEqual(result["world"]["state"], "lost")
        self.assertFalse(result["world"]["rooms"]["-1,0"]["core"])
        winner = self.post("sync", guest=True, rev=host["rev"])
        self.assertEqual(winner["world"]["state"], "won")
        self.assertEqual(winner["world"]["stats"]["kills"], 1)
        self.post("lanStop")
        self.post("tick", rev=result["rev"], expected=400)

    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def test_public_proxy_authority_origin_and_no_cleartext_network_bind(self):
        self.visitor = self.free_port()
        opts = dict(
            rev=2,
            transport="proxy",
            port=self.visitor,
            ip="127.0.0.1",
            endpoint="IsLe.example.test:443",
        )
        for edit in (
            dict(ip="192.168.0.12"),
            dict(ip="0.0.0.0"),
            dict(port=0),
            dict(port=65536),
            dict(endpoint="https://host:44/path"),
            dict(endpoint="bad@isle.example.test"),
            dict(endpoint="0.0.0.0"),
            dict(endpoint="isle.example.test:44#key"),
            dict(transport="http"),
        ):
            self.post("lanStart", expected=400, **{**opts, **edit})
        with patch.dict(os.environ, {"ORDIVA_TLS_CERT": "", "ORDIVA_TLS_KEY": ""}):
            self.assertEqual(
                self.post("lanStart", expected=400, **{**opts, "transport": "tls"})["error"],
                "tlsRequired",
            )
        data = self.post("lanStart", **opts)
        self.assertEqual(data["lan"]["url"], "https://isle.example.test/")
        headers = {"Host": "isle.example.test", "Origin": "https://isle.example.test"}
        for wrong in (
            {"Host": "example.test"},
            {"Origin": "http://isle.example.test"},
            {"Host": "127.0.0.1", "X-Forwarded-Host": "isle.example.test"},
        ):
            self.post("read", guest=True, auth=False, expected=403, headers={**headers, **wrong})
        self.seat = self.post(
            "join", code=data["lan"]["code"], guest=True, auth=False, headers=headers
        )["seat"]
        guest = self.post(
            "build", guest=True, rev=2, headers=headers, kind="worker", x=1, y=0, card="miner"
        )
        self.assertTrue(guest["lan"]["internet"])
        self.assertEqual(guest["world"]["units"], self.post("read")["world"]["units"])
        self.post("lanStop")

    @unittest.skipUnless(
        shutil.which("openssl"), "requires the OpenSSL CLI for a temporary certificate"
    )
    def test_direct_https_encrypted_guest_and_no_plaintext_fallback(self):
        self.visitor = self.free_port()
        cert, key = [str(self.directory / f) for f in ("tls.crt", "tls.key")]
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-keyout",
                key,
                "-out",
                cert,
                "-subj",
                "/CN=127.0.0.1",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
            ],
            check=True,
            capture_output=True,
        )
        self.tls = ssl.create_default_context(cafile=cert)
        endpoint = f"127.0.0.1:{self.visitor}"
        with patch.dict(os.environ, {"ORDIVA_TLS_CERT": cert, "ORDIVA_TLS_KEY": key}):
            data = self.post(
                "lanStart",
                rev=2,
                transport="tls",
                endpoint=endpoint,
                ip="127.0.0.1",
                port=self.visitor,
            )
        self.assertEqual(data["lan"]["url"], f"https://{endpoint}/")
        self.assertEqual(len(data["lan"]["code"]), 24)
        with closing(HTTPConnection("127.0.0.1", self.visitor, timeout=4)) as conn:
            with self.assertRaises(OSError):
                conn.request("GET", "/health")
                conn.getresponse()
        self.seat = self.post("join", code=data["lan"]["code"], guest=True, auth=False)["seat"]
        self.post("join", code=data["lan"]["code"], guest=True, auth=False, expected=400)
        self.post("read", guest=True, headers={"Origin": "https://different.test"}, expected=403)
        self.post("host", guest=True, expected=400)
        self.post("build", guest=True, rev=2, x=1, y=0, kind="worker", card="miner")
        host = self.post("tick", rev=3, count=6)
        self.assertEqual(
            self.post("sync", guest=True, rev=3)["world"]["units"], host["world"]["units"]
        )
        self.post("lanStop")
        with self.assertRaises(OSError):
            self.post("read", guest=True)

    def test_duel_disconnect_pauses_clock_and_reconnect_restores_same_seat(self):
        self.post("new", mode="duel", slot=2, seed=3, rev=2)
        self.start(duel=True)
        # Advance the test clock without sleeping or disconnecting other players.
        import time

        later = time.monotonic() + 21
        with patch("ordiva.lan.time.monotonic", return_value=later):
            self.assertFalse(self.post("sync", rev=3, joined=True)["lan"]["joined"])
            self.assertEqual(self.post("tick", rev=3, expected=400)["error"], "awaitGuest")
            self.assertEqual(self.post("read", guest=True)["world"]["capital"], "1,0")
            self.assertTrue(self.post("read")["lan"]["joined"])
            self.assertEqual(self.post("tick", rev=3)["world"]["tick"], 1)
            self.post("lanStop")
        self.post("tick", rev=4, expected=400)
