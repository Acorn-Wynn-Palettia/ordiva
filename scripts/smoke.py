"""Verify the actual archive in a fresh directory, including save and reopen."""

import argparse
import contextlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@contextlib.contextmanager
def launcher(exe, saved):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}/"
    env = {k: v for k, v in os.environ.items() if not k.startswith("ORDIVA_HOST_")}
    with subprocess.Popen(
        [str(exe), "--no-browser", "--port", str(port), "--data", str(saved)],
        cwd=exe.parent,
        env=env,
    ) as proc:
        try:
            for _ in range(250):
                if proc.poll() is not None:
                    raise RuntimeError("Launcher exited during startup")
                try:
                    with urllib.request.urlopen(url + "health", timeout=1) as r:
                        if json.load(r).get("ready"):
                            break
                except OSError:
                    time.sleep(0.12)
            else:
                raise RuntimeError("Launcher did not start")
            yield url
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def command(url, **cmd):
    req = urllib.request.Request(
        url + "api/play",
        data=json.dumps(cmd).encode(),
        headers={"Content-Type": "application/json", "X-Ordiva": "1", "Origin": url[:-1]},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.load(r)


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("--browser", choices=["quick", "full"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ordiva-check-") as tmp:
        base = Path(tmp)
        if args.archive.name.endswith(".tar.gz"):
            with tarfile.open(args.archive) as archive:
                archive.extractall(base, filter="data")
        else:
            shutil.unpack_archive(args.archive, base)
        directory = base / "Ordiva"
        assert (directory / "PLAY.md").is_file()
        assert (directory / "licenses" / "react.txt").is_file()
        webpage = directory / "Ordiva.html"
        if webpage.is_file():
            assert webpage.stat().st_size > 1000000
            if not args.browser:
                raise SystemExit("Use --browser quick or --browser full to run the web edition")
            from browser_test import run as browser_test

            browser_test(
                webpage.as_uri(),
                ROOT / "out" / "browser",
                args.browser == "full",
                True,
                desktop=False,
            )
            return
        exe = directory / ("Ordiva.exe" if sys.platform == "win32" else "Ordiva")
        with launcher(exe, base / "save") as url:
            with urllib.request.urlopen(url, timeout=10) as r:
                page = r.read().decode()
            scripts = re.findall(r'src="(\./assets/[^"]+\.js)"', page)
            assert len(scripts) == 1
            with urllib.request.urlopen(url + scripts[0][2:], timeout=10) as r:
                assert r.status == 200 and len(r.read()) > 100000
            first = command(url, op="read")
            assert first["world"]["tick"] == 0
            changed = command(url, op="tick", count=12, rev=first["rev"])
            assert changed["world"]["stats"]["income"] > 0
        with launcher(exe, base / "save") as url:
            restored = command(url, op="read")
            assert restored["world"] == changed["world"]
        print("PASS extracted desktop launcher, local UI, Python tick and restart", flush=True)
        if args.browser:
            from browser_test import run as browser_test

            with launcher(exe, base / "play") as url:
                browser_test(
                    url, ROOT / "out" / "browser", args.browser == "full", True, desktop=True
                )


if __name__ == "__main__":
    run()
