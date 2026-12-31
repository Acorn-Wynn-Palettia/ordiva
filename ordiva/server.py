"""Desktop launcher with a loopback owner and an optional, restricted guest listener."""

import argparse
import json
import mimetypes
import os
import sqlite3
import sys
import threading
import time
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .backup import MAX_BYTES
from .cards import Invalid, check
from .game import Game
from .host import FEE, Host
from .lan import Coop, addresses
from .session import initial, load, request, state, storage

STATIC = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1])) / "web" / "dist"


def data_dir():
    override = os.environ.get("ORDIVA_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        return Path(os.environ["LOCALAPPDATA"]) / "Ordiva"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "ordiva"


class Storage:
    def __init__(self, path):
        self.path = path
        self.host = Host()
        self.coop = Coop()
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS session (id INTEGER PRIMARY KEY, book TEXT, spent INTEGER)"
            )
            conn.execute("INSERT OR IGNORE INTO session VALUES(1, ?, 0)", (json.dumps(initial()),))

    def handle(self, cmd, source=None, token=None):
        check(isinstance(cmd, dict) and isinstance(cmd.get("op"), str))
        op = cmd["op"]
        guest = source is not None
        if not guest and op == "lanAddresses":
            return {"addresses": addresses()}
        with closing(sqlite3.connect(self.path, timeout=10)) as db, db:
            if not guest and op == "host":
                with self.host.lock:
                    spent = db.execute("SELECT spent FROM session WHERE id=1").fetchone()[0]
                    check(self.host.enabled, "noHost")
                    check(self.host.info(spent)["tokens"] >= FEE, "noToken")
                    candidate = self.host.generate(cmd.get("prompt"), cmd.get("target"))
                    if candidate["target"] in ("forge", "freighter"):
                        latest = load(
                            db.execute("SELECT book FROM session WHERE id=1").fetchone()[0]
                        )
                        Game(latest["saves"][latest["slot"]]).check_card_context(candidate)
                    check(
                        db.execute(
                            "UPDATE session SET spent=spent+? WHERE id=1 AND spent+?<=?",
                            (FEE, FEE, self.host.limit),
                        ).rowcount
                        == 1,
                        "noToken",
                    )
                    db.commit()
                    return {"card": candidate, "host": self.host.info(spent + FEE)}
            coop = self.coop
            with coop.lock:
                if guest:
                    joined = coop.guest_request(source, token, cmd)
                    if joined:
                        return joined
                db.execute("BEGIN IMMEDIATE")
                raw, spent = db.execute("SELECT book, spent FROM session WHERE id=1").fetchone()
                book = load(raw)
                if op in ("lanStart", "lanStop"):
                    if op == "lanStart":
                        check(type(cmd.get("rev")) is int and cmd["rev"] == book["rev"], "stale")
                        coop.start(cmd, self, Handler, book)
                    else:
                        coop.stop()
                    return {**state(book), "host": self.host.info(spent), "lan": coop.info()}
                side = "opponent" if guest and coop.duel else "me"
                if coop.server:
                    cmd = coop.prepare(book, cmd, guest, side)
                if op == "sync":
                    if (
                        coop.server
                        and cmd.get("rev") == book["rev"]
                        and (guest or cmd.get("joined") == coop.joined)
                    ):
                        return None
                    cmd = {"op": "read"}
                result = request(book, cmd, side=side, joined=coop.joined)
                if op not in ("read", "sync", "export"):
                    data = json.dumps(storage(book), ensure_ascii=False, separators=(",", ":"))
                    db.execute("UPDATE session SET book=? WHERE id=1", (data,))
                    db.commit()
                    if coop.server:
                        coop.committed(op, book["rev"], side)
                if guest:
                    return coop.guest_view(result)
                return {**result, "host": self.host.info(spent), "lan": coop.info()}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # No request URLs or provider responses in launcher logs.
        return

    def reply(self, code, data, mime="application/json"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        connections = (
            "'self'" if self.server.guest else "'self' https: http://127.0.0.1:* http://localhost:*"
        )
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            f"connect-src {connections}; "
            "object-src 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        return self.headers.get_all("Host") == [self.server.authority]

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error": "denied"})
        url = urlsplit(self.path).path
        if url == "/health":
            return self.reply(200, {"ready": True})
        path = (STATIC / (url.lstrip("/") or "index.html")).resolve()
        if not path.is_relative_to(STATIC.resolve()) or not path.is_file():
            return self.reply(404, {"error": "missing"})
        self.reply(
            200,
            path.read_bytes(),
            {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}.get(path.suffix)
            or mimetypes.guess_type(path)[0]
            or "application/octet-stream",
        )

    def do_POST(self):
        origins = self.headers.get_all("Origin")
        if (
            not self.valid_host()
            or self.path not in ("/api/play", "/api/restore")
            or self.server.guest
            and self.path != "/api/play"
            or (origins or self.server.internet)
            and origins != [self.server.origin]
            or self.headers.get("Transfer-Encoding") is not None
            or len(self.headers.get_all("Content-Length", [])) != 1
            or self.headers.get("X-Ordiva") != "1"
            or self.headers.get_content_type() != "application/json"
        ):
            return self.reply(403, {"error": "denied"})
        self.server.last_seen = time.monotonic()
        try:
            size = int(self.headers.get("Content-Length", "0"))
            restore = self.path == "/api/restore"
            check(0 < size <= (2 * MAX_BYTES + 512 if restore else 32768))
            cmd = json.loads(self.rfile.read(size))
            check(isinstance(cmd, dict) and (cmd.get("op") == "restore") == restore)
            if isinstance(cmd, dict) and cmd.get("op") == "ping":
                return self.reply(200, {"ok": True})
            out = self.server.storage.handle(
                cmd, self.server if self.server.guest else None, self.headers.get("X-Ordiva-Seat")
            )
        except Invalid as e:
            return self.reply(409 if str(e) == "stale" else 400, {"error": str(e)})
        except (ValueError, TypeError, RecursionError):
            return self.reply(400, {"error": "invalid"})
        except (sqlite3.Error, OSError):
            return self.reply(500, {"error": "saveError"})
        self.reply(200, out)


class DesktopServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR can allow another live listener on the same port.
    allow_reuse_address = sys.platform != "win32"
    guest = False
    internet = False

    def server_close(self):
        if hasattr(self, "storage"):
            with self.storage.coop.lock:
                self.storage.coop.stop()
        super().server_close()


def _owner_listener(port, path):
    # Browser preferences are scoped to the origin, including the port. Remember
    # only the default loopback endpoint, never the player’s keys or guest socket.
    if port is not None:
        return DesktopServer(("127.0.0.1", port), Handler)
    hint = path.with_suffix(path.suffix + ".port")
    try:
        cached = int(hint.read_text(encoding="ascii"))
    except (OSError, ValueError):
        cached = 0
    if 1024 <= cached <= 65535:
        try:
            return DesktopServer(("127.0.0.1", cached), Handler)
        except OSError:
            # The usual origin may still be open. Don't overwrite its hint.
            return DesktopServer(("127.0.0.1", 0), Handler)
    server = DesktopServer(("127.0.0.1", 0), Handler)
    try:
        hint.write_text(str(server.server_port), encoding="ascii")
    except OSError:
        pass  # A missing preference hint must not prevent playing.
    return server


def create_server(port, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    server = _owner_listener(port, path)
    server.authority = f"127.0.0.1:{server.server_port}"
    server.origin = "http://" + server.authority
    server.storage = Storage(path)
    server.last_seen = time.monotonic()
    return server


def main():
    parser = argparse.ArgumentParser(description="Ordiva")
    parser.add_argument("--port", type=int, help="override local UI port, 0 for a random port")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--data", type=Path)
    args = parser.parse_args()
    if not (STATIC / "index.html").exists():
        raise SystemExit("Build the interface first: npm --prefix web run build")
    with create_server(args.port, (args.data or data_dir()) / "world.sqlite") as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        if sys.stdout:
            print(f"Ordiva  {url}", flush=True)
        if not args.no_browser:
            threading.Timer(0.3, webbrowser.open, args=(url,)).start()
        server.timeout = 1
        try:
            while args.no_browser or time.monotonic() - server.last_seen < 180:
                server.handle_request()
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()
