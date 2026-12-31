import { H, W } from './art'
import { roomOf, type Point, type Room, type World } from './model'

export function framing(w: number, h: number, zoom: number) {
  const tiny = w < 740,
    flat = h < 570 && (w >= 740 || h < 480)
  const top = flat ? 55 : tiny ? 215 : 85,
    bottom = flat ? 79 : tiny ? 140 : 119
  const width = tiny && !flat ? Math.min(820, w * 1.82) : w - 80
  const base = Math.max(0.18, Math.min(width / 1440, (h - top - bottom) / 803, 1.7))
  // Offset for the cliff at the bottom of the island is independent of zoom.
  return { s: base * zoom, ox: w / 2, oy: top + (h - top - bottom) / 2 - base * 35 }
}

export function unproject(u: number, v: number) {
  return { x: (u / W + v / H) / 2, y: (v / H - u / W) / 2 }
}

export function roomAt(p: Point, size: number) {
  return roomOf({ x: Math.round(p.x), y: Math.round(p.y) }, size)
}

export type Island = { room: Room; alpha: number }

function smooth(t: number) {
  const x = Math.max(0, Math.min(1, t))
  return x * x * (3 - 2 * x)
}

// Pick a pair of actual room centers on each axis. A tie at the center
// of an island is stable. At an outer edge choose the inward neighbor.
export function windowAt(g: World, center: Point, zoom: number): Island[] {
  const r = g.rooms[roomAt(center, g.size)]
  const result = [{ room: r, alpha: 1 }]
  if (zoom >= 1 || g.mode === 'tutorial') return result
  const neighbor = (value: number, origin: number) => {
    const d = value < origin ? -g.size : g.size
    return Math.abs(origin + d) <= g.radius ? origin + d : origin - d
  }
  const cx = neighbor(center.x, r.cx),
    cy = neighbor(center.y, r.cy)
  const dx = ((Math.abs(center.x - cx) - g.size / 2) * 15) / g.size,
    dy = ((Math.abs(center.y - cy) - g.size / 2) * 15) / g.size
  function add(x: number, y: number, threshold: number) {
    const room = g.rooms[roomOf({ x, y }, g.size)]
    const alpha = smooth((1 - zoom - threshold) / 0.12)
    if (room && alpha > 0) result.push({ room, alpha })
  }
  add(cx, r.cy, dx * 0.014)
  add(r.cx, cy, dy * 0.014)
  add(cx, cy, 0.12 + Math.max(dx, dy) * 0.014)
  return result
}
