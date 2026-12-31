import type { Kind } from './model'

export type ToolName = Exclude<Kind, 'core' | 'raider' | 'harrier'> | 'miner' | 'logger'
export type Palette = 'basic' | 'world'
// Display order and key assignments are independent. IDs survive rearranging the list.
export const groups: Record<string, ToolName[]> = {
  haulGroup: ['miner', 'logger', 'worker', 'freighter'],
  fightGroup: ['tower', 'wall', 'guard'],
  makeGroup: ['forge', 'barracks'],
  specialGroup: ['beacon', 'colonist'],
}

export const actionKeys = {
  manual: 'G',
  return: 'R',
  cancelOrder: 'X',
  toggleAuto: 'A',
  portZero: 'E',
  multi: 'V',
  assault: 'F',
  deck: 'C',
  overview: 'M',
  help: 'H',
  hotkeys: 'K',
}
export type Action = keyof typeof actionKeys
export type KeyMap = Record<string, string>
export type Shortcuts = Record<Palette | 'actions', KeyMap>
export const defaults: Shortcuts = {
  basic: { miner: '1', logger: '2', tower: '3', wall: '4', forge: '5', beacon: '6' },
  world: {
    worker: '1',
    freighter: '2',
    tower: '3',
    wall: '4',
    guard: '5',
    forge: '6',
    barracks: '7',
    beacon: '8',
    colonist: '9',
  },
  actions: actionKeys,
}
export function keyPool(profile: keyof Shortcuts) {
  return profile === 'actions' ? 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' : '123456789'
}
export function actionFor(keys: KeyMap, code: string) {
  return Object.keys(keys).find((id) => keys[id] === code)
}
export function assign(keys: KeyMap, id: string, code: string) {
  const other = actionFor(keys, code)
  return { ...keys, [id]: code, ...(other ? { [other]: keys[id] } : {}) }
}

export function readKeys(value: string | null): Shortcuts {
  const result = { ...defaults }
  try {
    const data = JSON.parse(value || '{}')
    for (const profile of ['basic', 'world', 'actions'] as const) {
      const wanted = data?.[profile]
      if (!wanted) continue
      // Restore by stable identifier, keeping saved choices ahead of new defaults.
      const keys: KeyMap = {}
      const available = new Set(keyPool(profile))
      for (const id of Object.keys(defaults[profile])) {
        const key = wanted[id]
        if (available.delete(key)) keys[id] = key
      }
      for (const [id, code] of Object.entries(defaults[profile])) {
        if (keys[id]) continue
        const key = available.has(code) ? code : [...available][0]
        if (key) {
          keys[id] = key
          available.delete(key)
        }
      }
      result[profile] = keys
    }
  } catch {
    return defaults
  }
  return result
}
