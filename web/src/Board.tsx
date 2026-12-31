import { useLayoutEffect, useRef } from 'react'
import { diamond, ink, line, noise, oval, box, sprite, type Ctx } from './art'
import { framing, roomAt, unproject, windowAt } from './camera'
import { cells, frame, glint, glow, makeLand, project, sky } from './terrain'
import {
  distance,
  keyOf,
  coverage,
  link,
  mobileKind,
  movable,
  roomOf,
  roomName,
  same,
  type Build,
  type Cell,
  type Layer,
  type Point,
  type Room,
  type Rules,
  type Sprite,
  type Unit,
  type World,
} from './model'

type BoardProps = {
  g: World
  rules: Rules
  rev: number
  room: Room
  selected?: Point
  group: string[]
  build?: Build
  order: boolean
  layer: Layer
  zoom: number
  focusPoint?: Point
  reset: number
  speed: number
  reduce: boolean
  onCell: (p: Point, add: boolean) => void
  onZoom: (n: number) => void
  onRoom: (id: string) => void
  onHover: (p?: Point) => void
  onCancel: () => void
  label: string
}

const spriteCache = new Map<string, HTMLCanvasElement>()
function paint(c: Ctx, key: Sprite, variant = 0, stock = 100) {
  const id = key + variant + ':' + (stock === 0 ? 0 : stock < 64 ? 1 : 2)
  let bitmap = spriteCache.get(id)
  if (!bitmap) {
    bitmap = document.createElement('canvas')
    bitmap.width = 300
    bitmap.height = 300
    const b = bitmap.getContext('2d')!
    b.scale(2.5, 2.5)
    b.translate(60, 92)
    sprite(b, key, variant, stock)
    spriteCache.set(id, bitmap)
  }
  c.drawImage(bitmap, -60, -92, 120, 120)
}

function path(c: Ctx, steps: Cell[], t: number, color: string) {
  if (!steps.length) return
  const pts = steps.map(([x, y]) => project(x, y))
  const coords = pts.flat()
  line(c, '#30585070', 6, ...coords)
  c.save()
  c.setLineDash([2, 10])
  c.lineDashOffset = -t * 18
  line(c, color, 4, ...coords)
  c.restore()
  const [x, y] = pts[pts.length - 1]
  oval(c, color, x, y, 5, 3, '#31584185', 2)
}
function unitSprite(u: Unit, g: World): Sprite {
  if (
    u.kind === 'worker' &&
    (u.material === 'wood' ||
      u.status === 'fell' ||
      u.cards[0] === 'logger' ||
      g.library[u.cards[0] || '']?.rules.at(-1)?.do === 'fell')
  )
    return 'logger'
  return u.kind
}
function badge(c: Ctx, x: number, y: number, text: string, color: string, bg: string) {
  c.font = '900 16px Nunito, sans-serif'
  const w = c.measureText(text).width + 15
  box(c, bg, x - w / 2, y - 11, w, 22, 9, ink, 1.4)
  c.fillStyle = color
  c.textAlign = 'center'
  c.fillText(text, x, y + 5.5)
}

