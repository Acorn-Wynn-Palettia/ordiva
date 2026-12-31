"""Exercise the actual loopback API. No credentials or remote model needed."""

import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from pathlib import Path

from ordiva.server import create_server


class BrowserOrigin(unittest.TestCase):
    def test_default_launch_reuses_origin_and_honors_port_overrides(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data" / "world.sqlite"
            with create_server(None, path) as first:
                origin = first.origin
                self.assertTrue(origin.startswith("http://127.0.0.1:"))
                with create_server(None, path) as second:
                    self.assertNotEqual(second.origin, origin)
            with create_server(0, path):
                pass
            with create_server(None, path) as after:
                self.assertEqual(after.origin, origin)


class DesktopAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.server = create_server(0, Path(cls.temp.name) / "test.sqlite")
        cls.port = cls.server.server_port
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join(timeout=5)
        cls.server.server_close()
        cls.temp.cleanup()

    def post(self, cmd, **headers):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(
                "POST",
                "/api/play",
                json.dumps(cmd),
                headers={
                    "Content-Type": "application/json",
                    "X-Ordiva": "1",
                    "Origin": f"http://127.0.0.1:{self.port}",
                    **headers,
                },
            )
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_require_same_origin_and_client_header(self):
        for override in (
            {"Origin": "https://example.invalid"},
            {"Host": "example.invalid"},
            {"X-Ordiva": ""},
        ):
            self.assertEqual(self.post({"op": "read"}, **override)[0], 403)
        code, reply = self.post({"op": "read"})
        self.assertEqual(code, 200)
        self.assertEqual(set(reply["host"]), {"fee", "tokens", "enabled"})

    def test_concurrent_updates_do_not_overwrite(self):
        before = self.post({"op": "read"})[1]
        cmd = {"op": "tick", "rev": before["rev"]}
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = sorted(r[0] for r in pool.map(self.post, [cmd, cmd]))
        self.assertEqual(statuses, [200, 409])
        after = self.post({"op": "read"})[1]
        self.assertEqual(after["world"]["tick"], before["world"]["tick"] + 1)
        self.assertEqual(after["rev"], before["rev"] + 1)
