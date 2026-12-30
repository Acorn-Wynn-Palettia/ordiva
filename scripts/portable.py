"""Inline the standalone Vite build for offline double-click use. No CDN."""

import base64
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "web" / "dist-web"


def encode(path):
    return base64.b64encode(path.read_bytes()).decode("ascii")


def portable(output):
    assets = DIST / "assets"
    html = (DIST / "index.html").read_text(encoding="utf-8")
    css = next(assets.glob("index-*.css")).read_text(encoding="utf-8")
    js = next(assets.glob("index-*.js")).read_text(encoding="utf-8")
    for font in assets.glob("*.woff2"):
        css = css.replace("./" + font.name, "data:font/woff2;base64," + encode(font))
    if ".woff2" in css:
        raise RuntimeError("Unbundled fonts in CSS")
    html = re.sub(r'<link rel="stylesheet"[^>]*>', lambda _: "<style>" + css + "</style>", html)
    files = {
        p.name: encode(p) for p in sorted((DIST / "python").iterdir()) if p.name != "worker.js"
    }
    script = (DIST / "python" / "worker.js").read_text(encoding="utf-8")
    if "</script" in js.lower() or "</script" in script.lower():
        raise RuntimeError("Unexpected script delimiter in build")
    scripts = (
        '<script type="application/json" id="runtime-files">'
        + json.dumps(files, separators=(",", ":"))
        + '</script><script type="text/plain" id="local-interpreter">'
        + script
        + '</script><script type="module">'
        + js
        + "</script>"
    )
    html = re.sub(r'<script type="module"[^>]*></script>', lambda _: scripts, html)
    html = html.replace("./isle.svg", "data:image/svg+xml;base64," + encode(DIST / "isle.svg"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    portable(ROOT / "out" / "Ordiva.html")
