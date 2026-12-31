import { useState, useEffect, useLayoutEffect, useRef, useCallback, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  CircleHelp,
  Compass,
  Crosshair,
  FlaskConical,
  Layers,
  Map,
  Minus,
  Pause,
  Play,
  Plus,
  ScrollText,
  Settings2,
  ShieldAlert,
  SquareStack,
  StepForward,
  X,
  Volume2,
  VolumeX,
  Flag,
  Hammer,
  MousePointerClick,
  Clock3,
  Target,
  MountainSnow,
  RotateCcw,
} from 'lucide-react'
import { Board } from './Board'
import { CardsDialog } from './CardsDialog'
import { Help, Inspector, Lab, LayersDialog, Log, Outcome, Settings, WorldMap, Worlds } from './Panels'
import { Icon, Tool, Context, Cost, ChipWorks, cardName, useUI } from './ui'
import { translator, type Lang } from './i18n'
import {
  available,
  link,
  shipping,
  distance,
  movable,
  keyOf,
  roomName,
  roomOf,
  local,
  same,
  type Build,
  type Command,
  type Data,
  type Kind,
  type Mode,
  type Point,
  type Room,
  type Unit,
} from './model'
import { keepAlive, play, standalone, sync } from './transport'
import { Join } from './Coop'
import { sound, unlock } from './audio'
import './style.css'

function pref(key: string) {
  try {
    return localStorage.getItem('ordiva.' + key)
  } catch {
    return null
  }
}
function put(key: string, value: string) {
  try {
    localStorage.setItem('ordiva.' + key, value)
  } catch {
    /* Nonessential preferences. */
  }
}
const defaultLang: Lang =
  pref('lang') === 'zh' || (!pref('lang') && navigator.language.startsWith('zh')) ? 'zh' : 'en'
const tools = [
  'miner',
  'logger',
  'tower',
  'wall',
  'forge',
  'guard',
  'beacon',
  'barracks',
  'freighter',
  'colonist',
] as const
type ToolName = (typeof tools)[number] | 'worker'
const freeTools: ToolName[] = [
  'worker',
  'tower',
  'wall',
  'forge',
  'guard',
  'beacon',
  'barracks',
  'freighter',
  'colonist',
]
type ModalName = 'settings' | 'help' | 'worlds' | 'log' | 'layers' | 'map' | 'lab' | 'cards' | 'outcome'

