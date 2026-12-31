import { diamond, gradient, H, line, noise, oval, poly, sprite, tau, W, type Ctx } from './art'
import type { Room, Tile, World, Point } from './model'
import { keyOf } from './model'

export function project(x: number, y: number): [number, number] {
  return [(x - y) * W, (x + y) * H]
}
type Frame = {
  left: number
  top: number
  right: number
  bottom: number
  overview: boolean
  ratio: number
}

// Snap the cached high-detail patch to a few tile widths so a small pan can
// reuse it. An overview covers the whole island at reduced resolution.
export function frame(
  size: number,
  ox: number,
  oy: number,
  s: number,
  w: number,
  h: number,
  dpr: number
): Frame {
  const x = W * size + 20,
    y = H * size + 50
  const overview = size > 15 && s < 0.29
  const whole = size === 15 || overview
  const start = (v: number) => Math.floor(v / 384) * 384
  const end = (v: number) => Math.ceil(v / 384) * 384
  const left = whole ? -x : Math.max(-x, start(-ox / s - 100))
  const top = whole ? -y : Math.max(-y, start(-oy / s - 128))
  const right = whole ? x : Math.min(x, end((w - ox) / s + 100))
  const bottom = whole ? y + 100 : Math.min(y + 100, end((h - oy) / s + 130))
  const ratio = Math.min(
    2,
    3200 / Math.max(1, right - left, bottom - top),
    overview ? 0.38 : Math.max(0.5, Math.round(s * dpr * 2) / 2)
  )
  return { left, top, right, bottom, overview, ratio }
}

export function cells(room: Room, size: number, box: Frame, explored: Point[]) {
  if (box.overview)
    return explored.map(({ x, y }) => {
      const [px, py] = project(x - room.cx, y - room.cy)
      return { x, y, px, py }
    })
  const list = []
  const half = Math.floor(size / 2)
  for (
    let z = Math.max(-2 * half, Math.ceil(box.top / H) - 2);
    z <= Math.min(2 * half, Math.floor(box.bottom / H) + 4);
    z++
  ) {
    const start = Math.max(-half, z - half, Math.ceil((box.left / W + z - 1) / 2))
    const end = Math.min(half, z + half, Math.floor((box.right / W + z + 1) / 2))
    for (let i = start; i <= end; i++) {
      const j = z - i
      list.push({ x: room.cx + i, y: room.cy + j, px: (i - j) * W, py: z * H })
    }
  }
  return list
}

