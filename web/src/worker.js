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
  return (name) => 'data:text/javascript;base64,' + files[name]
}

let stage = 'loader'
async function startup(files) {
  const embedded = files ? memoryFiles(files) : null
  const { loadPyodide } = await import(embedded ? embedded('pyodide.mjs') : './pyodide.mjs')
  const config = embedded
    ? {
        indexURL: 'file:///ordiva-runtime/',
        createPyodideModule: (await import(embedded('pyodide.asm.mjs'))).default,
      }
    : { indexURL: new URL('./', self.location.href).href }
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
  return py.globals.get('apply')
}
let started
self.onmessage = async ({ data: { id, cmd, raw, files } }) => {
  try {
    started ??= startup(files)
    const apply = await started
    const out = JSON.parse(apply(raw || '', JSON.stringify(cmd)))
    self.postMessage({
      id,
      result: out.data,
      next: out.next ? JSON.stringify(out.next) : null,
      error: out.error,
    })
  } catch (e) {
    console.error(
      'Ordiva runtime',
      stage,
      e.name,
      stage === 'play' ? '' : String(e.message).slice(0, 150)
    )
    self.postMessage({ id, error: 'saveError' })
  }
}
