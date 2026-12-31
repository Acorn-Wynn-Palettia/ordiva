export type Point = { x: number; y: number }
export type Cell = [number, number]
export type TileKind = 'tree' | 'crystal' | 'rock' | 'water'
export type Kind =
  'worker' | 'tower' | 'wall' | 'forge' | 'guard' | 'beacon' | 'core' | 'raider' | 'harrier'
export type Sprite = Kind | TileKind | 'logger' | 'chip' | 'alloy' | 'wood' | 'token' | 'credit' | 'site'
export type Mode = 'tutorial' | 'frontier' | 'peaceful' | 'rival' | 'duel'
export type Status = 'playing' | 'won' | 'lost' | 'endless'
export type Price = { credit: number; wood?: number; alloy?: number }
export type CardRule = { when: string; n: number; do: string; recipe?: string }
export type Card = { name: string; target: Kind; rules: CardRule[] }
export type Tile = Point & { kind: TileKind; stock: number }
export type Unit = Point & {
  id: string
  kind: Kind
  side: 'wild' | 'me' | 'enemy'
  home: string
  hp: number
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
  custom: Record<string, number>
}
export type World = {
  seed: number
  tick: number
  mode: Mode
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
  outpostChips: number
  deployReach: number
  lessons: string[]
  fuel: number
  presets: string[]
  size: number
}
export type Slot = Pick<World, 'mode' | 'state' | 'seed' | 'tick'> & { saved: number }
export type Host = { enabled: boolean; tokens: number; fee: number }
export type Data = {
  world: World
  rules: Rules
  rev: number
  slot: string
  slots: (Slot | null)[]
  away: boolean
  awayMax: number
  result?: string | number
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
export const available = (c: Card, g: World) =>
  c.rules.every((r) => !needsRecipe(r) || (!!r.recipe && Object.hasOwn(g.blueprints, r.recipe)))
export const keyOf = (p: Point) => p.x + ',' + p.y
export const region = (x: number) => Math.floor((x + 7) / 15)
export const roomOf = (p: Point) => region(p.x) + ',' + region(p.y)
export const local = (x: number) => x - region(x) * 15
export const distance = (a: Point, b: Point) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y)
export const same = (a: Point, b: Point) => a.x === b.x && a.y === b.y
export const movable = (u: Unit) => u.kind === 'worker' || u.kind === 'guard'
export const roomName = (room: Room) => String.fromCharCode(66 + region(room.cx)) + (region(room.cy) + 2)

export function coverage(g: World, rules: Rules, kind: Kind, p: Point, own: Unit[], seen: boolean) {
  const r = g.rooms[roomOf(p)]
  if (!r?.core || r.enemy || (!seen && g.mode !== 'tutorial')) return
  const beacon = own.find((u) => u.kind === 'beacon' && u.home === r.id)
  if (kind === 'worker' || kind === 'guard') {
    if (distance(p, r) <= rules.deployReach) return 'base'
    if (beacon && distance(p, beacon) <= rules.deployReach) return 'beacon'
    return
  }
  if (kind === 'beacon' && beacon) return
  if (g.mode === 'tutorial' || distance(p, r) <= rules.plans.core.sight) return 'base'
  if (beacon && distance(p, beacon) <= rules.plans.beacon.sight) return 'beacon'
  if (own.some((u) => distance(u, p) <= rules.plans[u.kind].sight)) return 'scout'
}
