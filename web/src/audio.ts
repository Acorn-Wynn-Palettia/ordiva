// Original effects. Audio is unlocked by a player action only.
let ctx: AudioContext | undefined
export function unlock() {
  try {
    ctx ??= new AudioContext()
    if (ctx.state === 'suspended') void ctx.resume()
  } catch {
    /* Play without sound. */
  }
}
export function sound(k: string) {
  if (!ctx || ctx.state !== 'running') return
  const c = ctx
  const notes: Record<string, [number, number, number]> = {
    tap: [490, 720, 0.08],
    build: [220, 610, 0.18],
    deliver: [800, 1400, 0.13],
    shot: [230, 53, 0.12],
    fail: [180, 105, 0.14],
    win: [390, 1120, 0.55],
    pick: [360, 580, 0.08],
    wave: [210, 125, 0.57],
  }
  const [a, b, duration] = notes[k] || notes.tap
  const osc = c.createOscillator(),
    env = c.createGain(),
    start = c.currentTime
  osc.type = 'sine'
  osc.frequency.setValueAtTime(a, start)
  osc.frequency.exponentialRampToValueAtTime(b, start + duration)
  env.gain.setValueAtTime(0.0001, start)
  env.gain.exponentialRampToValueAtTime(0.052, start + 0.008)
  env.gain.exponentialRampToValueAtTime(0.0001, start + duration)
  osc.connect(env)
  env.connect(c.destination)
  osc.start(start)
  osc.stop(start + duration)
}