export function Board(props: BoardProps) {
  const ref = useRef<HTMLCanvasElement>(null)
  const current = useRef(props)
  current.current = props
  // The save's clock and board appear together. Do not drop the first
  // selection between the initial paint and installation of the handlers.
  useLayoutEffect(() => {
    const canvas = ref.current!,
      c = canvas.getContext('2d', { alpha: false })!
    let w = 0,
      h = 0,
      dpr = 1,
      center: Point = { x: 0, y: 0 },
      zoom = 1,
      pointer: Cell | undefined,
      hover: Point | undefined,
      dirty = true
    const land = new Map<
      string,
      { key: string; image: ReturnType<typeof makeLand>; points: ReturnType<typeof cells> }
    >()
    let seen = new Set<string>()
    let explored: Record<string, Point[]> = {}
    let seenWorld: World | undefined
    let shown = new Set<string>()
    let lastFrame = 0
    let fades = new Map<string, number>()
    const backdrop = document.createElement('canvas')
    const bg = backdrop.getContext('2d', { alpha: false })!
    let backdropKey = ''
    let last: BoardProps | undefined, prev: World | undefined, from: World | undefined
    let started = 0,
      fxStart = 0,
      raf = 0,
      painted = -1
    let hitList: { x: number; y: number; w: number; h: number; cell: Point }[] = []
    let reset = -1
    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      w = rect.width
      h = rect.height
      dpr = Math.min(2, window.devicePixelRatio || 1)
      canvas.width = Math.round(w * dpr)
      canvas.height = Math.round(h * dpr)
      dirty = true
    }
    const observer = new ResizeObserver(resize)
    observer.observe(canvas)
    resize()
    function syncCamera() {
      const p = current.current
      if (reset === p.reset && p.g.rooms[roomAt(center, p.g.size)]) return
      // Arrow keys and map jumps may be followed by a click before the next
      // animation frame. Do not reuse the last island's elevated sprite hits.
      center =
        p.g.size > 15 && p.focusPoint && roomOf(p.focusPoint, p.g.size) === p.room.id
          ? p.focusPoint
          : { x: p.room.cx, y: p.room.cy }
      zoom = p.zoom
      reset = p.reset
      pointer = undefined
      hover = undefined
      hitList = []
      shown = new Set([p.room.id])
      land.clear()
      fades.clear()
      dirty = true
    }
    function camera() {
      syncCamera()
      const { s, ox, oy } = framing(w, h, zoom)
      const [cx, cy] = project(center.x, center.y)
      return { s, x: ox - cx * s, y: oy - cy * s }
    }
    function cellAt(px: number, py: number) {
      const { build, order } = current.current
      const { s, x, y } = camera()
      const u = (px - x) / s,
        v = (py - y) / s
      const p = unproject(u, v)
      const world = { x: Math.round(p.x), y: Math.round(p.y) }
      if (!build && !order) {
        // A tall building in front must not steal the occupied tile behind it.
        const onGround = hitList.find((hit) => same(hit.cell, world))
        if (onGround) return onGround.cell
        for (let i = hitList.length - 1; i >= 0; i--) {
          const b = hitList[i]
          if (Math.abs(u - b.x) < b.w && v <= b.y + 5 && v > b.y - b.h) return b.cell
        }
      }
      if (shown.has(roomOf(world, current.current.g.size))) return world
    }
    function render(now: number) {
      raf = requestAnimationFrame(render)
      const p = current.current
      const { g, rules, selected, build, layer, order, reduce } = p
      if (!w || !h || document.hidden) return
      syncCamera()
      if (last === p && !dirty && zoom === p.zoom && (reduce ? now - painted < 500 : now - painted < 31))
        return
      const dt = Math.min(64, Math.max(0, now - lastFrame))
      lastFrame = now
      if (reduce || Math.abs(zoom - p.zoom) < 0.001) zoom = p.zoom
      else zoom += (p.zoom - zoom) * (1 - Math.exp(-dt / 68))
      const desired = windowAt(g, center, zoom)
      const focus = roomAt(center, g.size)
      const active = new Map([[focus, 1]])
      // On a change of quadrant, fade retiring islands out before reusing
      // their slots. Never draw a fifth island or move the camera to fit them.
      const step = reduce || zoom >= 1 ? 1 : dt / 120
      for (const [id, value] of fades) {
        if (id === focus || active.size === 4) continue
        const target = desired.find((v) => v.room.id === id)?.alpha || 0
        const alpha = Math.min(value + step, Math.max(value - step, target))
        if (alpha > 0) active.set(id, alpha)
      }
      for (const { room, alpha } of desired) {
        if (active.size < 4 && !active.has(room.id)) active.set(room.id, Math.min(step, alpha))
      }
      fades = active
      const islands = Array.from(active, ([id, alpha]) => ({ room: g.rooms[id], alpha })).sort(
        (a, b) => a.room.cx + a.room.cy - b.room.cx - b.room.cy
      )
      for (const id of land.keys()) if (!active.has(id)) land.delete(id)
      shown = new Set(islands.filter((v) => v.alpha >= 0.35).map((v) => v.room.id))
      canvas.dataset.rooms = [...shown].join(' ')
      canvas.dataset.center = center.x.toFixed(4) + ',' + center.y.toFixed(4)
      canvas.dataset.zoom = zoom.toFixed(4)
      if (pointer) updateHover()
      if (prev !== g) {
        if (!prev || prev.tick !== g.tick) {
          from = prev
          started = now
        }
        prev = g
        fxStart = now
      }
      last = p
      dirty = false
      painted = now
      const { s, x: ox, y: oy } = camera()
      const t = reduce ? 0 : now * 0.001
      const elapsed = reduce ? 1 : Math.min(1, (now - started) / Math.min(390, 610 / p.speed))
      const motion = elapsed * elapsed * (3 - 2 * elapsed)
      const fx = (now - fxStart) / 740
      if (seenWorld !== g) {
        seenWorld = g
        seen = new Set(g.seen)
        explored = {}
        for (const k of seen) {
          const [x, y] = k.split(',').map(Number)
          const id = roomOf({ x, y }, g.size)
          if (!explored[id]) explored[id] = []
          explored[id].push({ x, y })
        }
      }
      const overview = g.size > 15 && s < 0.29
      const list = islands
        .flatMap(({ room, alpha }) => {
          const [cx, cy] = project(room.cx, room.cy)
          const bounds = frame(g.size, ox + cx * s, oy + cy * s, s, w, h, dpr)
          const known = explored[room.id] || []
          const key = [room.core, g.seed, g.mode, g.size, ...Object.values(bounds), known.length].join(
            ':'
          )
          let cached = land.get(room.id)
          if (cached?.key !== key) {
            const points = cells(room, g.size, bounds, known)
            cached = { key, points, image: makeLand(g, room, bounds, points, seen) }
            land.set(room.id, cached)
          }
          // At overview scale terrain is baked into the island. Only active
          // overlays, moving objects and the hovered tile need per-frame work.
          const points =
            overview && !build && !['signal', 'vision', 'defense'].includes(layer)
              ? Object.values(g.units)
                  .filter((u) => roomOf(u, g.size) === room.id)
                  .map(({ x, y }) => {
                    const [px, py] = project(x - room.cx, y - room.cy)
                    return { x, y, px, py }
                  })
              : cached.points
          return points.map(({ x, y, px, py }) => ({ x, y, px: px + cx, py: py + cy, alpha }))
        })
        .sort((a, b) => a.py - b.py)
      const id = islands
        .map(({ room, alpha }) => room.id + ':' + land.get(room.id)!.key + ':' + alpha)
        .join('/')
      // Clouds move only a few pixels per second. Keep the large gradients
      // and the resampled island off the hot path of every robot animation.
      const view = [id, ox, oy, w, h, s, dpr, Math.floor(t * 6)].join(':')
      if (backdropKey !== view) {
        if (backdrop.width !== canvas.width || backdrop.height !== canvas.height) {
          backdrop.width = canvas.width
          backdrop.height = canvas.height
        }
        bg.setTransform(dpr, 0, 0, dpr, 0, 0)
        bg.lineCap = bg.lineJoin = 'round'
        sky(bg, w, h, t)
        bg.translate(ox, oy)
        bg.scale(s, s)
        // Paint rear islands first so interior edges meet without a cliff.
        for (const { room, alpha } of islands) {
          const { cvs, ratio, left, top } = land.get(room.id)!.image
          const [x, y] = project(room.cx, room.cy)
          bg.globalAlpha = alpha
          bg.drawImage(cvs, x + left, y + top, cvs.width / ratio, cvs.height / ratio)
        }
        if (islands.length > 1)
          for (const { room, alpha } of islands) {
            const [x, y] = project(room.cx, room.cy)
            bg.globalAlpha = alpha * 0.75
            const color = room.enemy ? '#ef7462' : room.id === focus ? '#fff6b8' : '#d4fbf9'
            const dx = 48 * g.size,
              dy = 24 * g.size
            const edge = [x - dx, y, x, y - dy, x + dx, y, x, y + dy, x - dx, y]
            line(bg, '#2549529c', Math.max(6, 3 / s), ...edge)
            line(bg, color, Math.max(3, 1.35 / s), ...edge)
          }
        bg.globalAlpha = 1
        backdropKey = view
      }
      c.resetTransform()
      c.drawImage(backdrop, 0, 0)
      c.setTransform(dpr, 0, 0, dpr, 0, 0)
      c.lineCap = c.lineJoin = 'round'
      c.translate(ox, oy)
      c.scale(s, s)
      const tiles = new Map(g.tiles.map((t) => [keyOf(t), t]))
      const all = Object.values(g.units)
      const own = all.filter((u) => u.side === 'me')
      const units = new Map(all.map((u) => [keyOf(u), u]))
      const previousPosition = (u: Unit) => {
        const before = from?.units[u.id]
        if (before || u.side !== 'wild') return before
        const start = g.effects.find((e) => e.type === 'enter' && e.p[0] === u.x && e.p[1] === u.y)?.to
        return start && { x: start[0], y: start[1] }
      }
      const actor = selected && units.get(keyOf(selected))
      const visible = all.filter((u) => shown.has(roomOf(u, g.size)))
      const inReach = (a: Point, keys: 'sight' | 'range') =>
        all.some(
          (u) =>
            u.side === 'me' &&
            !u.job &&
            (keys === 'sight' || u.online) &&
            distance(a, u) <= (rules.plans[u.kind][keys] ?? -1)
        )
      const blockers = new Set([...units.keys(), ...tiles.keys()])
      if (build && !mobileKind(build.kind)) {
        // Preserve the last dock in the placement preview just as Game.build does.
        for (const base of own.filter((u) => u.kind === 'core')) {
          const docks = [
            [1, 0],
            [-1, 0],
            [0, 1],
            [0, -1],
          ]
            .map(([dx, dy]) => keyOf({ x: base.x + dx, y: base.y + dy }))
            .filter((key) => {
              const occupant = units.get(key)
              return !tiles.has(key) && (!occupant || movable(occupant) || occupant.side === 'wild')
            })
          if (docks.length === 1) blockers.add(docks[0])
        }
      }
      for (const cell of list) {
        const { px, py } = cell
        const key = keyOf(cell),
          tile = tiles.get(key),
          unit = units.get(key)
        const active = hover && same(hover, cell),
          picked = (selected && same(selected, cell)) || !!(unit && p.group.includes(unit.id))
        c.save()
        c.globalAlpha = cell.alpha
        c.translate(px, py)
        if (tile?.kind === 'crystal') {
          glow(c, '#ffdf476d', 0, -8, 40 + Math.sin(t * 2) * 3)
        }
        if (tile?.kind === 'water') {
          const drift = Math.sin(t * 1.4 + cell.x + cell.y) * 7
          line(c, '#fbffedcc', 1.7, drift - 7, 3, drift + 3, 3)
        }
        if (layer === 'defense' && inReach(cell, 'range'))
          diamond(c, '#f398374d', 47, 23, 0, '#fff39c96')
        if (layer === 'signal') {
          const relay = link(g, rules, cell)
          diamond(c, !relay ? '#0a294689' : relay.hops ? '#11e5d66e' : '#bbff637a', 47.6, 23.7)
        }
        if (layer === 'vision')
          diamond(c, inReach(cell, 'sight') ? '#4ff6e34a' : '#103f516b', 47.6, 23.7)
        if (
          actor &&
          actor.side === 'me' &&
          actor.online &&
          !actor.job &&
          !build &&
          layer === 'nature' &&
          distance(actor, cell) <= (rules.plans[actor.kind].range || 0)
        )
          diamond(c, '#fcad3252', 46, 23, 0, '#fff1ac9c')
        if (!['nature', 'traffic', 'defense', 'vision', 'signal'].includes(layer)) {
          const match =
            tile &&
            ((tile.kind === 'tree' && layer === 'wood') ||
              (tile.kind === 'crystal' && layer === 'credit'))
          diamond(c, match || unit?.kind === 'core' ? '#ffe1716f' : '#15445258')
        }
        if (build) {
          const zone = !blockers.has(key) && coverage(g, rules, build.kind, cell, own, seen.has(key))
          if (zone === 'beacon') diamond(c, '#25d8d87c', 45, 22.5, 0, '#9cffff', 2.3)
          else if (zone) diamond(c, '#e1ffd934', 45, 22.5, 0, '#f2ffe98f', 1.9)
          if (active)
            diamond(c, zone ? '#6afdbd94' : '#f864548c', 47, 23, 0, zone ? '#fff' : '#ff6055', 4)
        } else if (active || picked) {
          diamond(
            c,
            picked ? '#fff7b06f' : order ? '#ffdb7070' : '#ffffef5b',
            47,
            23,
            0,
            picked ? '#fffbab' : '#fffef8',
            3.5
          )
        }
        if (unit) {
          const old = previousPosition(unit)
          const [ax, ay] =
            old && distance(old, unit) === 1 ? project(old.x - unit.x, old.y - unit.y) : [0, 0]
          c.translate(ax * (1 - motion), ay * (1 - motion))
          const size = movable(unit) || unit.side === 'wild' ? 20 : 37
          oval(c, '#274c443e', 2, 3, size * 1.2, size * 0.43)
          oval(c, '#153c4452', 0, 1, size, size * 0.4)
          if (unit.side !== 'me' || picked)
            oval(c, '', 0, 0, size + 6, (size + 6) * 0.47, unit.side !== 'me' ? '#ff5442' : '#fffde2', 3)
        }
        c.restore()
      }
      // Only draw live parent edges. A cycle that loses its last root goes dark.
      if (layer === 'signal' || layer === 'nature' || build) {
        c.save()
        for (const node of g.network) {
          const parent = node.parent && g.units[node.parent]
          if (!parent || !shown.has(roomOf(node, g.size)) || !shown.has(roomOf(parent, g.size))) continue
          const [ax, ay] = project(parent.x, parent.y),
            [bx, by] = project(node.x, node.y)
          const bold = layer === 'signal' || build || actor?.id === node.id || actor?.id === parent.id
          c.globalAlpha = bold ? 1 : 0.77
          line(c, '#105561', bold ? 6 : 4, ax, ay - 12, bx, by - 12)
          line(c, '#5cf9e5', bold ? 3 : 1.8, ax, ay - 12, bx, by - 12)
          const f = (t * 0.43 + 0.5) % 1
          oval(c, '#fffde1', ax + f * (bx - ax), ay - 12 + f * (by - ay), bold ? 4 : 2.5)
        }
        c.restore()
      }
      if (layer !== 'defense' && layer !== 'vision' && layer !== 'signal') {
        const routes = actor && !visible.includes(actor) ? [...visible, actor] : visible
        for (const u of routes) {
          if (!u.path.length || u.side !== 'me') continue
          // Keep continuous segments across every displayed seam.
          let segment: Cell[] = []
          const draw = () => {
            if (segment.length > 1) path(c, segment, t, u.cargo ? '#ffe367' : '#fffbd6')
            segment = []
          }
          for (const step of [[u.x, u.y] as Cell, ...u.path]) {
            if (shown.has(roomOf({ x: step[0], y: step[1] }, g.size))) segment.push(step)
            else if (segment.length) draw()
          }
          draw()
        }
      }
      for (const { room, alpha } of islands) {
        if (room.core) continue
        const [x, y] = project(room.x, room.y)
        c.save()
        c.globalAlpha = alpha
        c.translate(x, y)
        const iconScale = Math.max(1, 0.43 / s)
        c.scale(iconScale, iconScale)
        diamond(
          c,
          room.enemy ? '#ff544278' : '#ffeb8166',
          47,
          23,
          0,
          room.enemy ? '#ff826d' : '#fff2cb',
          3
        )
        paint(c, 'site')
        if (room.enemy) badge(c, 0, -60, '!', '#fff', '#c94837')
        c.restore()
      }
      hitList = []
      const labels: { x: number; y: number; u: Unit }[] = []
      for (const cell of list) {
        const k = keyOf(cell),
          tile = tiles.get(k),
          u = units.get(k)
        if ((overview || !tile || tile.kind === 'water') && !u) continue
        let { px, py } = cell
        c.save()
        c.globalAlpha = cell.alpha
        if (u) {
          const old = previousPosition(u)
          if (old && distance(old, u) === 1) {
            const [x, y] = project(old.x - u.x, old.y - u.y)
            px += x * (1 - motion)
            py += y * (1 - motion)
          }
          c.translate(px, py)
          if (overview && s < 0.17) {
            const radius = (u.kind === 'core' ? 5 : u.kind === 'beacon' ? 3.5 : 2.25) / s
            oval(
              c,
              u.side !== 'me'
                ? '#fd604e'
                : actor?.id === u.id || p.group.includes(u.id)
                  ? '#ffde42'
                  : u.kind === 'core'
                    ? '#eaffff'
                    : u.online
                      ? '#35e8ca'
                      : '#b1b3b2',
              0,
              0,
              radius,
              radius,
              ink,
              1 / s
            )
            hitList.push({ x: px, y: py, w: radius, h: radius, cell })
            c.restore()
            continue
          }
          const mobile = movable(u) || u.side === 'wild'
          if (mobile) c.translate(0, Math.sin(t * 3 + Number(u.id)) * 1.6 - 2)
          if (u.job) c.globalAlpha *= 0.54
          if (u.kind === 'beacon' && (u.side !== 'me' || u.online) && !u.job)
            glow(c, '#36ffcbab', 0, -67, 80)
          paint(c, u.job?.kind === 'core' ? 'core' : unitSprite(u, g))
          if (u.kind === 'forge' && u.cool)
            for (let i = 0; i < 3; i++) {
              const f = (t * 0.6 + i / 3) % 1
              c.globalAlpha = cell.alpha * (1 - f) * 0.64
              oval(c, '#ffffdf', 9 + f * 12, -64 - f * 32, 3 + f * 7)
            }
          if (u.cargo) {
            c.save()
            c.scale(0.61, 0.61)
            c.translate(-20, -58)
            paint(c, u.material as Sprite)
            c.restore()
          }
          if (u.kind === 'core') glint(c, 20, -75, 0.53 + Math.sin(t * 2) * 0.24)
          labels.push({ x: px, y: py, u })
          if (shown.has(roomOf(cell, g.size)))
            hitList.push({
              x: px,
              y: py,
              w: mobile ? 19 : 26,
              h: mobile ? 34 : u.kind === 'wall' ? 30 : 50,
              cell,
            })
        } else if (tile) {
          c.translate(px, py)
          const blocked = visible.some(
            (v) =>
              v.x + v.y < cell.x + cell.y &&
              Math.abs(v.x - v.y - (cell.x - cell.y)) <= 0.5 &&
              distance(v, cell) <= 2
          )
          if (blocked && tile.kind === 'tree') c.globalAlpha *= 0.46
          paint(c, tile.kind, Math.floor(noise(cell.x, cell.y) * 12), tile.stock)
          if (tile.nest) {
            oval(c, '#372e3e', 0, -7, 15, 10, '#c96440', 2)
            for (const side of [-1, 1]) oval(c, '#ffbb55', side * 5, -8, 2.6, 2)
            badge(c, 0, -43, '!', '#fff4c6', '#9c3b2c')
          }
          if (tile.kind === 'crystal' && tile.stock > 0) {
            const v = (t * 0.53 + noise(cell.y, cell.x)) % 1
            glint(c, 16 * Math.sin(cell.y * 53 + cell.x), -35 - v * 32, Math.sin(v * Math.PI) * 1.02)
          }
          if (
            (tile.kind === 'crystal' && layer === 'credit') ||
            (tile.kind === 'tree' && layer === 'wood')
          )
            badge(c, 0, -39, tile.stock < 0 ? '?' : String(tile.stock), '#fff', ink)
        }
        c.restore()
      }
      if (hover && build) {
        const [x, y] = project(hover.x, hover.y)
        c.save()
        c.translate(x, y)
        c.globalAlpha = 0.74
        paint(c, build.card === 'logger' ? 'logger' : build.kind)
        c.restore()
      }
      for (const { x, y, u } of labels) {
        const room = g.rooms[roomOf(u, g.size)]
        c.save()
        c.globalAlpha = active.get(room.id) || 0
        const hp = rules.plans[u.kind].hp
        const height = {
          worker: 46,
          guard: 46,
          colonist: u.job?.kind === 'core' ? 73 : 60,
          freighter: 46,
          barracks: 73,
          wall: 43,
          core: 73,
          raider: 50,
          harrier: 50,
          beacon: 91,
          forge: 63,
          tower: 73,
        }[u.kind]
        if (u.side === 'me') {
          if (u.job) {
            const done = 1 - u.job.left / rules.times[u.job.kind]
            box(c, ink, x - 24, y + 10, 48, 8, 4)
            if (done > 0) box(c, u.online ? '#ffdf70' : '#f59a77', x - 22, y + 12, 44 * done, 4, 2)
            badge(c, x, y - height - 10, String(u.job.left), ink, '#ffeb9b')
          }
          if (!u.online) badge(c, x, y - height - (u.job ? 28 : 12), '×', '#fff', '#bc443a')
          else if (layer === 'signal' && !u.job) {
            const node = g.network.find((n) => n.id === u.id)
            if (node) badge(c, x, y - height - 12, String(node.hops), '#e5fffa', '#02645e')
          }
        }
        if (u.side !== 'me' || u.hp < hp || (selected && same(selected, u))) {
          const py = y - height
          box(c, ink, x - 22, py, 44, 7, 4)
          box(c, u.side !== 'me' ? '#ff7861' : '#77f4ae', x - 20, py + 1.5, (40 * u.hp) / hp, 4, 3)
          if (u.side !== 'me') badge(c, x, py - 15, '!', '#fff', '#c94837')
        }
        if (
          u.side === 'me' &&
          u.kind === 'core' &&
          !['nature', 'traffic', 'vision', 'defense', 'signal'].includes(layer)
        ) {
          const qty =
            layer === 'credit'
              ? room.credit
              : layer === 'wood'
                ? room.wood
                : layer === 'alloy'
                  ? room.alloy
                  : room.custom[layer.slice(7)] || 0
          badge(c, x, y - 69, String(qty), '#fff', ink)
        }
        if (layer === 'traffic' && u.side === 'me' && movable(u))
          badge(c, x, y - 52, String(u.fuel), '#fff3ae', ink)
        c.restore()
      }
      if (islands.length > 1)
        for (const { room, alpha } of islands) {
          const offset = overview ? g.size * 0.25 : Math.floor(g.size / 2) - 1
          const [x, y] = project(room.cx - offset, room.cy - offset)
          c.save()
          c.translate(x, y)
          c.globalAlpha = alpha
          const size = Math.max(1, 0.8 / s)
          c.scale(size, size)
          badge(
            c,
            0,
            0,
            roomName(room),
            room.id === focus ? '#fff3ae' : '#fff',
            room.enemy ? '#b03d32' : ink
          )
          c.restore()
        }
      for (const [x, y] of g.gates) {
        if (!shown.has(roomOf({ x, y }, g.size))) continue
        const [ax, ay] = project(x, y)
        c.save()
        c.translate(ax, ay)
        diamond(c, '#ff794563', 46, 23, 0, '#fff1cf', 3)
        badge(c, 0, -30 + 3 * Math.sin(t * 5), '!', '#fff', '#ab3b26')
        c.restore()
      }
      if (fx < 1 && !reduce)
        for (const e of g.effects) {
          if (!shown.has(roomOf({ x: e.p[0], y: e.p[1] }, g.size))) continue
          const [x, y] = project(...e.p)
          c.save()
          c.globalAlpha = Math.min(1, (1 - fx) * 2)
          if (e.to && e.type !== 'enter' && fx < 0.57) {
            const [a, b] = project(...e.to),
              col = e.type === 'hit' ? '#ff6f49' : e.type === 'harvest' ? '#ffe968' : '#78faff'
            line(c, col, 5, x, y - 25, a, b - 12)
            line(c, '#fffdea', 1.6, x, y - 25, a, b - 12)
            glint(c, a, b - 10, 1.8, col)
          }
          if (
            e.type === 'credit' ||
            e.type === 'wood' ||
            e.type === 'alloy' ||
            e.type === 'chips' ||
            e.type === 'mend'
          )
            badge(c, x, y - 60 - fx * 42, '+' + e.n, e.type === 'credit' ? '#ffdb61' : '#a1f9d7', ink)
          if (e.type === 'build' || e.type === 'break' || e.type === 'spawn')
            for (let i = 0; i < 12; i++) {
              const d = fx * 55 + 15
              glint(
                c,
                x + Math.cos(i * 7) * d,
                y + Math.sin(i * 7) * d * 0.5 - 35 * fx,
                0.84,
                e.type === 'spawn' ? '#ff7859' : '#ffffd4'
              )
            }
          c.restore()
        }
    }
    raf = requestAnimationFrame(render)
    const points = new Map<number, Cell>()
    let anchor: Cell = [0, 0],
      moved = false
    function down(e: PointerEvent) {
      if (e.button === 2) return
      canvas.setPointerCapture(e.pointerId)
      points.set(e.pointerId, [e.clientX, e.clientY])
      moved = points.size > 1
      anchor = [e.clientX, e.clientY]
    }
    function over(e: PointerEvent) {
      dirty = true
      if (points.has(e.pointerId)) {
        const old = points.get(e.pointerId)!
        if (points.size > 1) {
          const pair = [...points.entries()].find(([id]) => id !== e.pointerId)![1]
          const ratio =
            Math.hypot(e.clientX - pair[0], e.clientY - pair[1]) /
            Math.max(1, Math.hypot(old[0] - pair[0], old[1] - pair[1]))
          current.current.onZoom(current.current.zoom * ratio)
          moved = true
        } else if (moved || Math.hypot(e.clientX - anchor[0], e.clientY - anchor[1]) > 5) {
          moved = true
          const s = camera().s
          const d = unproject((e.clientX - old[0]) / s, (e.clientY - old[1]) / s)
          const radius = current.current.g.radius
          const clamp = (n: number) => Math.max(-radius, Math.min(radius, n))
          center = { x: clamp(center.x - d.x), y: clamp(center.y - d.y) }
          const id = roomAt(center, current.current.g.size)
          if (id !== current.current.room.id) current.current.onRoom(id)
        }
        points.set(e.pointerId, [e.clientX, e.clientY])
      }
      pointer = [e.offsetX, e.offsetY]
      updateHover()
    }
    function updateHover() {
      const next = pointer && cellAt(...pointer)
      if (hover !== next && (!hover || !next || !same(hover, next))) {
        hover = next
        current.current.onHover(next)
      }
      canvas.style.cursor = points.size && moved ? 'grabbing' : next ? 'pointer' : 'grab'
    }
    function up(e: PointerEvent) {
      if (!points.delete(e.pointerId)) return
      if (!moved && e.type === 'pointerup') {
        const cell = cellAt(e.offsetX, e.offsetY)
        if (cell) current.current.onCell({ x: cell.x, y: cell.y }, e.shiftKey)
        else current.current.onCancel()
      }
    }
    function wheel(e: WheelEvent) {
      e.preventDefault()
      current.current.onZoom(current.current.zoom * Math.exp(-e.deltaY * 0.0015))
    }
    function leave() {
      pointer = undefined
      hover = undefined
      current.current.onHover()
      dirty = true
    }
    function resetPress() {
      points.clear()
      moved = false
      leave()
    }
    window.addEventListener('blur', resetPress)
    canvas.addEventListener('lostpointercapture', up)
    canvas.addEventListener('pointerdown', down)
    canvas.addEventListener('pointermove', over)
    canvas.addEventListener('pointerup', up)
    canvas.addEventListener('pointercancel', up)
    canvas.addEventListener('pointerleave', leave)
    canvas.addEventListener('wheel', wheel, { passive: false })
    return () => {
      cancelAnimationFrame(raf)
      observer.disconnect()
      window.removeEventListener('blur', resetPress)
      canvas.removeEventListener('lostpointercapture', up)
      canvas.removeEventListener('pointerdown', down)
      canvas.removeEventListener('pointermove', over)
      canvas.removeEventListener('pointerup', up)
      canvas.removeEventListener('pointercancel', up)
      canvas.removeEventListener('pointerleave', leave)
      canvas.removeEventListener('wheel', wheel)
    }
  }, [])
  return (
    <canvas
      ref={ref}
      className="board"
      aria-label={props.label}
      onContextMenu={(e) => {
        e.preventDefault()
        props.onCancel()
      }}
    />
  )
}