function App() {
  const [lang, setLang] = useState(defaultLang)
  const [sfx, setSfx] = useState(pref('sfx') !== 'no')
  const [reduce, setReduce] = useState(
    pref('motion') === 'reduce' ||
      (!pref('motion') && matchMedia('(prefers-reduced-motion: reduce)').matches)
  )
  const [d, setData] = useState<Data>(),
    [failure, setFailure] = useState('')
  const [playing, setPlaying] = useState(false),
    [speed, setSpeed] = useState(1)
  const [modal, setModal] = useState<ModalName>(),
    [popover, pop] = useState('')
  const [roomId, focusRoom] = useState('0,0'),
    [layer, setLayer] = useState('nature')
  const [selected, pick] = useState<string | Point>(),
    [hover, setHover] = useState<Point>()
  const [build, setBuild] = useState<Build & { tool: ToolName }>(),
    [order, setOrder] = useState<{ id: string; assault: boolean }>()
  const [cardTarget, setCardTarget] = useState<{ id?: string; port: number; recipe?: string }>({
    port: 0,
  })
  const [focusPoint, setFocusPoint] = useState<Point>()
  const [zoom, zoomTo] = useState(1),
    [reset, resetCam] = useState(0)
  const [toast, setToast] = useState<{ text: string; error: boolean }>()
  const revision = useRef(-1),
    queue = useRef(Promise.resolve()),
    toastId = useRef<number>(0)
  const t = translator(lang)
  const notify = useCallback((text: string, error = false) => {
    setToast({ text, error })
    clearTimeout(toastId.current)
    toastId.current = window.setTimeout(() => setToast(undefined), error ? 3600 : 2100)
  }, [])
  const g = d?.world,
    r = g?.rooms[roomId] || g?.rooms['0,0']
  const palette = g?.mode === 'tutorial' ? tools : freeTools
  const finished = g?.state === 'lost' || g?.state === 'won'
  const guest = !!d?.lan?.guest
  const waiting = g?.mode === 'duel' && !guest && !d?.lan?.joined && !finished
  const running = !guest && !waiting && playing && !modal && !finished
  const soundOn = useRef(sfx)
  soundOn.current = sfx
  const langNow = useRef(lang)
  langNow.current = lang
  const send = useCallback(
    (cmd: Command): Promise<Data | undefined> => {
      const task = queue.current.then(async () => {
        try {
          let data =
            cmd.op === 'sync'
              ? await sync(revision.current, !!cmd.joined)
              : await play({ ...cmd, rev: revision.current })
          if (!data) return
          if (cmd.op === 'export') return data
          if ((cmd.op === 'read' || cmd.op === 'switch') && data.away && !data.lan?.active) {
            data = await play({ op: 'wake', rev: data.rev })
            if (data.result) notify(translator(langNow.current)('caught', data.result))
          }
          if (cmd.op === 'read') focusRoom(data.world.capital || '0,0')
          if (data.world.mode === 'duel' && !data.lan?.joined) setPlaying(false)
          revision.current = data.rev
          setData(data)
          if (data.world.state === 'won' || data.world.state === 'lost') {
            setPlaying(false)
            setModal('outcome')
            if (soundOn.current) sound(data.world.state === 'won' ? 'win' : 'fail')
          } else if (cmd.op === 'sync') {
            setModal((current) => (current === 'outcome' ? undefined : current))
          } else if (soundOn.current) {
            const fx = data.world.effects.map((e) => e.type)
            if (cmd.op === 'build') sound('build')
            else if (fx.includes('spawn')) sound('wave')
            else if (fx.includes('hit') || fx.includes('shot')) sound('shot')
            else if (fx.includes('credit') || fx.includes('wood')) sound('deliver')
          }
          return data
        } catch (e) {
          const key = (e as Error).message
          if (key === 'stale') {
            setPlaying(false)
            setModal(undefined)
            pick(undefined)
            setBuild(undefined)
            setOrder(undefined)
            const latest = await play({ op: 'read' }).catch(() => undefined)
            if (latest) {
              focusRoom(latest.world.capital || '0,0')
              resetCam((n) => n + 1)
              revision.current = latest.rev
              setData(latest)
            }
          }
          if (key === 'awaitGuest') setPlaying(false)
          if (
            cmd.op === 'read' ||
            key === 'invite' ||
            key === 'duelInvite' ||
            key === 'lanGone' ||
            key === 'disconnected' ||
            key === 'saveError'
          ) {
            setPlaying(false)
            setFailure(key === 'disconnected' && cmd.op === 'sync' ? 'lanGone' : key)
            if (key === 'invite' || key === 'duelInvite') return
          }
          if (soundOn.current) sound('fail')
          notify(translator(langNow.current)(key), true)
          return undefined
        }
      })
      queue.current = task.then(() => {})
      return task
    },
    [notify]
  )
  useEffect(() => {
    void send({ op: 'read' })
    return keepAlive()
  }, [send])
  useEffect(() => {
    if (!d?.lan?.active || failure) return
    let busy = false
    const id = window.setInterval(async () => {
      if (busy || document.hidden) return
      busy = true
      await send({ op: 'sync', joined: d.lan?.joined })
      busy = false
    }, 450)
    return () => window.clearInterval(id)
  }, [d?.lan?.active, d?.lan?.joined, failure, send])
  useEffect(() => {
    document.documentElement.lang = lang === 'zh' ? 'zh-CN' : 'en'
    put('lang', lang)
    put('sfx', sfx ? 'yes' : 'no')
    put('motion', reduce ? 'reduce' : 'full')
  }, [lang, sfx, reduce])
  useEffect(() => {
    if (!running) return
    const period = 750 / speed
    let active = true,
      timer = 0,
      due = performance.now() + period
    const resetClock = () => {
      due = performance.now() + period
    }
    document.addEventListener('visibilitychange', resetClock)
    const step = async () => {
      const now = performance.now()
      if (!document.hidden && now >= due) {
        // Never queue concurrent writes or replay a suspended tab. At high
        // speed a single request may settle up to four ordinary ticks.
        const count = Math.min(speed, 4, 1 + Math.floor((now - due) / period))
        due = Math.max(now, due + count * period)
        const reply = await send({ op: 'tick', count })
        if (!reply || reply.world.state === 'lost' || reply.world.state === 'won') return
      }
      if (active)
        timer = window.setTimeout(step, document.hidden ? period : Math.max(4, due - performance.now()))
    }
    timer = window.setTimeout(step, period)
    return () => {
      active = false
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', resetClock)
    }
  }, [running, speed, send])
  function open(name: ModalName) {
    pop('')
    setModal(name)
    setToast(undefined)
  }
  function close() {
    setModal(undefined)
    pop('')
  }
  function center(point?: Point) {
    setFocusPoint(point)
    zoomTo(1)
    resetCam((n) => n + 1)
    setHover(undefined)
  }
  function changeZoom(n: number) {
    const min = g?.mode === 'tutorial' ? (innerWidth < 740 ? 0.52 : 0.72) : (0.42 * 15) / (g?.size || 15)
    zoomTo(Math.min(3.25, Math.max(min, n)))
  }
  function cancel() {
    pop('')
    pick(undefined)
    setBuild(undefined)
    setOrder(undefined)
  }
  function jump(p: Point) {
    cancel()
    if (!g) return
    focusRoom(roomOf(p, g.size))
    center(p)
    pick(p)
    close()
  }
  function go(r: Room, offset?: Point) {
    focusRoom((id) => {
      if (!offset || !g) return r.id
      const current = g.rooms[id] || r
      return g.rooms[roomOf({ x: current.cx + offset.x, y: current.cy + offset.y }, g.size)]?.id || id
    })
    center()
    const pinned = typeof selected === 'string' && d?.world.units[selected]
    if (!order && !(pinned && pinned.side === 'me' && movable(pinned))) cancel()
    close()
  }
  function locate(u: Unit) {
    cancel()
    pick(u.id)
    if (!g) return
    focusRoom(roomOf(u, g.size))
    center({ x: u.x, y: u.y })
    close()
  }
  async function dispatch(u: Unit, r: Room, assault = false) {
    const response = await send({
      op: 'order',
      action: assault ? 'assault' : 'move',
      id: u.id,
      x: r.x,
      y: r.y,
    })
    if (response) {
      locate(u)
      center()
      focusRoom(r.id)
      notify(t('commanded'))
    }
  }
  async function start(
    slot: number,
    mode?: Mode,
    seed?: number,
    text?: string,
    overwrite = false,
    size = 15
  ) {
    setPlaying(false)
    const data = await send(
      text !== undefined
        ? { op: 'restore', slot, text, overwrite }
        : mode
          ? { op: 'new', mode, seed, slot, overwrite, size }
          : { op: 'switch', slot }
    )
    if (data) {
      cancel()
      setLayer('nature')
      setSpeed(1)
      center()
      focusRoom(data.world.capital || '0,0')
      if (data.world.state === 'playing' || data.world.state === 'endless') close()
    }
  }
  function openCards(unit?: Unit, port = 0, recipe?: string) {
    setCardTarget({ id: unit?.id, port, recipe })
    open('cards')
  }
  function buildWith(tool: ToolName) {
    if (!d || finished) return
    setToast(undefined)
    const kind: Kind = tool === 'logger' || tool === 'miner' ? 'worker' : tool
    const key = d.world.mode === 'tutorial' ? (kind === 'worker' ? tool : d.rules.defaults[kind]) : null
    pick(undefined)
    setOrder(undefined)
    pop('')
    setBuild(build?.tool === tool ? undefined : { kind, tool, card: key || null })
    if (sfx) sound('pick')
  }
  function toggleClock() {
    if (guest) return
    if (waiting) return open('worlds')
    if (finished) {
      open('outcome')
      return
    }
    pop('')
    setPlaying((p) => !p)
  }
  useLayoutEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        e.repeat ||
        modal ||
        /INPUT|TEXTAREA|SELECT/.test((e.target as HTMLElement)?.tagName)
      )
        return
      if (e.code === 'Space') {
        e.preventDefault()
        toggleClock()
      }
      if (!guest && !waiting && e.code === 'Period' && !running && !finished) void send({ op: 'tick' })
      if (e.key === 'Escape') cancel()
      if (r && g && g.mode !== 'tutorial' && e.key.startsWith('Arrow')) {
        const step: Record<string, Point> = {
          ArrowRight: { x: g.size, y: 0 },
          ArrowLeft: { x: -g.size, y: 0 },
          ArrowUp: { x: 0, y: -g.size },
          ArrowDown: { x: 0, y: g.size },
        }
        const offset = step[e.key]
        if (offset) {
          e.preventDefault()
          const neighbor = g.rooms[roomOf({ x: r.cx + offset.x, y: r.cy + offset.y }, g.size)]
          if (neighbor) go(neighbor, offset)
        }
      }
      if (/^[1-7]$/.test(e.key) && palette[Number(e.key) - 1]) buildWith(palette[Number(e.key) - 1])
      if (e.key === '?' || e.key === 'h') open('help')
      if (e.key === 'm') open('map')
      if (e.key === 'c') openCards()
      if (e.key === '0') center()
      if (e.key === '+' || e.key === '=') changeZoom(zoom * 1.18)
      if (e.key === '-') changeZoom(zoom / 1.18)
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })
  if (failure === 'invite' || failure === 'duelInvite')
    return (
      <Join
        duel={failure === 'duelInvite'}
        t={t}
        lang={lang}
        language={setLang}
        ready={() => {
          setFailure('')
          void send({ op: 'read' })
        }}
      />
    )
  if (!d || !g || !r || failure)
    return (
      <div className="loading">
        <img src="./isle.svg" alt="" />
        <span className="brand">Ordiva</span>
        <strong>{t(failure || (standalone ? 'loadingWeb' : 'loading'))}</strong>
        {failure ? (
          <button className="primary" onClick={() => location.reload()}>
            <RotateCcw size={16} />
            {t('retry')}
          </button>
        ) : (
          <div className="loadline" />
        )}
      </div>
    )
  const unit =
    typeof selected === 'string'
      ? g.units[selected]
      : selected
        ? Object.values(g.units).find((u) => same(u, selected))
        : undefined
  const cell =
    unit || (typeof selected === 'object' && g.rooms[roomOf(selected, g.size)] ? selected : undefined)
  const room = r,
    data = d,
    world = g
  const orderer = order ? g.units[order.id] : undefined
  const placementRoom = (hover && g.rooms[roomOf(hover, g.size)]) || room
  const buildLink = hover && link(g, d.rules, hover, placementRoom.id)
  const quote = build && data.rules.plans[build.kind]
  const fee = quote && buildLink ? shipping(d.rules, buildLink.hops, quote, !!build?.card) : 0
  const hasInspector = !!cell && !build && !orderer
  async function selectCell(p: Point) {
    if (popover) {
      pop('')
      return
    }
    const target = Object.values(world.units).find((u) => same(u, p))
    if (build) {
      const res = await send({ op: 'build', kind: build.kind, card: build.card, ...p })
      if (res) {
        setBuild(undefined)
        notify(t('queued', t(build.tool), data.rules.times[build.kind]))
      }
      return
    }
    if (orderer) {
      const tile = world.tiles.find((o) => same(o, p))
      const assault =
        order?.assault ||
        (world.enemyCapital &&
          orderer.kind === 'guard' &&
          ((target?.side === 'enemy' &&
            distance(target, orderer) > (data.rules.plans.guard.range || 0)) ||
            (!target &&
              world.rooms[roomOf(p, world.size)].enemy &&
              same(world.rooms[roomOf(p, world.size)], p))))
      const cmd = assault
        ? { op: 'order', action: 'assault', id: orderer.id, ...p }
        : target
          ? { op: 'attack', id: orderer.id, target: target.id }
          : {
              op: 'order',
              id: orderer.id,
              action: tile?.kind === 'tree' ? 'fell' : tile?.kind === 'crystal' ? 'mine' : 'move',
              ...p,
            }
      if (await send(cmd)) {
        cancel()
        if (movable(orderer)) pick(orderer.id)
        notify(t('commanded'))
      }
      return
    }
    if (sfx) sound('pick')
    pick(target?.id || p)
  }
  const banner = toast ? (
    <div className={'toast ' + (toast.error ? 'error' : '')} role="status">
      {toast.error ? <AlertCircle size={18} /> : <Check size={18} />} {toast.text}
    </div>
  ) : undefined
  const context = {
    t,
    lang,
    d,
    send,
    close,
    notify,
    toast: banner,
    refreshHost: (host: NonNullable<Data['host']>) =>
      setData((prev) => (prev ? { ...prev, host } : prev)),
  }
  const resource = (k: 'credit' | 'wood' | 'alloy' | 'chip' | 'token', n: number) => (
    <button
      className="resource"
      data-item={k}
      key={k}
      title={t(k) + ' · ' + t(k + 'Tip')}
      onClick={() => pop(popover === k ? '' : k)}
    >
      <Icon name={k} size={33} />
      <span>
        <small>{t(k)}</small>
        <b>{r.enemy && k !== 'token' ? '?' : n.toLocaleString(lang)}</b>
      </span>
    </button>
  )
  const playLabel = t(playing ? 'pause' : 'play')
  const cardUnit = cardTarget.id ? g.units[cardTarget.id] : undefined
  const dialogs: Partial<Record<ModalName, ReactNode>> = {
    help: <Help />,
    worlds: <Worlds start={start} />,
    log: <Log jump={jump} />,
    lab: <Lab room={room} automate={(forge, recipe) => openCards(forge, 0, recipe)} />,
    map: (
      <WorldMap
        room={room}
        go={go}
        locate={locate}
        dispatch={dispatch}
        active={orderer || unit}
        ordering={!!orderer}
      />
    ),
    layers: <LayersDialog layer={layer} setLayer={setLayer} />,
    cards: <CardsDialog unit={cardUnit} port={cardTarget.port} recipe={cardTarget.recipe} />,
    outcome: <Outcome reset={() => open('worlds')} />,
    settings: (
      <Settings
        setLang={setLang}
        sfx={sfx}
        setSfx={setSfx}
        reduce={reduce}
        setReduce={setReduce}
        help={() => open('help')}
      />
    ),
  }
  const hint = g.mode === 'tutorial' ? d.rules.lessons[g.lesson] : ''
  const nextTool = hint === 'timber' ? 'logger' : hint
  return (
    <Context.Provider value={context}>
      <main
        className={'game ' + (hasInspector ? 'inspecting ' : '') + (reduce ? 'reduce' : '')}
        onPointerDownCapture={() => {
          if (sfx) unlock()
        }}
      >
        <Board
          g={g}
          rules={d.rules}
          rev={d.rev}
          room={room}
          selected={cell}
          build={build}
          order={!!orderer}
          layer={layer}
          zoom={zoom}
          focusPoint={focusPoint}
          reset={reset}
          speed={speed}
          reduce={reduce}
          onCell={selectCell}
          onCancel={cancel}
          onHover={setHover}
          onRoom={focusRoom}
          onZoom={changeZoom}
          label={t('board')}
        />
        <header className="top">
          <button className="surface identity" onClick={() => open('worlds')} aria-label={t('worlds')}>
            <img src="./isle.svg" alt="" />
            <span className="brand">Ordiva</span>
            <span className="worldName">
              {t(g.mode === 'duel' ? 'duel' : guest ? 'guest' : d.lan?.active ? 'teamPlay' : g.mode)}
            </span>
            <ChevronDown size={17} strokeWidth={3} />
          </button>
          <div className="surface stock">
            {resource('credit', r.credit)}
            {resource('wood', r.wood)}
            {resource('alloy', r.alloy)}
            {resource('chip', r.chips)}
            {d.host?.enabled && resource('token', d.host.tokens)}
            {['credit', 'wood', 'alloy', 'chip', 'token'].includes(popover) && (
              <div className="surface resourceTip">
                <b>{t(popover)}</b>
                <p>{t(popover + 'Tip')}</p>
                {popover === 'chip' && room.core && !room.enemy && <ChipWorks room={room} />}
              </div>
            )}
          </div>
          <div className="surface clock">
            {guest ? (
              <b className="guestBadge">{t(g.mode === 'duel' ? 'duel' : 'guest')}</b>
            ) : (
              <>
                <button className="run" aria-label={playLabel} title={playLabel} onClick={toggleClock}>
                  {playing ? (
                    <Pause size={20} fill="currentColor" />
                  ) : (
                    <Play size={20} fill="currentColor" />
                  )}
                </button>
                <Tool
                  className="step plain"
                  icon={StepForward}
                  label={t('step')}
                  disabled={playing || finished || waiting}
                  onClick={() => send({ op: 'tick' })}
                />
                <button
                  className="speed"
                  aria-label={t('speed')}
                  onClick={() => setSpeed(speed === 8 ? 1 : speed * 2)}
                >
                  {speed}×
                </button>
              </>
            )}
            <div className="time">
              <Clock3 size={16} />
              <b>{t('tick', g.tick)}</b>
            </div>
          </div>
          <div className="surface menu">
            <Tool
              className="plain audio"
              icon={sfx ? Volume2 : VolumeX}
              label={t('sound')}
              onClick={() => {
                unlock()
                if (!sfx) sound('tap')
                setSfx(!sfx)
              }}
            />
            <Tool
              className="plain"
              icon={Settings2}
              label={t('settings')}
              onClick={() => open('settings')}
            />
          </div>
        </header>
        <Mission
          playing={playing}
          start={toggleClock}
          open={open}
          choose={buildWith}
          finished={finished}
        />
        <div className="rail left">
          <Tool icon={SquareStack} label={t('deck')} className="surface" onClick={() => openCards()}>
            <span>{t('deck')}</span>
          </Tool>
          <Tool
            icon={FlaskConical}
            label={t('resources')}
            className={'surface ' + (hint === 'recipe' ? 'highlight' : '')}
            onClick={() => open('lab')}
          >
            <span>{t('resources')}</span>
          </Tool>
          <Tool icon={ScrollText} label={t('log')} className="surface" onClick={() => open('log')}>
            <span>{t('log')}</span>
          </Tool>
          <Tool icon={CircleHelp} label={t('help')} className="surface" onClick={() => open('help')}>
            <span>{t('help')}</span>
          </Tool>
        </div>
        <div className="rail right">
          <Tool icon={Map} label={t('overview')} className="surface mapBtn" onClick={() => open('map')}>
            <b>{roomName(room)}</b>
          </Tool>
          <Tool
            icon={Layers}
            label={t('layers')}
            className={'surface ' + (layer === 'nature' ? '' : 'highlight')}
            onClick={() => open('layers')}
          />
          <div className="surface zoom">
            <Tool
              icon={Plus}
              className="plain"
              label={t('zoomIn')}
              onClick={() => changeZoom(zoom * 1.2)}
            />
            <Tool icon={Crosshair} className="plain" label={t('center')} onClick={() => center()} />
            <Tool
              icon={Minus}
              className="plain"
              label={t('zoomOut')}
              onClick={() => changeZoom(zoom / 1.2)}
            />
          </div>
        </div>
        {hover && g.rooms[roomOf(hover, g.size)] && (
          <div className="coords">
            {roomName(g.rooms[roomOf(hover, g.size)])} · {t('localCoord')} ({local(hover.x, g.size)},{' '}
            {local(hover.y, g.size)}) · {t('worldCoord')} ({hover.x}, {hover.y})
          </div>
        )}
        {layer !== 'nature' && (
          <button className="surface layerTag" onClick={() => setLayer('nature')}>
            <Layers size={16} />
            {layer.startsWith('custom:') ? layer.slice(7) : t(layer)}
            <X size={15} />
          </button>
        )}
        {hasInspector && (
          <Inspector
            key={unit?.id || keyOf(cell!)}
            cell={cell!}
            u={unit}
            exit={cancel}
            viewed={r.id}
            locate={locate}
            overview={() => open('map')}
            order={(assault = false) => setOrder({ id: unit!.id, assault })}
            cards={openCards}
          />
        )}
        {build && (
          <aside className="placement surface">
            <div className="row wraps">
              <Hammer size={17} />
              <b>
                {t('place', t(build.tool))} · {t('duration', d.rules.times[build.kind])}
              </b>
              <Cost price={{ ...quote, credit: (quote?.credit || 0) + fee }} card={!!build.card} />
              {fee > 0 && <small>{t('transit', fee)}</small>}
              <Tool className="circle" icon={X} label={t('cancel')} onClick={cancel} />
            </div>
            <p>
              {d.rules.producers[build.kind] === 'core'
                ? t('buildSight')
                : t('buildNear', d.rules.deployReach, t(d.rules.producers[build.kind]))}
              {build.card === null && d.rules.operations[build.kind] ? ' · ' + t('static') : ''}
              {build.card && placementRoom.core && !placementRoom.enemy && g.mode !== 'tutorial' && (
                <span className={placementRoom.chips < d.rules.chipFee ? 'danger' : ''}>
                  {' · '}
                  {roomName(placementRoom)} {t('chip')} {placementRoom.chips}
                </span>
              )}
            </p>
            {d.rules.operations[build.kind] && (
              <label className="row">
                {t('autoCard')}
                <select
                  className="grow"
                  value={build.card || ''}
                  onChange={(e) => setBuild({ ...build, card: e.target.value || null })}
                >
                  <option value="">{t('noCard')}</option>
                  {Object.entries(g.library)
                    .filter(([, c]) => c.target === build.kind && available(c, g))
                    .map(([k]) => (
                      <option value={k} key={k}>
                        {cardName(k, data, t)}
                      </option>
                    ))}
                </select>
              </label>
            )}
          </aside>
        )}
        {orderer && (
          <aside className="surface placement row">
            {g.mode !== 'tutorial' && movable(orderer) ? (
              <button className="soft" onClick={() => open('map')}>
                <Map size={17} />
                {roomName(r)}
              </button>
            ) : (
              <MousePointerClick size={19} />
            )}
            <b>
              {t(
                order?.assault
                  ? 'assaultHint'
                  : orderer.kind === 'worker'
                    ? 'orderHint'
                    : orderer.kind === 'guard'
                      ? 'orderGuard'
                      : 'orderShip'
              )}
            </b>
            <Tool className="circle" label={t('cancel')} icon={X} onClick={cancel} />
          </aside>
        )}
        <nav
          className={'buildbar surface ' + (g.mode !== 'tutorial' ? 'free' : '')}
          aria-label={t('build')}
        >
          {palette.map((k, i) => {
            const kind = k === 'miner' || k === 'logger' ? 'worker' : k
            const price = d.rules.plans[kind]
            const active = build?.tool === k,
              mark = !build && k === nextTool
            return (
              <button
                className={'buildTool ' + (mark ? 'next' : '')}
                key={k}
                data-tool={k}
                aria-label={t(k)}
                disabled={!!finished}
                aria-pressed={active}
                onClick={() => buildWith(k)}
              >
                <kbd>{i + 1}</kbd>
                <Icon name={k === 'miner' ? 'worker' : k} size={54} />
                <b>{t(k)}</b>
                {!build && (
                  <span className="toolTip surface">
                    <b>
                      {t(k)} · {t('duration', d.rules.times[kind])}
                    </b>
                    <span>{t(k + 'Desc')}</span>
                    <Cost price={price} card={g.mode === 'tutorial' && !!d.rules.defaults[kind]} />
                  </span>
                )}
              </button>
            )
          })}
        </nav>
        {!modal && banner}
        {modal && dialogs[modal]}
      </main>
    </Context.Provider>
  )
}

