export type Point = { x: number; y: number }
export type Cell = [number, number]
export type TileKind = 'tree' | 'crystal' | 'rock' | 'water'
export type Kind =
  | 'barracks'
  | 'colonist'
  | 'freighter'
  | 'worker'
  | 'tower'
  | 'wall'
  | 'forge'
  | 'guard'
  | 'beacon'
  | 'core'
  | 'raider'
  | 'harrier'
export type Sprite = Kind | TileKind | 'logger' | 'chip' | 'alloy' | 'wood' | 'token' | 'credit' | 'site'
export type Mode = 'tutorial' | 'frontier' | 'peaceful' | 'rival' | 'duel'
export type Status = 'playing' | 'won' | 'lost' | 'endless'
export type Price = { credit: number; wood?: number; alloy?: number }
export type FreightRoute = {
  source: string
  destination: string
  resource: string
  amount: number
  reserve: number
}
export type CardRule = {
  when: string
  n: number
  do: string
  recipe?: string
  equip?: string | null
  route?: FreightRoute
}
export type Card = { name: string; target: Kind; rules: CardRule[] }
export type Tile = Point & { kind: TileKind; stock: number; nest?: boolean }
export type Unit = Point & {
  id: string
  kind: Kind
  side: 'wild' | 'me' | 'enemy'
  home: string
  hp: number
  online: boolean
  via?: string | null
  freight: Record<string, number>
  job: { kind: Kind; producer: string; left: number } | null
  fuel: number
  cargo: number
  material: string
  cards: (string | null)[]
  mode: 'main' | 'static'
  status: string
  order: null | ({ action: string } & Partial<Point>)
  path: Cell[]
  cool: number
  trace: [string, number][]
}
export type Room = Point & {
  id: string
  cx: number
  cy: number
  core: string | null
  enemy?: boolean
  credit: number
  wood: number
  alloy: number
  chips: number
  chipTicks: number
  autoChips: boolean
  repair: { id: string; left: number } | null
  custom: Record<string, number>
}
export type World = {
  seed: number
  size: number
  tick: number
  mode: Mode
  difficulty?: string
  network: (Point & { id: string; parent: string | null; home: string; hops: number })[]
  state: Status
  radius: number
  capital?: string
  enemyCapital?: string
  rooms: Record<string, Room>
  units: Record<string, Unit>
  tiles: Tile[]
  seen: string[]
  lesson: number
  wave: number
  nextWave: number | null
  gates: Cell[]
  raidActive: boolean
  target: number
  library: Record<string, Card>
  blueprints: Record<string, Price & { value: number; owner: string }>
  stats: { income: number; timber: number; kills: number; spent: number; forged: number }
  log: { tick: number; code: string; n: number | string; pos: null | Cell }[]
  effects: { type: string; p: Cell; n: number; to: null | Cell }[]
}
export type Rules = {
  plans: Record<
    Kind,
    { credit?: number; wood?: number; alloy?: number; hp: number; sight: number; range?: number }
  >
  prices: Record<string, Price>
  defaults: Partial<Record<Kind, string>>
  queries: Record<string, number>
  operations: Partial<Record<Kind, string[]>>
  common: string[]
  chipFee: number
  chipBatch: number
  chipLimit: number
  chipTime: number
  chipTarget: number
  chipReserve: { credit: number; wood: number }
  signal: number
  rates: Record<string, number>
  lossDivisor: number
  times: Record<Kind, number>
  producers: Record<Kind, Kind>
  repairTime: number
  repairHP: number
  weights: Record<string, number>
  storageLimits: Record<string, number>
  hold: number
  loads: Record<string, Record<string, number>>
  deployReach: number
  lessons: string[]
  frontierLessons: string[]
  fuel: number
  presets: string[]
  size: number
  sizes: number[]
  difficulties: string[]
}
export type Slot = Pick<World, 'mode' | 'state' | 'seed' | 'tick' | 'size' | 'difficulty'> & {
  saved: number
}
export type Host = { enabled: boolean; tokens: number; fee: number }
export type BatchResult = { applied: number; skipped: Record<string, number> }
export type Data = {
  world: World
  rules: Rules
  rev: number
  slot: string
  slots: (Slot | null)[]
  away: boolean
  awayMax: number
  result?: string | number | BatchResult
  lan?: {
    active: boolean
    internet?: boolean
    guest?: boolean
    url?: string
    code?: string | null
    joined?: boolean
  }
  host?: Host
  version: string
}
export type Command = { op: string; [key: string]: unknown }
export type Build = { kind: Kind; card: string | null }
export type Layer = 'nature' | 'traffic' | 'vision' | 'defense' | 'credit' | 'wood' | 'alloy' | string
export type Send = (cmd: Command) => Promise<Data | undefined>
export const needsRecipe = (r: CardRule) => r.when === 'lowCustom' || r.do === 'make'
// Keep legacy saves with a previously built military unit manageable.
export const cardTargetVisible = (g: World, kind: Kind) =>
  g.mode !== 'tutorial' ||
  !['barracks', 'guard', 'freighter'].includes(kind) ||
  Object.values(g.units).some((u) => u.kind === kind && u.side === 'me')
