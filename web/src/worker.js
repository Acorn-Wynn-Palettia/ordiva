// A dedicated interpreter. Do not evaluate text supplied by the player.
// The downloadable HTML carries all its interpreter files. Only the dedicated
// Python worker resolves these local resources. The UI keeps normal browser I/O.
function memoryFiles(files) {
  const read = (name) => {
    if (!Object.hasOwn(files, name)) throw new Error('Missing bundled file')
    const data = atob(files[name])
    const bytes = new Uint8Array(data.length)
    for (let i = 0; i < data.length; i++) bytes[i] = data.charCodeAt(i)
    return bytes
  }
  self.fetch = async (url) => {
    const name = String(url).split('/').pop()
    const type = name.endsWith('.wasm') ? 'application/wasm' : 'application/octet-stream'
    return new Response(read(name), { headers: { 'Content-Type': type } })
  }
  return (name) => URL.createObjectURL(new Blob([read(name)], { type: 'text/javascript' }))
}

function done(req) {
  return new Promise((resolve, reject) => {
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}
let stage = 'loader'
async function startup() {
  const embedded = self.ordivaFiles ? memoryFiles(self.ordivaFiles) : null
  const { loadPyodide } = await import(embedded ? embedded('pyodide.mjs') : './pyodide.mjs')
  const config = embedded
    ? {
        indexURL: 'file:///ordiva-runtime/',
        createPyodideModule: (await import(embedded('pyodide.asm.mjs'))).default,
      }
    : { indexURL: new URL('./', self.location.href).href }
  stage = 'storage'
  const dbReq = indexedDB.open('ordiva-islands', 1)
  dbReq.onupgradeneeded = () => dbReq.result.createObjectStore('session')
  const db = await done(dbReq)
  stage = 'python'
  const [py, modules] = await Promise.all([
    loadPyodide(config),
    fetch('./source.json').then((r) => r.json()),
  ])
  stage = 'rules'
  py.FS.mkdirTree('/home/pyodide/ordiva')
  for (const [name, source] of Object.entries(modules)) {
    py.FS.writeFile('/home/pyodide/ordiva/' + name, source)
  }
  py.runPython('from ordiva.session import apply')
  stage = 'play'
  return { db, apply: py.globals.get('apply') }
}
const started = startup()
self.onmessage = async ({ data: { id, cmd } }) => {
  try {
    const { db, apply } = await started
    // IndexedDB serializes read-modify-write even across tabs. Keep the
    // interpreter call synchronous inside the transaction's active task.
    const txn = db.transaction('session', 'readwrite')
    const store = txn.objectStore('session')
    const raw = await done(store.get('world'))
    const out = JSON.parse(apply(raw || '', JSON.stringify(cmd)))
    if (out.next) store.put(JSON.stringify(out.next), 'world')
    txn.oncomplete = () => self.postMessage({ id, result: out.data, error: out.error })
    txn.onabort = () => self.postMessage({ id, error: 'saveError' })
  } catch (e) {
    console.error(
      'Ordiva runtime',
      stage,
      e.name,
      stage === 'play' ? '' : String(e.message).slice(0, 160)
    )
    self.postMessage({ id, error: 'saveError' })
  }
}
