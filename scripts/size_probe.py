"""Repeatable, non-gating timings for the actual game. Run as python -m scripts.size_probe."""

import json
from math import ceil
from statistics import median
from time import perf_counter

from ordiva.backup import export_save, restore_save
from ordiva.game import Game
from ordiva.session import initial, load, request, storage
from ordiva.world import SIZES


def summary(ms):
    ordered = sorted(ms)
    p95 = ordered[ceil(0.95 * len(ms)) - 1]
    return f"n={len(ms)} median={median(ms):.2f} p95={p95:.2f} max={max(ms):.2f} ms"


def measure(size):
    # No grants. All three machines and the tower use production orders.
    book = initial()
    request(book, dict(op="new", mode="frontier", seed=3, size=size, slot=1, rev=0))
    world = book["saves"]["1"]
    sim = Game(world)
    for x, y, card in ((-1, 0, "miner"), (-1, 2, "logger"), (1, 0, "miner")):
        sim.run(dict(op="build", kind="worker", x=x, y=y, card=card))
    sim.advance(60)
    sim.run(dict(op="build", kind="tower", x=1, y=2, card="sentry"))
    ticks = []
    while world["tick"] < 1060 and world["state"] == "playing":
        start = perf_counter()
        sim.advance(1)
        elapsed = (perf_counter() - start) * 1000
        if world["tick"] >= 155:
            ticks.append(elapsed)
    print(
        f"{size}×{size} · tick {world['tick']}, waves {world['wave']}, kills {world['stats']['kills']}"
    )
    if world["tick"] < 1060 or world["wave"] < 4:
        raise RuntimeError(
            "The scenario ended early. Check the current rules before comparing times."
        )
    print("  Game.advance(1) from first wave:", summary(ticks))
    # A cached map may be reused. Include both storage conversions and response encoding.
    encoded = json.dumps(storage(book))
    batches = []
    for _ in range(40):
        start = perf_counter()
        book = load(encoded)
        response = request(book, dict(op="tick", count=4, rev=book["rev"]))
        json.dumps(response)
        encoded = json.dumps(storage(book))
        batches.append((perf_counter() - start) * 1000)
    print("  Four ticks with in-memory JSON:", summary(batches))
    raw = export_save(book, "1")
    restored, _, _ = restore_save(raw, {})
    if restored["tick"] != 1220 or restored["rooms"] != book["saves"]["1"]["rooms"]:
        raise RuntimeError("Restored clock or base stock differs")
    print(f"  Backup restored at {restored['tick']}: {len(raw.encode())} bytes")


if __name__ == "__main__":
    for size in SIZES:
        measure(size)
