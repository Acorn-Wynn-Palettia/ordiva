import { useState, useEffect, useRef, useCallback, type ReactNode } from 'react'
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
import { Icon, Tool, Context, Cost, cardName, useUI } from './ui'
import { translator, type Lang } from './i18n'
import {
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
import { keepAlive, play, standalone } from './transport'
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
const tools = ['miner', 'logger', 'tower', 'wall', 'forge', 'guard', 'beacon'] as const
type ToolName = (typeof tools)[number] | 'worker'
const freeTools: ToolName[] = ['worker', 'tower', 'wall', 'forge', 'guard', 'beacon']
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
    [order, setOrder] = useState<string>()
  const [cardTarget, setCardTarget] = useState<{ id?: string; port: number }>({ port: 0 })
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
  const running = playing && !modal && !finished
  const soundOn = useRef(sfx)
  soundOn.current = sfx
  const langNow = useRef(lang)
  langNow.current = lang
  const send = useCallback(
    (cmd: Command): Promise<Data | undefined> => {
      const task = queue.current.then(async () => {
        try {
          let data = await play({ ...cmd, rev: revision.current })
          if ((cmd.op === 'read' || cmd.op === 'switch') && data.away) {
            data = await play({ op: 'wake', rev: data.rev })
            if (data.result) notify(translator(langNow.current)('caught', data.result))
          }
          revision.current = data.rev
          setData(data)
          if (data.world.state === 'won' || data.world.state === 'lost') {
            setPlaying(false)
            setModal('outcome')
            if (soundOn.current) sound(data.world.state === 'won' ? 'win' : 'fail')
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
            focusRoom('0,0')
            const latest = await play({ op: 'read' }).catch(() => undefined)
            if (latest) {
              revision.current = latest.rev
              setData(latest)
            }
          }
          if (cmd.op === 'read' || key === 'disconnected' || key === 'saveError') {
            setPlaying(false)
            setFailure(key)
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
  function center() {
    zoomTo(1)
    resetCam((n) => n + 1)
    setHover(undefined)
  }
  function changeZoom(n: number) {
    zoomTo(Math.min(3.25, Math.max(innerWidth < 740 ? 0.52 : 0.72, n)))
  }
  function cancel() {
    pop('')
    pick(undefined)
    setBuild(undefined)
    setOrder(undefined)
  }
  function jump(p: Point) {
    cancel()
    focusRoom(roomOf(p))
    center()
    pick(p)
    close()
  }
  function go(r: Room) {
    focusRoom(r.id)
    center()
    if (!order) cancel()
    close()
  }
  async function start(slot: number, mode?: Mode, seed?: number) {
    setPlaying(false)
    const data = await send(
      mode ? { op: 'new', mode, seed, slot, overwrite: true } : { op: 'switch', slot }
    )
    if (data) {
      cancel()
      setLayer('nature')
      setSpeed(1)
      center()
      focusRoom('0,0')
      if (data.world.state === 'playing' || data.world.state === 'endless') close()
    }
  }
  function openCards(unit?: Unit, port = 0) {
    setCardTarget({ id: unit?.id, port })
    open('cards')
  }
  function buildWith(tool: ToolName) {
    if (!d || finished) return
    const kind: Kind = tool === 'logger' || tool === 'miner' ? 'worker' : tool
    const key = d.world.mode === 'tutorial' ? (kind === 'worker' ? tool : d.rules.defaults[kind]) : null
    pick(undefined)
    setOrder(undefined)
    pop('')
    setBuild(build?.tool === tool ? undefined : { kind, tool, card: key || null })
    if (sfx) sound('pick')
  }
  function toggleClock() {
    if (finished) {
      open('outcome')
      return
    }
    pop('')
    setPlaying((p) => !p)
  }
  useEffect(() => {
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
      if (e.code === 'Period' && !running && !finished) void send({ op: 'tick' })
      if (e.key === 'Escape') cancel()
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
  const cell = unit || (typeof selected === 'object' ? selected : undefined)
  const room = r,
    data = d,
    world = g
  const hasInspector = !!cell && !build && !order
  const orderer = order ? g.units[order] : undefined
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
        notify(t('built', t(build.tool)))
      }
      return
    }
    if (orderer) {
      const tile = world.tiles.find((o) => same(o, p))
      const cmd = target
        ? { op: 'attack', id: orderer.id, target: target.id }
        : {
            op: 'order',
            id: orderer.id,
            action: tile?.kind === 'tree' ? 'fell' : tile?.kind === 'crystal' ? 'mine' : 'move',
            ...p,
          }
      if (await send(cmd)) {
        cancel()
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
        <b>{n.toLocaleString(lang)}</b>
      </span>
    </button>
  )
  const playLabel = t(playing ? 'pause' : 'play')
  const cardUnit = cardTarget.id ? g.units[cardTarget.id] : undefined
  const dialogs: Partial<Record<ModalName, ReactNode>> = {
    help: <Help />,
    worlds: <Worlds start={start} />,
    log: <Log jump={jump} />,
    lab: <Lab room={room} />,
    map: <WorldMap room={room} go={go} />,
    layers: <LayersDialog layer={layer} setLayer={setLayer} />,
    cards: <CardsDialog unit={cardUnit} port={cardTarget.port} />,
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
          order={!!order}
          layer={layer}
          zoom={zoom}
          reset={reset}
          speed={speed}
          reduce={reduce}
          onCell={selectCell}
          onCancel={cancel}
          onHover={setHover}
          onZoom={changeZoom}
          label={t('board')}
        />
        <header className="top">
          <button className="surface identity" onClick={() => open('worlds')} aria-label={t('worlds')}>
            <img src="./isle.svg" alt="" />
            <span className="brand">Ordiva</span>
            <span className="worldName">{t(g.mode)}</span>
            <ChevronDown size={17} strokeWidth={3} />
          </button>
          <div className="surface stock">
            {resource('credit', r.credit)}
            {resource('wood', r.wood)}
            {resource('alloy', r.alloy)}
            {resource('chip', g.chips)}
            {d.host?.enabled && resource('token', d.host.tokens)}
            {['credit', 'wood', 'alloy', 'chip', 'token'].includes(popover) && (
              <div className="surface resourceTip">
                <b>{t(popover)}</b>
                <p>{t(popover + 'Tip')}</p>
                {popover === 'chip' && (
                  <button className="soft" onClick={() => send({ op: 'chips', room: room.id })}>
                    {t('chips')}
                    <Cost price={d.rules.prices.chips} />
                  </button>
                )}
              </div>
            )}
          </div>
          <div className="surface clock">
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
              disabled={playing || finished}
              onClick={() => send({ op: 'tick' })}
            />
            <button
              className="speed"
              aria-label={t('speed')}
              onClick={() => setSpeed(speed === 8 ? 1 : speed * 2)}
            >
              {speed}×
            </button>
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
            <Tool icon={Crosshair} className="plain" label={t('center')} onClick={center} />
            <Tool
              icon={Minus}
              className="plain"
              label={t('zoomOut')}
              onClick={() => changeZoom(zoom / 1.2)}
            />
          </div>
        </div>
        {hover && roomOf(hover) === r.id && (
          <div className="coords">
            {t('localCoord')} ({local(hover.x)}, {local(hover.y)}) · {t('worldCoord')} ({hover.x},{' '}
            {hover.y})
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
            order={() => setOrder(unit!.id)}
            cards={openCards}
          />
        )}
        {build && (
          <aside className="placement surface">
            <div className="row wraps">
              <Hammer size={17} />
              <b>{t('building', t(build.tool))}</b>
              <Cost price={data.rules.plans[build.kind]} card={!!build.card} />
              <Tool className="circle" icon={X} label={t('cancel')} onClick={cancel} />
            </div>
            <p>
              {t(build.kind === 'worker' || build.kind === 'guard' ? 'buildNear' : 'chooseSpot')}
              {build.card === null && d.rules.operations[build.kind] ? ' · ' + t('static') : ''}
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
                    .filter(([, c]) => c.target === build.kind)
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
            <MousePointerClick size={19} />
            <b>{t(orderer.kind === 'worker' ? 'orderHint' : 'orderGuard')}</b>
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
                    <b>{t(k)}</b>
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
    d: { world: g, rules },
    send,
  } = useUI()
  const [collapsed, set] = useState(false)
  const a = g.lesson
  const lesson = rules.lessons[a] || 'finished',
    tutorial = g.mode === 'tutorial'
  const danger = Object.values(g.units).some((u) => u.side === 'wild')
  const prep = g.nextWave ? g.nextWave - g.tick : 0
  const wave = t('wave', g.wave, g.target)
  const end = g.state === 'endless'
  const hasWorker = Object.values(g.units).some((u) => u.kind === 'worker')
  const task = lesson === 'timber' ? 'logger' : lesson
  const made =
    task === 'logger' &&
    Object.values(g.units).some((u) => u.kind === 'worker' && u.cards[0] === 'logger')
  const action = tutorial && tools.some((key) => key === task) && !made ? (task as ToolName) : undefined
  const showRun = !playing && (lesson === 'income' || made || lesson === 'alloy' || lesson === 'battle')
  const free = g.mode === 'peaceful' || end
  return (
    <div className={'mission surface ' + (collapsed ? 'collapsed' : '')}>
      <button className="questLine" aria-expanded={!collapsed} onClick={() => set(!collapsed)}>
        {tutorial ? <Compass size={18} /> : <MountainSnow size={18} />}
        <span>{t(tutorial ? 'guide' : 'quests')}</span>
        <b>{tutorial ? Math.min(a + 1, 8) + ' / 8' : free ? t('tick', g.tick) : wave}</b>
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
            {finished ? t(g.state) : end ? t('endless') : tutorial ? t('goal_' + lesson) : t(g.mode)}
          </h2>
          <p>
            {t(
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
          {danger ? t('incoming') : t('nextWave', g.wave + 1, prep)}
        </div>
      )}
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<App />)
