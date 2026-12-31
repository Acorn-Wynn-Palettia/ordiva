"""One revocable guest seat, independent of transport and team assignment."""

import os
import re
import secrets
import socket
import ssl
import threading
import time
from collections import deque
from http.server import ThreadingHTTPServer
from ipaddress import IPv4Address, IPv4Network

from .cards import PRESETS, Invalid, check, integer

PRIVATE = tuple(IPv4Network(s) for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
GUEST_COMMANDS = {
    "read",
    "sync",
    "order",
    "build",
    "expand",
    "loadCargo",
    "unload",
    "attack",
    "load",
    "batch",
    "mode",
    "supply",
    "repair",
    "smelt",
    "chips",
    "make",
    "recycle",
}
DUEL_COMMANDS = GUEST_COMMANDS | {"register", "recipe", "scrap"}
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


def public_authority(endpoint):
    """Parse only a hostname/IPv4 and an optional external port. Do not resolve or dial it."""
    check(isinstance(endpoint, str) and endpoint.isascii(), "publicAddress")
    host, sep, port = endpoint.lower().partition(":")
    check(len(host) <= 253 and host, "publicAddress")
    try:
        ip = IPv4Address(host)
    except ValueError:
        labels = host.split(".")
        check(
            len(labels) >= 2
            and labels[-1][0:1].isalpha()
            and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", s) for s in labels),
            "publicAddress",
        )
    else:
        check(not ip.is_unspecified and not ip.is_multicast, "publicAddress")
    if sep:
        check(port.isdigit() and 1 <= len(port) <= 5 and 1 <= int(port) <= 65535, "publicAddress")
        if int(port) != 443:
            return f"{host}:{int(port)}"
    return host


def server_tls():
    cert, key = os.getenv("ORDIVA_TLS_CERT"), os.getenv("ORDIVA_TLS_KEY")
    check(cert and key, "tlsRequired")
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(cert, key, password=lambda: "")
    except (OSError, ValueError) as exc:
        raise Invalid("tlsRequired") from exc
    return ctx


class GuestServer(ThreadingHTTPServer):
    """Keep the accept loop responsive even when a TLS client stalls."""

    guest = True
    tls = None
    internet = False

    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(*args)

    def verify_request(self, request, client_address):
        return self.internet or allowed_address(client_address[0])

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        request.settimeout(10)
        try:
            super().process_request(request, client_address)
        except Exception:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()

    def finish_request(self, request, client_address):
        try:
            if self.tls:
                with self.tls.wrap_socket(request, server_side=True) as secured:
                    super().finish_request(secured, client_address)
                    # Flush error replies even if a rejected Origin left unread body bytes.
                    secured.shutdown(socket.SHUT_WR)
            else:
                super().finish_request(request, client_address)
        except OSError:
            # Closed sockets and failed handshakes carry no game authority.
            return


class Coop:
    """All seat checks and world edits share the same critical section."""

    def __init__(self):
        self.lock = threading.Lock()
        self.server = None
        self.seat = None
        self.code = None
        self.duel = False
        self.last_contact = 0.0

    @property
    def joined(self):
        return bool(self.seat) and (not self.duel or time.monotonic() - self.last_contact < 20)

    def start(self, cmd, storage, handler, book):
        check(self.server is None, "lanLocked")
        world = book["saves"][book["slot"]]
        check(world["mode"] != "tutorial" and world["state"] in ("playing", "endless"), "lanWorld")
        ip = cmd.get("ip")
        transport = cmd.get("transport", "lan")
        check(transport in ("lan", "tls", "proxy"), "publicAddress")
        port, authority, tls = 0, None, None
        if transport == "lan":
            check(allowed_address(ip), "lanAddress")
        else:
            port = cmd.get("port")
            check(integer(port, 1, 65535), "publicAddress")
            authority = public_authority(cmd.get("endpoint"))
            if transport == "proxy":
                # Only a local TLS terminator may reach the cleartext backend.
                check(ip == "127.0.0.1", "proxyLocal")
            else:
                check(isinstance(ip, str), "publicAddress")
                try:
                    addr = IPv4Address(ip)
                except ValueError as exc:
                    raise Invalid("publicAddress") from exc
                check(not addr.is_unspecified and not addr.is_multicast, "publicAddress")
                tls = server_tls()
        try:
            listener = GuestServer((ip, port), handler)
        except OSError as exc:
            raise Invalid("lanAddress" if not authority else "publicBind") from exc
        listener.storage = storage
        listener.tls = tls
        listener.internet = bool(authority)
        listener.authority = authority or f"{ip}:{listener.server_port}"
        listener.origin = ("https://" if authority else "http://") + listener.authority
        self.slot = book["slot"]
        self.duel = world["mode"] == "duel"
        self.last_tick = book["rev"]
        self.last_edit = {"me": book["rev"], "opponent": book["rev"]}
        self.attempts = deque()
        self.code = secrets.token_hex(12 if authority else 6).upper()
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
        return {
            "active": True,
            "internet": self.server.internet,
            "url": self.server.origin + "/",
            "code": self.code,
            "joined": self.joined,
        }

    def guest_request(self, source, token, cmd):
        # A request accepted just before shutdown may still be waiting on the
        # storage lock. That room is gone, so do not ask for a new code on it.
        check(self.server is source, "lanGone")
        if cmd["op"] == "read" and not token:
            return {"needsInvite": True, **({"duel": True} if self.duel else {})}
        if cmd["op"] == "join":
            now = time.monotonic()
            while self.attempts and self.attempts[0] <= now - 15:
                self.attempts.popleft()
            check(len(self.attempts) < 8, "inviteWait")
            self.attempts.append(now)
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
            self.last_contact = now
            return {"seat": self.seat}
        check(
            self.seat and token and token.isascii() and secrets.compare_digest(self.seat, token),
            ("duelInvite" if self.duel else "invite") if cmd["op"] == "read" else "lanGone",
        )
        check(cmd["op"] in (DUEL_COMMANDS if self.duel else GUEST_COMMANDS), "guestDenied")
        self.last_contact = time.monotonic()

    def prepare(self, book, cmd, guest, side):
        op = cmd["op"]
        check(self.slot == book["slot"] and op not in LOCKED, "lanLocked")
        if self.duel and op == "export":
            check(book["saves"][self.slot]["state"] in ("won", "lost"), "lanLocked")
        if (
            guest
            and not self.duel
            and op in ("load", "build", "batch")
            and cmd.get("card") is not None
        ):
            check(
                isinstance(cmd["card"], str)
                and cmd["card"] in public_cards(book["saves"][self.slot]),
                "guestDenied",
            )
        if op in ("read", "sync", "export"):
            return cmd
        # A tick may cross a player edit, and vice versa. Never replay a tick
        # across another tick or accept an edit based on an older player edit.
        floor = self.last_tick if op == "tick" else self.last_edit[side]
        check(type(cmd.get("rev")) is int and floor <= cmd["rev"] <= book["rev"], "stale")
        return {**cmd, "rev": book["rev"]}

    def committed(self, op, rev, side):
        if op == "tick":
            self.last_tick = rev
        else:
            self.last_edit[side] = rev

    def guest_view(self, data):
        world = data["world"]
        if not self.duel:
            keys = public_cards(world)
            world["library"] = {k: v for k, v in world["library"].items() if k in keys}
        return {
            **data,
            "slot": "0",
            "slots": [],
            "away": False,
            "lan": {"active": True, "guest": True, "internet": self.server.internet},
        }
