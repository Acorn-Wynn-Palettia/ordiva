"""Build a native bundle on its target OS or the portable browser edition."""

import argparse
import hashlib
import importlib.metadata
import os
import platform
import re
import shutil
import ssl
import subprocess
import sys
import sysconfig
from pathlib import Path

from portable import portable

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out"
BUILD = ROOT / "build"
WEB = ROOT / "web"
VERSION = re.search(r'VERSION = "(.+)"', (ROOT / "ordiva" / "__init__.py").read_text())[1]


def run(*args, cwd=ROOT):
    subprocess.run(args, check=True, cwd=cwd)


def notices(directory, is_web):
    target = directory / "licenses"
    target.mkdir(exist_ok=True)
    for name in [
        "react",
        "react-dom",
        "scheduler",
        "lucide-react",
        "@fontsource-variable/nunito",
        "@fontsource-variable/fredoka",
    ]:
        shutil.copyfile(
            WEB / "node_modules" / name / "LICENSE", target / (name.split("/")[-1] + ".txt")
        )
    for license_file in [
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE.txt",
    ]:
        if license_file.is_file():
            shutil.copyfile(license_file, target / "Python.txt")
            break
    else:
        raise RuntimeError("Python license was not found")
    if is_web:
        shutil.copyfile(ROOT / "licenses" / "MPL-2.0.txt", target / "MPL-2.0.txt")
        (target / "Pyodide.txt").write_text(
            "This edition redistributes unmodified Pyodide runtime files (MPL 2.0).\n"
            "Source and build system: https://github.com/pyodide/pyodide/tree/314.0.8\n"
            "Runtime distribution: https://www.npmjs.com/package/pyodide/v/314.0.8\n",
            encoding="utf-8",
        )
    else:
        dist = importlib.metadata.distribution("pyinstaller")
        license_file = next(p for p in dist.files if p.name == "COPYING.txt")
        shutil.copyfile(license_file.locate(), target / "PyInstaller.txt")
    shutil.copyfile(ROOT / "LICENSE", directory / "LICENSE")
    shutil.copyfile(ROOT / "docs" / "PLAY.md", directory / "PLAY.md")
    command = "Ordiva.html" if is_web else "Ordiva.exe" if sys.platform == "win32" else "./Ordiva"
    (directory / "START.txt").write_text(
        f"Ordiva · {VERSION}\n\n"
        f"完整解压后打开 {command}，按「开始运行」开启教程。操作说明见 PLAY.md。\n"
        f"Extract the entire archive, open {command}, then select Begin. See PLAY.md.\n"
        + (
            "Use a modern browser with WebAssembly and IndexedDB enabled. Browser storage is local.\n"
            if is_web
            else "The launcher opens your browser on 127.0.0.1. The _internal folder is required.\n"
        ),
        encoding="utf-8",
    )


def native(target):
    if target != platform.system().lower() or platform.machine().lower() not in ("x86_64", "amd64"):
        raise SystemExit("Build on a matching x86-64 host. Cross-compilation is not supported.")
    options = ["--windowed"] if target == "windows" else []
    # Managed Python distributions can require a public CA distrust list
    # alongside ssl.py even for a server context. Preserve that runtime policy
    # when freezing. Never collect the host's TLS certificate or private key.
    policy = Path(ssl.__file__).with_name("codex-rejected-cas.pem")
    if policy.is_file():
        options.extend(["--add-data", f"{policy}:."])
    run(
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        "Ordiva",
        "--noconfirm",
        "--onedir",
        "--clean",
        "--noupx",
        "--log-level",
        "WARN",
        "--distpath",
        str(BUILD / "native"),
        "--specpath",
        str(BUILD / "spec"),
        "--workpath",
        str(BUILD / "freeze"),
        "--add-data",
        str(WEB / "dist") + ":web/dist",
        *options,
        str(ROOT / "launcher.py"),
    )
    return BUILD / "native" / "Ordiva"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("target", choices=["web", "linux", "windows"])
    parser.add_argument("--skip-install", action="store_true", help="reuse an existing npm ci")
    args = parser.parse_args()
    if (
        os.getenv("GITHUB_REF_TYPE") == "tag"
        and os.getenv("GITHUB_REF_NAME") != "llm/gpt-py-react-v" + VERSION
    ):
        raise SystemExit("The release tag does not match the game version")
    is_web = args.target == "web"
    npm = shutil.which("npm")
    if not npm:
        raise SystemExit("Install Node.js 24 with npm")
    if not args.skip_install:
        run(npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund", cwd=WEB)
    run(npm, "run", "build:web" if is_web else "build", cwd=WEB)
    OUT.mkdir(exist_ok=True)
    if is_web:
        directory = BUILD / "web" / "Ordiva"
        portable(directory / "Ordiva.html")
    else:
        directory = native(args.target)
    notices(directory, is_web)
    name = "Ordiva-" + args.target + ("" if is_web else "-x86_64")
    archive = Path(
        shutil.make_archive(
            str(OUT / name),
            "gztar" if args.target == "linux" else "zip",
            root_dir=directory.parent,
            base_dir=directory.name,
        )
    )
    print(hashlib.sha256(archive.read_bytes()).hexdigest(), archive.name)


if __name__ == "__main__":
    main()
