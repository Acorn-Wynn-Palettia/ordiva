import type { Card, Command, Data, Host } from './model'

export const standalone = import.meta.env.MODE === 'standalone'
let worker: Worker | undefined
let index = 0
const inbox = new Map<number, { resolve: (d: Data) => void; reject: (e: Error) => void }>()
function local(cmd: Command): Promise<Data> {
  if (!worker) {
    const script = document.getElementById('local-interpreter')?.textContent
    const path = script
      ? URL.createObjectURL(new Blob([script], { type: 'text/javascript' }))
      : new URL('./python/worker.js', document.baseURI)
    worker = new Worker(path, { type: 'module' })
    worker.onmessage = ({ data: { id, result, error } }) => {
      const pair = inbox.get(id)
      inbox.delete(id)
      if (error) pair?.reject(new Error(error))
      else pair?.resolve(result)
    }
    worker.onerror = (e) => {
      console.error('Ordiva interpreter failed to load', e.message?.slice(0, 150))
      for (const { reject } of inbox.values()) reject(new Error('saveError'))
      inbox.clear()
    }
  }
  const id = ++index
  return new Promise((resolve, reject) => {
    inbox.set(id, { resolve, reject })
    worker!.postMessage({ id, cmd })
  })
}

async function native<T>(cmd: Command): Promise<T> {
  let res
  try {
    res = await fetch('./api/play', {
      method: 'POST',
      body: JSON.stringify(cmd),
      headers: { 'Content-Type': 'application/json', 'X-Ordiva': '1' },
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
  return data
}
export const play = (cmd: Command) => (standalone ? local(cmd) : native<Data>(cmd))
export const hostRequest = (prompt: string, target: string) =>
  native<{ card: Card; host: Host }>({ op: 'host', prompt, target })
export function keepAlive() {
  if (standalone) return
  const id = setInterval(() => native({ op: 'ping' }).catch(() => {}), 30000)
  return () => clearInterval(id)
}