function side(c: Ctx, seed: number, dir: number) {
  const lit = dir === -1
  c.save()
  c.scale(dir, 1)
  const depth = 44 + noise(seed, dir, 2) * 33
  const mid = depth * 0.59
  // Cutaway layers and dangling basalt outcrops.
  poly(c, lit ? '#6c7776' : '#415c68', [0, 18, 48, 0, 48, depth - 24, 27, depth + 3, 0, depth + 6])
  poly(c, lit ? '#596d75' : '#395262', [0, mid, 29, mid - 16, 26, depth + 4, 0, depth + 7])
  poly(c, lit ? '#7e8580' : '#567078', [28, mid - 16, 48, mid - 26, 48, depth - 22, 33, depth - 5])
  poly(c, lit ? '#a17048' : '#73523f', [
    0,
    24,
    48,
    0,
    48,
    mid - 26,
    35,
    mid - 14,
    17,
    mid - 8,
    0,
    mid + 5,
  ])
  poly(c, lit ? '#c08a53' : '#8d5f42', [0, 24, 48, 0, 48, 10, 32, 13, 27, 20, 14, 23, 7, 32, 0, 32])
  for (let q = 0; q < 6; q++) {
    const x = 5 + noise(seed, q, 9) * 36,
      y = 24 - x * 0.5 + noise(seed, q, 7) * 9
    const k = 2 + noise(seed, q, 10) * 3
    poly(c, q % 2 === 0 ? '#402b303b' : '#f7cf773a', [
      x,
      y,
      x + k,
      y - k * 0.5,
      x + k,
      y + k * 0.5,
      x,
      y + k,
    ])
  }
  poly(c, lit ? '#65973f' : '#417f4c', [0, 24, 48, 0, 48, 9, 35, 16, 18, 23, 8, 31, 0, 32])
  poly(c, lit ? '#8fbc44' : '#62a342', [0, 24, 48, 0, 48, 5, 25, 16, 21, 21, 12, 24, 0, 28])
  line(c, '#3e733861', 1.3, 0, 32, 18, 24, 34, 16, 48, 9)
  if (noise(seed, dir, 3) > 0.54) {
    for (let i = 0; i < 4; i++) {
      const x = 7 + i * 6
      const y = 25 - x * 0.5,
        n = 2 + Math.floor(noise(i, seed) * 5)
      line(c, '#407642', 2, x, y, x + 1, y + n * 5)
      for (let j = 0; j < n; j++)
        oval(c, j % 2 ? '#53963f' : '#7cb344', x + (j % 2 ? 3 : 0), y + j * 5, 3, 4)
    }
  }
  c.restore()
}
function grass(c: Ctx, x: number, y: number, clearing: boolean) {
  const hue = noise(x, y)
  const palette = clearing
    ? ['#d1d879', '#d3dc81', '#c6dc78', '#d9dd88']
    : ['#a4d35f', '#a9d667', '#a3cf5b', '#b0d966', '#a5d262', '#afd565']
  diamond(c, palette[Math.floor(hue * palette.length)], W + 0.6, H + 0.45)
  line(c, '#72a64d88', 1.25, -48, 0, 0, 24, 48, 0)
  line(c, '#edff9c88', 1.55, -47, 0.4, 0, -23, 47, 0.4)
  for (let i = 0; i < 14; i++) {
    const r = noise(x, y, i + 1) - 0.5,
      s = noise(x, y, i + 16) - 0.5
    const u = (r - s) * 39,
      v = (r + s) * 19
    const col = i % 3 ? '#65983238' : '#edfa973b'
    if (i < 9 || clearing) {
      const a = (i % 4) + 1.6
      poly(c, col, [u - a, v, u, v - a * 0.5, u + a, v, u, v + a * 0.5])
    } else {
      const k = 2 + noise(x * i, y) * 5
      line(c, '#79af3f', 1.5, u - 2, v, u - 4, v - k * 0.6)
      line(c, '#6ea13f', 1.8, u, v, u + 1, v - k)
      line(c, '#ebef83', 1.8, u + 2, v, u + 5, v - k * 0.7)
    }
  }
  if (!clearing && noise(y, x, 52) > 0.7) {
    const a = noise(x, y, 77) * 20 - 12
    for (let k = 0; k < 4; k++) {
      const u = a + noise(k, x, y) * 18,
        v = noise(k, y, x) * 12 - 4
      line(c, '#629343', 1.5, u, v, u - 1, v - 4)
      oval(c, k % 2 ? '#fffce4' : hue > 0.5 ? '#ffd64a' : '#f9efce', u - 1, v - 4, 2.2, 1.75)
      oval(c, '#f5bf47', u - 1, v - 4, 0.9)
    }
  }
}
function water(c: Ctx, tile: Tile, tiles: Map<string, Tile>) {
  diamond(c, noise(tile.x, tile.y) > 0.5 ? '#50c6cf' : '#4bc4d0', 48.8, 24.55)
  for (const [dx, dy, sx, sy] of [
    [0, -1, 1, -1],
    [-1, 0, -1, -1],
    [1, 0, 1, 1],
    [0, 1, -1, 1],
  ]) {
    if (tiles.get(keyOf({ x: tile.x + dx, y: tile.y + dy }))?.kind === 'water') continue
    c.save()
    c.scale(sx, sy)
    poly(c, '#80e3d5', [0, 24, 48, 0, 29, 0, 23, 5, 12, 6, 0, 16])
    poly(c, '#fff3bc', [0, 25, 49, 0.4, 42, -2, 0, 19])
    if (sy < 0) poly(c, '#957643', [0, 24, 48, 0, 46, -5, 0, 17])
    line(c, '#fff5c5', 2.5, 0, 24, 48, 0)
    c.restore()
  }
  line(c, '#bbf7e4', 1.75, -19, 1, -12, 1)
  line(c, '#8af1de', 2, 3, -5, 13, -5)
  if (noise(tile.y, tile.x) > 0.5) {
    oval(c, '#37a794', 9, 8, 8, 3.5)
    oval(c, '#a7cf59', 9, 6, 7, 3)
    oval(c, '#ffe1ed', 7, 4, 3, 2.5)
  }
}
export function makeLand(
  g: World,
  room: Room,
  box: Frame,
  all: ReturnType<typeof cells>,
  seen: Set<string>
) {
  const { ratio, left, top, right, bottom, overview } = box
  const cvs = document.createElement('canvas')
  cvs.width = Math.max(1, Math.ceil((right - left) * ratio))
  cvs.height = Math.max(1, Math.ceil((bottom - top) * ratio))
  const c = cvs.getContext('2d')!
  c.scale(ratio, ratio)
  c.translate(-left, -top)
  c.lineCap = c.lineJoin = 'round'
  const half = Math.floor(g.size / 2)
  const tiles = new Map(g.tiles.map((t) => [keyOf(t), t]))
  if (overview) {
    diamond(c, '#435b63', g.size * W, g.size * H, 40)
    const dx = g.size * W,
      dy = g.size * H
    diamond(c, room.enemy ? '#726f79' : '#659ba1', dx, dy, 0, '#badbd0', 2)
    // A coarse grid gives scale without revealing unexplored terrain.
    for (let a = 8; a < g.size; a += 8) {
      const x = a * W,
        y = a * H
      for (const sign of [-1, 1]) {
        line(c, '#e8fffa38', 1.5 / ratio, sign * x, y - dy, sign * (x - dx), y)
      }
    }
  }
  // Side walls before tops so neighboring tiles share a continuous edge.
  if (!overview)
    for (const { x, y, px, py } of all) {
      c.save()
      c.translate(px, py)
      if (x === room.cx + half) side(c, y + g.seed, 1)
      if (y === room.cy + half) side(c, x + g.seed + 33, -1)
      c.restore()
    }
  for (const cell of all) {
    const { x, y, px, py } = cell
    c.save()
    c.translate(px, py)
    const t = tiles.get(keyOf(cell))
    if (overview) {
      const colors = { water: '#45c8d6', tree: '#538e60', crystal: '#ffdc64', rock: '#789696' }
      diamond(c, t ? colors[t.kind] : '#b1d969', 49, 24.8)
    } else if (g.mode !== 'tutorial' && !seen.has(keyOf(cell))) {
      diamond(c, noise(x, y) > 0.5 ? '#659ba1' : '#699fa3', 48.7, 24.3)
      line(c, '#b1d5c633', 1, -48, 0, 0, 24, 48, 0)
      if (noise(x, y) > 0.77) oval(c, '#e3f5df4f', 0, 0, 2, 1.5)
    } else if (t?.kind === 'water') water(c, t, tiles)
    else {
      grass(c, x + g.seed, y, !!room.core && Math.abs(room.x - x) + Math.abs(room.y - y) <= 1)
      if (t) {
        c.save()
        c.transform(1, 0, -0.73, 1, 0, 1)
        const d = t.kind === 'tree' ? 29 : 21
        oval(c, '#43643646', -2, 4, d, d * 0.42)
        c.restore()
      }
    }
    c.restore()
  }
  return { cvs, ratio, left, top }
}