export const friendlyBases = (g: World) => Object.values(g.rooms).filter((r) => r.core && !r.enemy)
export const available = (c: Card, g: World) =>
  c.rules.every((r) => {
    if (needsRecipe(r)) return !!r.recipe && Object.hasOwn(g.blueprints, r.recipe)
    if (r.do === 'haul') {
      const a = g.rooms[r.route?.source || ''],
        b = g.rooms[r.route?.destination || '']
      return a !== b && !!a?.core && !a.enemy && !!b?.core && !b.enemy && !!r.route?.amount
    }
    return true
  })
export const keyOf = (p: Point) => p.x + ',' + p.y
export const region = (x: number, size: number) => Math.floor((x + Math.floor(size / 2)) / size)
export const roomOf = (p: Point, size: number) => region(p.x, size) + ',' + region(p.y, size)
export const local = (x: number, size: number) => x - region(x, size) * size
export const distance = (a: Point, b: Point) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y)
export const same = (a: Point, b: Point) => a.x === b.x && a.y === b.y
export const carrier = (u: Unit) => u.kind === 'freighter' || u.kind === 'colonist'
export const movable = (u: Unit) => u.kind === 'worker' || u.kind === 'guard' || carrier(u)
export const mobileKind = (k: Kind) => ['worker', 'guard', 'colonist', 'freighter'].includes(k)
export const roomName = (room: Pick<Room, 'id'>) => {
  const [x, y] = room.id.split(',').map(Number)
  return String.fromCharCode(66 + x) + (y + 2)
}

export function link(g: World, rules: Rules, p: Point, home?: string) {
  return g.network.find((n) => (!home || n.home === home) && distance(p, n) <= rules.signal)
}
export function unitLink(g: World, unit: Unit) {
  const via = g.units[unit.id]?.via
  return via ? g.network.find((node) => node.id === via) : undefined
}
export function shipping(rules: Rules, hops: number, cost: Record<string, number>, card = false) {
  const value = Object.entries(rules.rates).reduce((sum, [k, v]) => sum + v * (cost[k] || 0), 0)
  return Math.ceil(((value + (card ? rules.chipFee * rules.rates.chips : 0)) * hops) / rules.lossDivisor)
}
export function buildLink(g: World, rules: Rules, kind: Kind, p: Point) {
  const r = g.rooms[roomOf(p, g.size)]
  if (!r) return
  if (r.core && !r.enemy) return link(g, rules, p, r.id)
  if (kind === 'beacon') return link(g, rules, p)
}
export function coverage(g: World, rules: Rules, kind: Kind, p: Point, own: Unit[], seen: boolean) {
  const node = buildLink(g, rules, kind, p)
  if (!node) return
  if (
    g.mode !== 'tutorial' &&
    (!seen || !own.some((u) => !u.job && distance(u, p) <= rules.plans[u.kind].sight))
  )
    return
  const source = rules.producers[kind]
  if (
    source !== 'core' &&
    !own.some(
      (u) =>
        u.kind === source &&
        u.online &&
        !u.job &&
        u.home === node.home &&
        distance(p, u) <= rules.deployReach &&
        !own.some((v) => v.job?.producer === u.id)
    )
  )
    return
  return node.hops > 0 ? 'beacon' : 'base'
}