function Mission({
  playing,
  start,
  open,
  choose,
  finished,
}: {
  playing: boolean
  start: () => void
  open: (k: ModalName) => void
  choose: (k: ToolName) => void
  finished?: boolean
}) {
  const {
    t,
    d: { world: g, rules, lan },
    send,
  } = useUI()
  const [collapsed, set] = useState(false)
  const a = g.lesson
  const lesson = rules.lessons[a] || 'finished',
    tutorial = g.mode === 'tutorial'
  const danger = Object.values(g.units).some((u) => u.side !== 'me')
  const waiting = g.mode === 'duel' && !lan?.guest && !lan?.joined
  const battle = !!g.capital
  const prep = g.nextWave ? g.nextWave - g.tick : 0
  const wave = t('wave', g.wave, g.target)
  const end = g.state === 'endless'
  const hasWorker = Object.values(g.units).some((u) => u.side === 'me' && u.kind === 'worker')
  const task = lesson === 'timber' ? 'logger' : lesson
  const made = Object.values(g.units).some((u) =>
    task === 'logger' ? u.kind === 'worker' && u.cards[0] === 'logger' : u.job?.kind === task
  )
  const action = tutorial && tools.some((key) => key === task) && !made ? (task as ToolName) : undefined
  const showRun = !playing && (lesson === 'income' || made || lesson === 'alloy' || lesson === 'battle')
  const free = g.mode === 'peaceful' || end
  return (
    <div className={'mission surface ' + (collapsed ? 'collapsed' : '')}>
      <button className="questLine" aria-expanded={!collapsed} onClick={() => set(!collapsed)}>
        {tutorial ? <Compass size={18} /> : <MountainSnow size={18} />}
        <span>{t(tutorial ? 'guide' : 'quests')}</span>
        <b>{tutorial ? Math.min(a + 1, 8) + ' / 8' : free || battle ? t('tick', g.tick) : wave}</b>
        {collapsed ? <ChevronDown size={15} /> : <ChevronUp size={15} />}
      </button>
      {!collapsed && (
        <div className="missionBody">
          {tutorial && !end && (
            <div className="progress">
              {rules.lessons.map((k, i) => (
                <span key={k} className={i < a ? 'done' : i === a ? 'active' : ''} />
              ))}
            </div>
          )}
          <h2>
            {finished
              ? t(battle && g.state === 'won' ? 'battleWon' : g.state)
              : end
                ? t('endless')
                : tutorial
                  ? t('goal_' + lesson)
                  : t(g.mode)}
          </h2>
          <p>
            {g.capital && g.enemyCapital
              ? finished
                ? t(g.state === 'won' ? 'battleWin' : 'battleLost')
                : waiting
                  ? t('awaitGuest')
                  : t('battleGoal', roomName(g.rooms[g.capital]), roomName(g.rooms[g.enemyCapital]))
              : t(
                  finished
                    ? g.state === 'won'
                      ? 'endWin'
                      : 'endLost'
                    : end
                      ? 'freeGoal'
                      : tutorial
                        ? 'guide_' + lesson
                        : !hasWorker
                          ? 'firstWorker'
                          : free
                            ? 'freeGoal'
                            : 'expandGoal'
                )}
          </p>
          {!end && tutorial && lesson === 'alloy' && (
            <span className="row">
              <Icon name="alloy" size={24} />
              {g.stats.forged} / 3
            </span>
          )}
          {!tutorial && g.mode === 'frontier' && (
            <small>
              {t('baseCount')} {Object.values(g.rooms).filter((v) => v.core).length} / 2
            </small>
          )}
          <div className="row questActions">
            {finished ? (
              <button className="primary" onClick={() => open('outcome')}>
                {t('endName')}
              </button>
            ) : waiting ? (
              <button className="primary" onClick={() => open('worlds')}>
                {t('inviteOpponent')}
              </button>
            ) : battle ? (
              <button className="soft" onClick={() => open('map')}>
                <Map size={16} />
                {t('battleMap')}
              </button>
            ) : lan?.guest ? (
              <span className="meta">{t('guestInfo')}</span>
            ) : free ? (
              <button className="soft" disabled={danger} onClick={() => send({ op: 'wave' })}>
                <ShieldAlert size={17} />
                {t('summon')}
              </button>
            ) : tutorial && lesson === 'recipe' ? (
              <button className="primary" onClick={() => open('lab')}>
                <FlaskConical size={16} />
                {t('invent')}
              </button>
            ) : action ? (
              <button className="primary" onClick={() => choose(action)}>
                <Hammer size={16} />
                {t(action)}
              </button>
            ) : showRun ? (
              <button className="primary" onClick={start}>
                <Play size={14} fill="currentColor" />
                {t(g.tick === 0 ? 'launched' : 'continue')}
              </button>
            ) : (
              <span className="row meta">
                <Target size={15} />
                {tutorial && lesson === 'battle' ? wave : t('tick', g.tick)}
              </span>
            )}
            {!end && tutorial && a < 8 && !finished && (
              <button className="skip" onClick={() => send({ op: 'lesson' })}>
                {t('skip')}
                <ChevronRight size={14} />
              </button>
            )}
          </div>
        </div>
      )}
      {(danger || prep > 0) && !finished && (
        <div className={'warning ' + (danger ? 'danger' : '')}>
          <Flag size={15} />
          {danger ? t(battle ? 'spotted' : 'incoming') : t('nextWave', g.wave + 1, prep)}
        </div>
      )}
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