function cloud(c: Ctx, x: number, y: number, s: number, alpha: number) {
  c.save()
  c.translate(x, y)
  c.scale(s, s)
  c.globalAlpha = alpha
  for (const [dx, dy, r] of [
    [-74, 6, 32],
    [-37, -11, 47],
    [8, -8, 54],
    [53, 2, 37],
    [83, 8, 23],
  ]) {
    oval(c, '#f3fcf9', dx, dy, r, r * 0.56)
  }
  oval(c, '#f3fcf9', 0, 12, 95, 13)
  c.restore()
}
export function sky(c: Ctx, w: number, h: number, t: number) {
  c.fillStyle = gradient(c, 0, h, '#91d1e6', '#bfebee', '#d8f2ee')
  c.fillRect(0, 0, w, h)
  const glow = c.createRadialGradient(w * 0.54, h * 0.49, 10, w * 0.54, h * 0.49, w * 0.51)
  glow.addColorStop(0, '#fffbe9ec')
  glow.addColorStop(1, '#fdf6cd00')
  c.fillStyle = glow
  c.fillRect(0, 0, w, h)
  const r = Math.min(w, h) / 900
  for (const [x, y, size] of [
    [0.07, 0.51, 0.47],
    [0.89, 0.26, 0.37],
    [0.97, 0.73, 0.64],
    [0.21, 0.84, 0.22],
  ]) {
    c.save()
    c.globalAlpha = 0.27
    c.translate(w * x, h * y + Math.sin(t * 0.35 + y * 9) * 4)
    c.scale(r * size, r * size)
    poly(c, '#578e96', [-100, 0, 0, -45, 100, 0, 52, 66, -4, 106, -60, 78])
    poly(c, '#93bfac', [-100, 0, 0, 44, 0, 106, -60, 78])
    diamond(c, '#97ce94', 105, 47)
    for (let i = -2; i < 3; i++) {
      c.save()
      c.translate(i * 27, -10 + Math.abs(i) * 8)
      sprite(c, 'tree', i + 3)
      c.restore()
    }
    c.restore()
  }
  for (let j = 0; j < 24; j++) {
    const size = r * (0.3 + noise(j, 1, 4) * 1.45)
    const x = ((noise(j, 80) * w * 1.6 + t * (3 + size * 1.4)) % (w + 440)) - 200
    const y = noise(j, 15) * h
    cloud(c, x, y, size, 0.18 + noise(j, 35) * 0.47)
  }
  for (let i = 0; i < 6; i++) {
    const x = ((w * 0.68 + i * 19 + t * 3) % (w + 80)) - 40
    const y = h * 0.17 + Math.sin(i) * 10
    const d = 3 + Math.sin(t * 2 + i) * 2
    line(
      c,
      '#437e8a70',
      1.75,
      x - 6,
      y - d,
      x - 2,
      y - d * 0.65,
      x,
      y,
      x + 2,
      y - d * 0.65,
      x + 6,
      y - d
    )
  }
}
export function glint(c: Ctx, x: number, y: number, size: number, color = '#fffac6') {
  c.save()
  c.translate(x, y)
  c.scale(size, size)
  poly(c, color, [0, -9, 1.5, -2, 6, 0, 1.5, 2, 0, 9, -1.5, 2, -6, 0, -1.5, -2])
  c.restore()
}
export function glow(c: Ctx, color: string, x: number, y: number, radius: number) {
  const fill = c.createRadialGradient(x, y, 0, x, y, radius)
  fill.addColorStop(0, color)
  fill.addColorStop(1, color.slice(0, 7) + '00')
  c.fillStyle = fill
  c.beginPath()
  c.arc(x, y, radius, 0, tau)
  c.fill()
}
