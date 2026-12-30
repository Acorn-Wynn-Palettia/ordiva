"""One opt-in, trusted LAN companion for the desktop player's active world."""

import secrets
import socket
import threading
from http.server import ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network

from .cards import PRESETS, Invalid, check

PRIVATE = tuple(IPv4Network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
GUEST_COMMANDS = {
    "read",
    "sync",
    "order",
    "build",
    "expand",
    "attack",
    "load",
    "mode",
    "supply",
    "repair",
    "smelt",
    "chips",
    "make",
    "recycle",
}
LOCKED = {"new", "switch", "restore", "away", "wake"}


def allowed_address(ip):
    if type(ip) is not str:
        return False
    try:
        addr = IPv4Address(ip)
    except ValueError:
        return False
    return ip == "127.0.0.1" or any(addr in net for net in PRIVATE)


def addresses():
    # Only discover interfaces when the player opens the hosting panel.
    result = set()
    try:
        for item in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = item[4][0]
            if allowed_address(ip) and ip != "127.0.0.1":
                result.add(ip)
    except OSError:
        pass
    return sorted(result) + ["127.0.0.1"]


def public_cards(g):
    return set(PRESETS) | {
        k for u in g["units"].values() if u["side"] == "me" for k in u["cards"] if k
    }


class Coop:
    """All seat checks and world edits share the same critical section."""

    def __init__(self):
        self.lock = threading.Lock()
        self.server = None
        self.seat = None
        self.code = None

    def start(self, ip, storage, handler, book):
        check(self.server is None, "lanLocked")
        check(allowed_address(ip), "lanAddress")
        world = book["saves"][book["slot"]]
        check(world["mode"] != "tutorial" and world["state"] in ("playing", "endless"), "lanWorld")
        try:
            listener = ThreadingHTTPServer((ip, 0), handler)
        except OSError as exc:
            raise Invalid("lanAddress") from exc
        listener.storage = storage
        listener.guest = True
        self.slot = book["slot"]
        self.last_tick = self.last_edit = book["rev"]
        self.code = secrets.token_hex(6).upper()
        self.server = listener
        self.thread = threading.Thread(target=listener.serve_forever, args=(0.1,), daemon=True)
        self.thread.start()

    def stop(self):
        if self.server:
            server, self.server = self.server, None
            self.seat = self.code = None
            server.shutdown()
            self.thread.join()
            server.server_close()

    def info(self):
        if not self.server:
            return {"active": False}
        ip, port = self.server.server_address
        return {
            "active": True,
            "url": f"http://{ip}:{port}/",
            "code": self.code,
            "joined": bool(self.seat),
        }

    def guest_request(self, source, token, cmd):
        check(self.server is source, "invite")
        if cmd["op"] == "read" and not token:
            return {"needsInvite": True}
        if cmd["op"] == "join":
            code = cmd.get("code")
            check(
                self.code
                and isinstance(code, str)
                and code.isascii()
                and secrets.compare_digest(self.code, code.strip().upper()),
                "badInvite",
            )
            self.code = None
            self.seat = secrets.token_urlsafe(32)
            return {"seat": self.seat}
        check(
            self.seat and token and token.isascii() and secrets.compare_digest(self.seat, token),
            "invite",
        )
        check(cmd["op"] in GUEST_COMMANDS, "guestDenied")

    def prepare(self, book, cmd, guest):
        op = cmd["op"]
        check(self.slot == book["slot"] and op not in LOCKED, "lanLocked")
        if guest and op in ("load", "build") and cmd.get("card") is not None:
            check(
                isinstance(cmd["card"], str)
                and cmd["card"] in public_cards(book["saves"][self.slot]),
                "guestDenied",
            )
        if op in ("read", "sync", "export"):
            return cmd
        # A tick may cross a player edit, and vice versa. Never replay a tick
        # across another tick or accept an edit based on an older player edit.
        floor = self.last_tick if op == "tick" else self.last_edit
        check(type(cmd.get("rev")) is int and floor <= cmd["rev"] <= book["rev"], "stale")
        return {**cmd, "rev": book["rev"]}

    def committed(self, op, rev):
        if op == "tick":
            self.last_tick = rev
        else:
            self.last_edit = rev

    def guest_view(self, data):
        world = data["world"]
        keys = public_cards(world)
        world["library"] = {k: v for k, v in world["library"].items() if k in keys}
        return {
            **data,
            "slot": "0",
            "slots": [],
            "away": False,
            "lan": {"active": True, "guest": True},
        }
