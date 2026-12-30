import type { Card, Command, Data, Host } from './model'

export const standalone = import.meta.env.MODE === 'standalone'
let worker: Worker | undefined
let index = 0
type Reply = { result: Data; next: string | null }
const inbox = new Map<number, { resolve: (d: Reply) => void; reject: (e: Error) => void }>()

function compute(cmd: Command, raw: string | undefined): Promise<Reply> {
  let files: Record<string, string> | undefined
  if (!worker) {
    const script = document.getElementById('local-interpreter')?.textContent
    // The small portable bootstrap is self-contained. The worker has no
    // storage access and receives the bundled Python files on its first call.
    const path = script
      ? 'data:text/javascript;charset=utf-8,' + encodeURIComponent(script)
      : new URL('./python/worker.js', document.baseURI)
    if (script) files = JSON.parse(document.getElementById('runtime-files')!.textContent!)
    worker = new Worker(path, { type: 'module' })
    worker.onmessage = ({ data }) => {
      const pair = inbox.get(data.id)
      inbox.delete(data.id)
      if (data.error) pair?.reject(new Error(data.error))
      else pair?.resolve(data)
    }
    worker.onerror = (e) => {
      console.error('Ordiva interpreter failed to load', e.message?.slice(0, 150))
      for (const { reject } of inbox.values()) reject(new Error('saveError'))
      inbox.clear()
      worker?.terminate()
      worker = undefined
    }
  }
  const id = ++index
  return new Promise((resolve, reject) => {
    inbox.set(id, { resolve, reject })
    worker!.postMessage({ id, cmd, raw, files })
  })
}

function result<T>(req: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(new Error('saveError'))
  })
}
let connection: Promise<IDBDatabase> | undefined
function database() {
  const req = indexedDB.open('ordiva-islands', 1)
  req.onupgradeneeded = () => req.result.createObjectStore('session')
  return result(req)
}

// Keep browser storage with the top-level page, including for file URLs.
// Don't keep an IndexedDB transaction open while waiting for Python. Commit
// only if the exact previous save is still current, even across multiple tabs.
async function local(cmd: Command): Promise<Data> {
  try {
    connection ??= database()
    const db = await connection
    const raw: string | undefined = await result(
      db.transaction('session').objectStore('session').get('world')
    )
    const { result: data, next } = await compute(cmd, raw)
    if (next) {
      const txn = db.transaction('session', 'readwrite')
      const store = txn.objectStore('session')
      if ((await result(store.get('world'))) !== raw) throw new Error('stale')
      store.put(next, 'world')
      await new Promise<void>((resolve, reject) => {
        txn.oncomplete = () => resolve()
        txn.onabort = () => reject(new Error('saveError'))
      })
    }
    return data
  } catch (e) {
    if (e instanceof DOMException || e instanceof TypeError) {
      console.error('Ordiva storage or module initialization', e.name)
      throw new Error('saveError')
    }
    throw e
  }
}

let seat = ''
try {
  if (!standalone) seat = sessionStorage.getItem('ordiva-seat') || ''
} catch {
  /* In-memory access still works. */
}

async function native<T>(cmd: Command): Promise<T> {
  let res
  try {
    res = await fetch(cmd.op === 'restore' ? './api/restore' : './api/play', {
      method: 'POST',
      body: JSON.stringify(cmd),
      headers: {
        'Content-Type': 'application/json',
        'X-Ordiva': '1',
        ...(seat ? { 'X-Ordiva-Seat': seat } : {}),
      },
      redirect: 'error',
      signal: AbortSignal.timeout(cmd.op === 'host' ? 55000 : 12000),
    })
  } catch {
    throw new Error('disconnected')
  }
  const data = await res.json().catch(() => {
    throw new Error('disconnected')
  })
  if (!res.ok) throw new Error(data.error || 'invalid')
  if (data?.needsInvite) throw new Error(data.duel ? 'duelInvite' : 'invite')
  return data
}
export async function join(code: string) {
  const result = await native<{ seat: string }>({ op: 'join', code })
  seat = result.seat
  try {
    sessionStorage.setItem('ordiva-seat', seat)
  } catch {
    /* Refresh will require a new invitation. */
  }
}
export const interfaces = () => native<{ addresses: string[] }>({ op: 'lanAddresses' })
export const sync = (rev: number, joined: boolean) => native<Data | null>({ op: 'sync', rev, joined })
export const play = (cmd: Command) => (standalone ? local(cmd) : native<Data>(cmd))
export const hostRequest = (prompt: string, target: string) =>
  native<{ card: Card; host: Host }>({ op: 'host', prompt, target })
export function keepAlive() {
  if (standalone) return
  const id = setInterval(() => native({ op: 'ping' }).catch(() => {}), 30000)
  return () => clearInterval(id)
}
