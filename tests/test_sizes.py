"""All coordinate systems, storage paths and movement use the world's own odd room size."""

import json
import unittest

from ordiva.backup import MAX_BYTES, export_save, restore_save
from ordiva.cards import Invalid
from ordiva.game import Game
from ordiva.session import initial, load, request, storage
from ordiva.world import SIZES, absolute, dist, fresh, local, pos, region, room_id, route


class RoomSizes(unittest.TestCase):
    def test_finite_choices_and_open_seams(self):
        for size in [14, 16, 19, 32, 129, 15.0, True, None, "31"]:
            with self.assertRaisesRegex(Invalid, "badSize"):
                fresh("peaceful", size=size)
        for size in SIZES:
            if size > 15:
                with self.assertRaisesRegex(Invalid, "badSize"):
                    fresh("tutorial", size=size)
            g = fresh("peaceful", 3, size=size)
            half = size // 2
            self.assertEqual(g["radius"], size + half)
            for x in range(-g["radius"], g["radius"] + 1):
                self.assertLessEqual(abs(local(x, size)), half)
                self.assertEqual(absolute(region(x, size), local(x, size), size), x)
            for rid, room in g["rooms"].items():
                self.assertEqual(rid, room_id(*pos(room), size))
                self.assertEqual((local(room["cx"], size), local(room["cy"], size)), (0, 0))
                self.assertLessEqual(dist(pos(room), (room["cx"], room["cy"])), 2)
            tiles = {pos(t) for t in g["tiles"]}
            self.assertEqual(len(tiles), len(g["tiles"]))
            self.assertEqual(route((half, 0), {(half + 1, 0)}, tiles, g["radius"]), [(half + 1, 0)])
            self.assertIsNone(
                route((half, 0), {(half + 1, 0)}, tiles, g["radius"], room="0,0", size=size)
            )

    def test_duel_symmetry_and_long_detour(self):
        for size in SIZES:
            g = fresh("duel", 29, size=size)
            a, b = (
                {(t["x"], t["y"], t["kind"]) for t in g["tiles"] if room_id(*pos(t), size) == rid}
                for rid in ("-1,0", "1,0")
            )
            self.assertEqual(a, {(-x, -y, k) for x, y, k in b})
        blocks = {(50, y) for y in range(-6, 6)}
        path = route((0, 0), {(127, 0)}, blocks, 190)
        self.assertEqual(len(path), 139)
        self.assertFalse(set(path) & blocks)
        self.assertIsNone(route((0, 0), {(127, 0)}, blocks, 190, limit=138))
        self.assertIsNone(
            route((0, 0), {(127, 0)}, blocks, 190, allowed={(i, 0) for i in range(128)})
        )

    def test_walled_dock_short_circuits_large_search_from_either_end(self):
        # Count occupancy queries instead of asserting machine-dependent times.
        class Walls(set):
            probes = 0

            def __contains__(self, point):
                self.probes += 1
                return super().__contains__(point)

        walls = Walls((x, y) for x in range(-3, 4) for y in range(-3, 4) if abs(x) + abs(y) == 3)
        for start, goal in [((190, 0), (0, 0)), ((0, 0), (190, 0)), ((4, 0), (1, 0))]:
            walls.probes = 0
            self.assertIsNone(route(start, {goal}, walls, 190))
            self.assertLess(walls.probes, 400)
        walls.remove((0, 3))
        path = route((190, 0), {(0, 0), (1, 0)}, walls, 190)
        self.assertIn((0, 3), path)
        self.assertEqual(len(path), 196)
        self.assertEqual(path[-1], (0, 0))

    def test_real_orders_on_large_island_charge_for_range_and_reload(self):
        b = initial()
        request(b, dict(op="new", mode="peaceful", seed=3, size=127, slot=1, rev=0))
        g = b["saves"]["1"]
        sim = Game(g)
        r = g["rooms"]["0,0"]
        r.update(credit=6000, wood=200, alloy=90)
        uid = sim.run(dict(op="build", kind="colonist", x=1, y=0))
        for center in range(5, 60, 6):
            x, y = next(
                (x, y)
                for x in range(center, center + 2)
                for y in (1, -1, 2, -2)
                if (x, y) not in sim.blocks and (r["id"], (x, y)) in sim.net.local
            )
            relay = sim.run(dict(op="build", kind="beacon", x=x, y=y))
            sim.advance(4)
            self.assertIn(relay, sim.net.links)
        before = r["credit"]
        sim.run(dict(op="order", id=uid, action="move", x=60, y=0))
        sim.advance(30)
        restored, _, _ = restore_save(export_save(b, "1"), {})
        Game(restored).advance(32)
        sim.advance(32)
        self.assertEqual(pos(sim.units[uid]), (60, 0))
        self.assertEqual(pos(restored["units"][uid]), (60, 0))
        self.assertEqual(r["credit"], restored["rooms"]["0,0"]["credit"])
        self.assertGreater(before - r["credit"], 48)
        self.assertEqual(r["id"], sim.rid((63, 0)))
        self.assertEqual("1,0", sim.rid((64, 0)))
        with self.assertRaisesRegex(Invalid, "noBase"):
            sim.command(dict(op="build", kind="wall", x=64, y=0))

    def test_four_slots_do_not_share_geometry_or_stocks(self):
        book = initial()
        for i, size in enumerate(SIZES):
            state = request(
                book,
                dict(
                    op="new",
                    mode="peaceful",
                    seed=3,
                    size=size,
                    slot=i,
                    overwrite=True,
                    rev=book["rev"],
                ),
            )
            self.assertEqual(state["world"]["size"], size)
            request(book, dict(op="build", kind="worker", x=-1, y=0, card="miner", rev=book["rev"]))
            request(book, dict(op="tick", count=20, rev=book["rev"]))
        for i, size in enumerate(SIZES):
            book = load(json.dumps(storage(book)))
            before = export_save(book, str(i))
            restored, _, _ = restore_save(before, {})
            self.assertEqual(restored["size"], size)
            self.assertGreater(restored["stats"]["income"], 0)
            self.assertEqual(restored["tiles"], book["saves"][str(i)]["tiles"])
            backup = load(json.dumps(storage(book)))
            self.assertEqual(backup, book)
            backup["saves"][str(i)]["tiles"][0]["stock"] = 99
            self.assertNotEqual(backup["saves"][str(i)]["tiles"], book["saves"][str(i)]["tiles"])

    def test_entire_largest_world_explored_by_both_sides_fits_a_backup(self):
        b = initial()
        g = b["saves"]["0"] = fresh("duel", 3, size=127)
        coords = range(-g["radius"], g["radius"] + 1)
        cells = sorted(f"{x},{y}" for x in coords for y in coords)
        g["seen"] = g["opponent"]["seen"] = cells
        blob = export_save(b, "0")
        self.assertLess(len(blob.encode()), MAX_BYTES)
        w, _, _ = restore_save(blob, {})
        self.assertEqual(w["seen"], cells)
        self.assertEqual(w["opponent"]["seen"], cells)
        bad = json.loads(blob)
        bad["world"]["seen"] += "00"
        with self.assertRaisesRegex(Invalid, "badSave"):
            restore_save(json.dumps(bad), {})
