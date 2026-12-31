import { useState, type ReactNode } from 'react'
import {
  Dices,
  Download,
  Upload,
  Trash2,
  HeartPulse,
  ArrowRight,
  ArrowLeft,
  Shield,
  BookOpen,
  Settings2,
  FlaskConical,
  Map,
  ScrollText,
  Crosshair,
  Flag,
  Layers,
  Check,
  Plus,
  Volume2,
  PanelLeft,
  House,
  Route,
  ChevronRight,
  X,
  BookOpenText,
  Target,
  RotateCcw,
  Play,
  SquareStack,
  Pause,
  Anvil,
  Hand,
} from 'lucide-react'
import { ChipWorks, Cost, Icon, Modal, NumberField, Tool, cardName, useUI } from './ui'
import {
  distance,
  unitLink,
  shipping,
  carrier,
  keyOf,
  local,
  movable,
  roomName,
  roomOf,
  same,
  type Room,
  type Point,
  type Mode,
  type Unit,
} from './model'
import type { Lang } from './i18n'
import { standalone } from './transport'
import { Coop } from './Coop'

const modeIcons = {
  tutorial: 'core',
  frontier: 'guard',
  peaceful: 'tree',
  rival: 'tower',
  duel: 'raider',
} as const
const modes = (Object.keys(modeIcons) as Mode[]).filter((m) => !standalone || m !== 'duel')
const roomLabel = (r: Room) => (r.enemy ? 'enemyBase' : r.core ? 'core' : 'site')

export function Worlds({
  start,
  next = false,
}: {
  next?: boolean
  start: (
    slot: number,
    mode?: Mode,
    seed?: number,
    text?: string,
    overwrite?: boolean,
    size?: number,
    difficulty?: string
  ) => void
}) {
  const { t, d, send, notify } = useUI()
  const [restoring, setRestoring] = useState(false)
  const [file, setFile] = useState<File>()
  async function download(slot: number) {
    const data = await send({ op: 'export', slot })
    if (typeof data?.result !== 'string') return
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([data.result], { type: 'application/json' }))
    link.download = `Ordiva-${slot + 1}-T${data.slots[slot]?.tick}.json`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(link.href), 60000)
  }
  async function restore(slot: number) {
    if (!file || file.size > 1024 * 1024 || !file.size) return notify(t('badSave'), true)
    try {
      const text = new TextDecoder('utf-8', { fatal: true }).decode(await file.arrayBuffer())
      start(slot, undefined, undefined, text, confirmed)
    } catch {
      notify(t('badSave'), true)
    }
  }
  const [chosen, choose] = useState<number | undefined>(() => {
    const empty = d.slots.findIndex((s) => !s)
    return next && empty >= 0 ? empty : undefined
  })
  const [size, setSize] = useState(d.rules.size)
  const [difficulty, chooseDifficulty] = useState('normal')
  const [mode, setMode] = useState<Mode>(next ? 'frontier' : 'tutorial')
  const [seed, setSeed] = useState(() => Math.floor(Math.random() * 1000000))
  const [confirmed, confirm] = useState(false)
  const battle = mode === 'rival' || mode === 'duel'
  const referenceSeed = battle ? 5 : 3
  return (
    <Modal title={t('worlds')} icon={PanelLeft}>
      {chosen === undefined ? (
        <div className="stack">
          {next && <p className="subpanel">{t('nextSlot')}</p>}
          {!standalone && <Coop />}
          {d.slots.map((s, i) => (
            <div className="row saveRow" key={i}>
              <Icon name={s ? modeIcons[s.mode] : 'site'} size={48} />
              <div className="grow">
                <strong>
                  {t('slot', i + 1)} {String(i) === d.slot ? '· ' + t('current') : ''}
                </strong>
                <p>
                  {s
                    ? t(s.mode) +
                      (s.difficulty ? ' · ' + t('ai_' + s.difficulty) : '') +
                      ' · ' +
                      s.size +
                      '×' +
                      s.size +
                      ' · ' +
                      t('tick', s.tick) +
                      ' · ' +
                      t(
                        (s.mode === 'duel' || s.mode === 'rival') && s.state === 'won'
                          ? 'battleWon'
                          : s.state
                      )
                    : t('empty')}
                </p>
              </div>
              <div className="row saveTools">
                {s && !(d.lan?.active && d.world.mode === 'duel' && d.world.state === 'playing') && (
                  <Tool
                    icon={Download}
                    label={t('backup')}
                    className="soft"
                    onClick={() => download(i)}
                  />
                )}
                {!d.lan?.active && (
                  <>
                    <Tool
                      icon={Upload}
                      label={t('restore')}
                      className="soft"
                      onClick={() => {
                        setRestoring(true)
                        choose(i)
                      }}
                    />
                    {s && d.slot !== String(i) && (
                      <button className="primary" onClick={() => start(i)}>
                        {t('loadSave')}
                      </button>
                    )}
                    <button className="soft" onClick={() => choose(i)}>
                      <Plus size={17} />
                      {t('newWorld')}
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
          {!d.lan?.guest && (
            <p>
              {t(standalone ? 'localSave' : 'desktopSave')} {t('transferInfo')}
            </p>
          )}
        </div>
      ) : (
        <div className="stack">
          <button
            className="inline"
            onClick={() => {
              choose(undefined)
              setRestoring(false)
              setFile(undefined)
              confirm(false)
            }}
          >
            <ArrowLeft size={16} />
            {t('slot', chosen + 1)}
          </button>
          {restoring ? (
            <div className="stack">
              <strong>{t('restore')}</strong>
              <p>{t('transferInfo')}</p>
              <label className="soft backupPicker">
                <Upload size={18} />
                <span>{file?.name || t('backupFile')}</span>
                <input
                  type="file"
                  accept=".json,application/json"
                  aria-label={t('backupFile')}
                  onChange={(e) => setFile(e.currentTarget.files?.[0])}
                />
              </label>
            </div>
          ) : (
            <>
              {modes.map((m) => (
                <button
                  key={m}
                  className="row choice"
                  aria-pressed={mode === m}
                  onClick={() => setMode(m)}
                >
                  <Icon name={modeIcons[m]} size={52} />
                  <span className="grow">
                    <strong>{t(m)}</strong>
                    <small>{t(m + 'Desc')}</small>
                  </span>
                  {mode === m && <Check />}
                </button>
              ))}
              {mode === 'rival' && (
                <div className="stack tight subpanel">
                  <label className="row">
                    <span className="grow">{t('difficulty')}</span>
                    <select
                      aria-label={t('difficulty')}
                      value={difficulty}
                      onChange={(e) => chooseDifficulty(e.target.value)}
                    >
                      {d.rules.difficulties.map((level) => (
                        <option key={level} value={level}>
                          {t('ai_' + level)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <small>{t('ai_' + difficulty + 'Help')}</small>
                </div>
              )}
              {mode !== 'tutorial' && (
                <label className="row">
                  <span className="grow">{t('roomSize')}</span>
                  <select
                    aria-label={t('roomSize')}
                    value={size}
                    onChange={(e) => setSize(Number(e.target.value))}
                  >
                    {d.rules.sizes.map((n) => (
                      <option key={n} value={n}>
                        {n} × {n}
                      </option>
                    ))}
                  </select>
                </label>
              )}
              {mode !== 'tutorial' && (size !== d.rules.size || seed !== referenceSeed) && (
                <div className="stack tight subpanel">
                  <small role="status">{t('islandRoutes', d.rules.signal)}</small>
                  <button
                    type="button"
                    className="soft"
                    onClick={() => {
                      setSize(d.rules.size)
                      setSeed(referenceSeed)
                    }}
                  >
                    {t('connectedMap', d.rules.size, referenceSeed)}
                  </button>
                </div>
              )}
              <div className="row">
                <NumberField label={t('seed')} n={seed} max={2147483647} set={setSeed} />
                <Tool
                  icon={Dices}
                  label={t('random')}
                  className="soft"
                  onClick={() => setSeed(Math.floor(Math.random() * 1000000))}
                />
              </div>
            </>
          )}
          {d.slots[chosen] && (
            <label className="row danger">
              <input type="checkbox" checked={confirmed} onChange={(e) => confirm(e.target.checked)} />
              {t('confirmReplace', chosen + 1)}
            </label>
          )}
          <button
            className="primary"
            disabled={(!!d.slots[chosen] && !confirmed) || (restoring && !file)}
            onClick={() =>
              restoring
                ? restore(chosen)
                : start(
                    chosen,
                    mode,
                    seed,
                    undefined,
                    confirmed,
                    mode === 'tutorial' ? d.rules.size : size,
                    mode === 'rival' ? difficulty : undefined
                  )
            }
          >
            {t(restoring ? 'restore' : d.slots[chosen] ? 'replace' : 'new')}
            <ArrowRight size={18} />
          </button>
        </div>
      )}
    </Modal>
  )
}

export function Settings({
  shortcuts,
  setLang,
  sfx,
  setSfx,
  reduce,
  setReduce,
  help,
}: {
  shortcuts: ReactNode
  setLang: (l: Lang) => void
  sfx: boolean
  setSfx: (n: boolean) => void
  reduce: boolean
  setReduce: (b: boolean) => void
  help: () => void
}) {
  const { d, t, lang, send } = useUI()
  return (
    <Modal title={t('settings')} icon={Settings2}>
      <div className="stack">
        <div className="row">
          <strong className="grow">{t('language')}</strong>
          <div className="tabs">
            <button aria-pressed={lang === 'zh'} onClick={() => setLang('zh')}>
              中文
            </button>
            <button aria-pressed={lang === 'en'} onClick={() => setLang('en')}>
              English
            </button>
          </div>
        </div>
        <div className="row">
          <Volume2 size={18} />
          <strong className="grow">{t('sound')}</strong>
          <button
            className="toggle"
            aria-label={t('sound')}
            aria-pressed={sfx}
            onClick={() => setSfx(!sfx)}
          >
            {t(sfx ? 'on' : 'off')}
          </button>
        </div>
        <div className="row">
          <Play size={18} />
          <strong className="grow">{t('motion')}</strong>
          <button
            className="toggle"
            aria-label={t('motion')}
            aria-pressed={reduce}
            onClick={() => setReduce(!reduce)}
          >
            {t(reduce ? 'on' : 'off')}
          </button>
        </div>
        {shortcuts}
        {!d.lan?.active && d.world.mode !== 'tutorial' && d.world.mode !== 'duel' && (
          <>
            <div className="row">
              <RotateCcw size={18} />
              <strong className="grow">{t('awayOption')}</strong>
              <button
                className="toggle"
                aria-label={t('awayOption')}
                aria-pressed={d.away}
                onClick={() => send({ op: 'away', enabled: !d.away })}
              >
                {t(d.away ? 'on' : 'off')}
              </button>
            </div>
            <p>{t('offlineDesc', d.awayMax)}</p>
          </>
        )}
        <button className="soft" onClick={help}>
          <BookOpen size={18} />
          {t('help')}
          <ChevronRight size={17} />
        </button>
        <p>
          {t(
            d.lan?.guest
              ? d.world.mode === 'duel'
                ? 'duelGuest'
                : 'guestInfo'
              : standalone
                ? 'localSave'
                : 'desktopSave'
          )}
        </p>
        <p className="meta">
          Ordiva · {d.version} · {t('seed')} {d.world.seed}
          {d.world.difficulty && ' · ' + t('ai_' + d.world.difficulty)}
        </p>
      </div>
    </Modal>
  )
}

export function Help() {
  const { t, d } = useUI()
  return (
    <Modal title={t('help')} icon={BookOpenText}>
      <div className="stack">
        {d.world.mode === 'frontier' && (
          <section className="subpanel stack tight">
            <h3>{t('frontierGuide')}</h3>
            <p>{t('frontierGoal')}</p>
            {d.rules.frontierLessons.map((step, i) => (
              <div key={step}>
                <b>
                  {i + 1} · {t('goal_' + step)}
                </b>
                <p>{t('guide_' + step, d.rules.signal)}</p>
              </div>
            ))}
          </section>
        )}
        {[
          ['controls', 'helpControl'],
          ['economy', 'helpEconomy'],
          ['deck', 'helpCards'],
          ['strategy', 'helpWorld'],
        ].map(([k, h]) => (
          <section key={k}>
            <h3>{t(k)}</h3>
            <p>{t(h)}</p>
          </section>
        ))}
      </div>
    </Modal>
  )
}

export function Log({ jump }: { jump: (p: Point) => void }) {
  const {
    t,
    d: { world: g },
  } = useUI()
  return (
    <Modal title={t('log')} icon={ScrollText}>
      <div className="stats">
        {Object.entries(g.stats).map(([k, v]) => (
          <div key={k}>
            <b>{v}</b>
            <small>{t(k === 'kills' && g.capital ? 'destroyed' : k)}</small>
          </div>
        ))}
      </div>
      {!g.log.length && <p>{t('logEmpty')}</p>}
      {g.log.map((entry, i) => (
        <div className="row logRow" key={i}>
          <small>{t('tick', entry.tick)}</small>
          <b className="grow">{t(entry.code, typeof entry.n === 'string' ? t(entry.n) : entry.n)}</b>
          {entry.pos && (
            <Tool
              icon={Crosshair}
              className="circle"
              label={t('locate')}
              onClick={() => jump({ x: entry.pos![0], y: entry.pos![1] })}
            />
          )}
        </div>
      ))}
    </Modal>
  )
}

export function Lab({ room, automate }: { room: Room; automate: (u: Unit, name: string) => void }) {
  const { t, d, send, notify } = useUI()
  const furnaces = Object.values(d.world.units).filter(
    (u) => u.home === room.id && u.kind === 'forge' && u.side === 'me' && !u.job && u.online
  )
  const [forgeId, setForgeId] = useState('')
  const forge = furnaces.find((u) => u.id === forgeId) || furnaces[0]
  const [name, setName] = useState(t('sampleName'))
  const [credit, setCredit] = useState(10),
    [wood, setWood] = useState(1),
    [value, setValue] = useState(14)
  const total = credit + wood * 8
  async function create() {
    const ok = await send({ op: 'recipe', room: room.id, name: name.trim(), credit, wood, value })
    if (ok) {
      setName('')
      notify(t('registered'))
    }
  }
  return (
    <Modal title={t('resources')} icon={FlaskConical}>
      <div className="stack">
        <div className="row">
          <strong className="grow">{t('room', roomName(room))}</strong>
          <Cost price={{ credit: room.credit, wood: room.wood, alloy: room.alloy }} />
        </div>
        {d.lan?.guest && d.world.mode !== 'duel' ? (
          <p>{t('guestRecipes')}</p>
        ) : (
          <>
            <div className="subpanel stack">
              <h3>{t('invent')}</h3>
              <label>
                {t('newName')}
                <input value={name} maxLength={16} onChange={(e) => setName(e.target.value)} />
              </label>
              <div className="fields">
                <NumberField label={t('credit')} n={credit} max={200} min={1} set={setCredit} />
                <NumberField label={t('wood')} n={wood} max={12} set={setWood} />
                <NumberField label={t('value')} n={value} max={200} min={2} set={setValue} />
              </div>
              <strong className={total <= value ? 'danger' : ''}>{t('worth', total, value)}</strong>
              <p>{t('registerInfo')}</p>
              <button
                className="primary"
                disabled={
                  total <= value || value < 2 || credit < 1 || !name.trim() || !room.core || room.enemy
                }
                onClick={create}
              >
                {t('recipe')}
                <Plus size={18} />
              </button>
            </div>
            {Object.keys(d.world.blueprints).length > 0 && (
              <div className="subpanel stack">
                {forge ? (
                  <label>
                    {t('productionAt')}
                    <select
                      aria-label={t('productionAt')}
                      value={forge.id}
                      onChange={(e) => setForgeId(e.target.value)}
                    >
                      {furnaces.map((u) => (
                        <option key={u.id} value={u.id}>
                          {t('forge')} #{u.id} · ({local(u.x, d.world.size)}, {local(u.y, d.world.size)})
                          · {cardName(u.cards[0], d, t)}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  <p>{t('forgeFirst')}</p>
                )}
                {forge && <small>{t('forgeAutomation')}</small>}
              </div>
            )}
          </>
        )}
        {Object.entries(d.world.blueprints).map(([k, s]) => (
          <div className="row wraps" key={k}>
            <span className="grow">
              <b>
                {k} × {room.custom[k] || 0}
              </b>
              <small>
                {t('value')} {s.value}
              </small>
            </span>
            <button
              className="soft"
              disabled={!room.core || room.enemy}
              onClick={() => send({ op: 'make', room: room.id, name: k })}
            >
              {t('make')} <Cost price={s} />
            </button>
            <button
              className="soft"
              disabled={!room.custom[k]}
              onClick={() => send({ op: 'recycle', room: room.id, name: k })}
            >
              {t('recycle')}
            </button>
            {(!d.lan?.guest || d.world.mode === 'duel') && forge && (
              <button className="soft" onClick={() => automate(forge, k)}>
                <Anvil size={16} />
                {t('automate')}
              </button>
            )}
          </div>
        ))}
      </div>
    </Modal>
  )
}

type MapProps = {
  room: Room
  go: (r: Room) => void
  locate: (u: Unit) => void
  dispatch: (u: Unit, r: Room, assault?: boolean) => void
  active?: Unit
  ordering: boolean
}
export function WorldMap({ room, go, locate, dispatch, active, ordering }: MapProps) {
  const {
    d: { world: g, rules },
    t,
  } = useUI()
  const mobile = Object.values(g.units).filter((u) => u.side === 'me' && movable(u))
  const sites = Object.values(g.rooms).filter((r) => !r.core && !r.enemy)
  const [target, setTarget] = useState('')
  const ranger =
    active?.side === 'me' && !active.job && active.online && (active.kind === 'guard' || carrier(active))
      ? active
      : undefined
  if (ranger) sites.sort((a, b) => distance(a, ranger) - distance(b, ranger))
  const destination =
    sites.find((s) => s.id === target) || sites.find((s) => s.id === room.id) || sites[0]
  const single = g.mode === 'tutorial'
  const scale = 150 / g.size
  const coord = (x: number) => (local(x, g.size) + Math.floor(g.size / 2)) * scale
  const known: Record<string, string[]> = {}
  for (const cell of g.seen) {
    const [x, y] = cell.split(',').map(Number)
    const id = roomOf({ x, y }, g.size)
    if (!known[id]) known[id] = []
    known[id].push(
      'M' + (coord(x) / scale).toFixed(0) + ' ' + (coord(y) / scale).toFixed(0) + 'h1v1h-1Z'
    )
  }
  return (
    <Modal title={t('overview')} icon={Map} wide={!single}>
      <div className={single ? 'stack' : 'mapLayout'}>
        <div className="stack">
          <div className={'worldGrid ' + (g.mode === 'tutorial' ? 'single' : '')}>
            {Object.values(g.rooms).map((r) => (
              <button
                key={r.id}
                className={'region' + (r.enemy ? ' hostile' : '')}
                aria-pressed={room.id === r.id}
                aria-label={t('room', roomName(r)) + ' · ' + t(roomLabel(r))}
                style={
                  g.mode === 'tutorial'
                    ? {}
                    : { gridColumn: r.cx / g.size + 2, gridRow: r.cy / g.size + 2 }
                }
                onClick={() => go(r)}
              >
                <b>{roomName(r)}</b>
                <svg viewBox="0 0 150 150">
                  <rect width={150} height={150} fill="#82acb0" rx="7" />
                  {g.mode === 'tutorial' ? (
                    <rect width="150" height="150" fill="#b2d576" rx={7} />
                  ) : (
                    <path
                      transform={'scale(' + scale + ')'}
                      d={known[r.id]?.join(' ') || ''}
                      fill="#b2d576"
                      stroke="#b2d576"
                      strokeWidth={0.08}
                    />
                  )}
                  {g.tiles
                    .filter((o) => roomOf(o, g.size) === r.id)
                    .map((o) => (
                      <rect
                        key={keyOf(o)}
                        x={coord(o.x)}
                        y={coord(o.y)}
                        width={scale}
                        height={scale}
                        rx={2}
                        fill={
                          { water: '#2bbccf', crystal: '#ffbc26', tree: '#348869', rock: '#758785' }[
                            o.kind
                          ]
                        }
                      />
                    ))}
                  {Object.values(g.units)
                    .filter((u) => roomOf(u, g.size) === r.id)
                    .map((u) => (
                      <circle
                        key={u.id}
                        cx={coord(u.x) + scale / 2}
                        cy={coord(u.y) + scale / 2}
                        r={u.kind === 'core' ? 7 : 4.7}
                        stroke="#174f56"
                        strokeWidth="1.5"
                        fill={u.side !== 'me' ? '#ff6845' : u.id === active?.id ? '#ffc04b' : '#fff'}
                      />
                    ))}
                  {!r.core && (
                    <path
                      d={
                        'M' +
                        (coord(r.x) + scale / 2) +
                        ' ' +
                        (coord(r.y) + scale / 2) +
                        ' v-19 l13 6 -13 5'
                      }
                      stroke="#24495a"
                      strokeWidth={2}
                      fill={r.enemy ? '#ef503a' : '#ff9941'}
                    />
                  )}
                </svg>
                <small>{t(roomLabel(r))}</small>
              </button>
            ))}
          </div>
          <p>{t(single ? 'tutorialDesc' : ordering ? 'selectAcross' : 'mapHelp')}</p>
        </div>
        {!single && (
          <div className="stack mapRoster">
            {ranger?.kind === 'guard' && g.enemyCapital && g.state === 'playing' && (
              <div className="subpanel stack">
                {Object.values(g.rooms)
                  .filter((r) => r.enemy)
                  .map((r) => (
                    <button
                      key={r.id}
                      className="primary alert"
                      onClick={() => dispatch(ranger, r, true)}
                    >
                      <Target size={15} />
                      {t('assaultBase', roomName(r))}
                    </button>
                  ))}
                <small>{t('assaultHelp')}</small>
              </div>
            )}
            {ranger && destination && (
              <div className="subpanel stack">
                <b>{t('surveyRoute', ranger.id)}</b>
                <select
                  aria-label={t('target')}
                  value={destination.id}
                  onChange={(e) => setTarget(e.target.value)}
                >
                  {sites.map((s) => (
                    <option key={s.id} value={s.id}>
                      {roomName(s)} · ({local(s.x, g.size)}, {local(s.y, g.size)})
                    </option>
                  ))}
                </select>
                <button
                  className="primary"
                  onClick={() => dispatch(ranger, destination)}
                  disabled={same(ranger, destination)}
                >
                  <Flag size={15} />
                  {t('goToSite')}
                </button>
              </div>
            )}
            <h3>{t('islandBases')}</h3>
            {Object.values(g.rooms)
              .filter((r) => r.core && !r.enemy)
              .map((r) => (
                <button key={r.id} className="choice row wraps" onClick={() => locate(g.units[r.core!])}>
                  <House size={16} />
                  <b>{roomName(r)}</b>
                  <Cost price={{ credit: r.credit, wood: r.wood, alloy: r.alloy, chip: r.chips }} />
                  {r.chipTicks > 0 && <small>{t('chipProgress', rules.chipBatch, r.chipTicks)}</small>}
                </button>
              ))}
            <h3>
              {t('fleet')} · {mobile.length}
            </h3>
            {mobile.map((u) => (
              <button
                className="choice row"
                key={u.id}
                aria-pressed={u.id === active?.id}
                onClick={() => locate(u)}
              >
                <Icon name={u.cards[0] === 'logger' ? 'logger' : u.kind} size={32} />
                <span className="grow">
                  <b>
                    {t(u.cards[0] === 'logger' ? 'logger' : u.kind)} #{u.id} ·{' '}
                    {roomName(g.rooms[roomOf(u, g.size)])}
                  </b>
                  <small>
                    {t(u.status)} · {t('fuel')} {u.fuel}
                  </small>
                </span>
                <Crosshair size={15} />
              </button>
            ))}
          </div>
        )}
      </div>
    </Modal>
  )
}
export function LayersDialog({ layer, setLayer }: { layer: string; setLayer: (s: string) => void }) {
  const { t, d, close } = useUI()
  return (
    <Modal title={t('layers')} icon={Layers}>
      <div className="layerGrid">
        {[
          'nature',
          'traffic',
          'vision',
          'signal',
          'defense',
          'credit',
          'wood',
          'alloy',
          ...Object.keys(d.world.blueprints).map((k) => 'custom:' + k),
        ].map((k) => (
          <button
            key={k}
            className="choice"
            aria-pressed={layer === k}
            onClick={() => {
              setLayer(k)
              close()
            }}
          >
            {k.startsWith('custom:') ? k.slice(7) : t(k)} {k === layer && <Check size={16} />}
          </button>
        ))}
      </div>
    </Modal>
  )
}

export function Outcome({ reset, next }: { reset: () => void; next: () => void }) {
  const {
    d: { world: g, lan },
    t,
    send,
    close,
  } = useUI()
  const won = g.state === 'won'
  return (
    <Modal title={t('endName')} icon={Flag}>
      <div className="outcome stack">
        <Icon name={won ? (g.capital ? 'guard' : 'beacon') : 'core'} size={108} />
        <h2>{t(g.capital && won ? 'battleWon' : g.state)}</h2>
        <p>{t(g.capital ? (won ? 'battleWin' : 'battleLost') : won ? 'endWin' : 'endLost')}</p>
        <div className="stats">
          {(['income', 'timber', 'kills'] as const).map((k) => (
            <div key={k}>
              <b>{g.stats[k]}</b>
              <small>{t(k === 'kills' && g.capital ? 'destroyed' : k)}</small>
            </div>
          ))}
        </div>
        {lan?.guest ? (
          <p>{t(g.mode === 'duel' ? 'duelGuest' : 'guestInfo')}</p>
        ) : (
          <>
            {won && g.mode === 'tutorial' && (
              <button className="primary" onClick={next}>
                {t('nextTutorial')}
                <ArrowRight size={17} />
              </button>
            )}
            {won && !g.capital && (
              <button
                className={g.mode === 'tutorial' ? 'soft' : 'primary'}
                onClick={async () => {
                  if (await send({ op: 'resume' })) close()
                }}
              >
                <Play size={17} />
                {t('freePlay')}
              </button>
            )}
            <button className={won ? 'soft' : 'primary'} onClick={reset}>
              <RotateCcw size={17} />
              {t('restart')}
            </button>
          </>
        )}
      </div>
    </Modal>
  )
}

function Hold({ u, room }: { u: Unit; room: Room }) {
  const { d, t, send, notify } = useUI()
  const [preset, set] = useState('half')
  const { rules } = d
  const used = Object.entries(u.freight).reduce((sum, [k, v]) => sum + v * rules.weights[k], 0)
  const dock = room.core && !room.enemy && distance(u, room) <= rules.deployReach
  const contents = (items: Record<string, number>) =>
    Object.entries(items)
      .filter(([, v]) => v > 0)
      .map(([k, n]) => t(k === 'chips' ? 'chip' : k) + ' ' + n)
      .join(' · ')
  async function move(op: string) {
    const response = await send({ op, id: u.id, room: room.id, preset })
    if (response) notify(t(op === 'unload' ? 'unloadedCargo' : 'loadedCargo'))
  }
  return (
    <div className="subpanel stack tight">
      <div className="row">
        <b className="grow">{t('cargo')}</b>
        {used} / {rules.hold}
      </div>
      <progress max={rules.hold} value={used} />
      {used > 0 && <small>{contents(u.freight)}</small>}
      {u.online &&
        !u.job &&
        (dock ? (
          <>
            <select aria-label={t('manifest')} value={preset} onChange={(e) => set(e.target.value)}>
              {Object.keys(rules.loads).map((k) => (
                <option value={k} key={k}>
                  {t('load_' + k)}
                </option>
              ))}
            </select>
            <small>
              {t('upTo')} {contents(rules.loads[preset])}
            </small>
            <div className="row buttons">
              <button
                className="primary"
                disabled={used >= rules.hold}
                onClick={() => move('loadCargo')}
              >
                {t('loadCargo')}
              </button>
              <button className="soft" disabled={!used} onClick={() => move('unload')}>
                {t('unloadCargo')}
              </button>
            </div>
          </>
        ) : (
          <small>{t('nearBase')}</small>
        ))}
    </div>
  )
}
export function Inspector({
  cell,
  u,
  exit,
  viewed,
  locate,
  overview,
  cards,
}: {
  cell: Point
  u?: Unit
  exit: () => void
  viewed: string
  locate: (u: Unit) => void
  overview: () => void
  cards: (unit: Unit, port: number) => void
}) {
  const { d, t, send, notify, operate, keyTitle } = useUI()
  const [confirm, setConfirm] = useState(false)
  const g = d.world,
    r = g.rooms[roomOf(cell, g.size)]
  const tile = g.tiles.find((p) => same(p, cell))
  const kind =
    u?.kind ||
    tile?.kind ||
    (!r.core && same(cell, r)
      ? r.enemy
        ? 'enemyBase'
        : 'site'
      : g.mode === 'tutorial' || g.seen.includes(keyOf(cell))
        ? 'emptyCell'
        : 'fog')
  const plan = u && d.rules.plans[u.kind],
    own = u?.side === 'me'
  const id = u?.id
  const movableUnit = u && movable(u)
  const hasCards = u && !!d.rules.operations[u.kind]
  const label = u && u.cards[0] === 'logger' ? 'logger' : kind
  const command = (op: string) => send({ op, id })
  const prices = d.rules.prices
  const surveyor = u?.side === 'me' && u.kind === 'colonist' && u.online && !u.job && distance(u, r) <= 2
  const home = u && g.rooms[u.home]
  const node = u && own ? unitLink(g, u) : undefined
  const payer = node && g.rooms[node.home]
  const hops = node?.hops || 0
  const supply =
    u && payer
      ? Math.min(
          Math.floor((payer.credit * d.rules.lossDivisor) / (d.rules.lossDivisor + hops)),
          d.rules.fuel - u.fuel
        )
      : 0
  const repair = u && own && Object.values(g.rooms).find((base) => base.repair?.id === u.id)
  const charge = (credit: number) => credit + shipping(d.rules, hops, { credit })
  return (
    <aside className="inspector surface" aria-label={t('detail')}>
      <div className="row inspectorHead">
        {label !== 'fog' && label !== 'emptyCell' && label !== 'water' && (
          <Icon name={label === 'enemyBase' ? 'core' : label} size={56} />
        )}
        <div className="grow">
          <h2>{t(tile?.nest ? 'lair' : label)}</h2>
          <small>
            {u ? t(u.side) + ' · ' : ''}
            {t('room', roomName(r))} · ({local(cell.x, g.size)}, {local(cell.y, g.size)})
          </small>
        </div>
        <Tool icon={X} className="circle" onClick={exit} label={t('close')} />
      </div>
      <div className="details stack">
        {kind !== 'fog' && (
          <p>
            {own && u.online && u.kind === 'tower'
              ? t('towerCost', d.rules.plans.tower.range!, charge(prices.shot.credit))
              : t(tile?.nest ? 'lairDesc' : label + 'Desc', plan?.range ?? 0, prices.shot.credit)}
          </p>
        )}
        <div className="row meta">
          {t('worldCoord')} ({cell.x}, {cell.y})
        </div>
        {tile && ['tree', 'crystal'].includes(kind) && (
          <div className="row">
            <b>{t('stock')}</b>
            {tile.stock < 0 ? '?' : tile.stock}
          </div>
        )}
        {u && own && movableUnit && g.mode !== 'tutorial' && home && (
          <div className="row wraps">
            {viewed !== r.id && (
              <button className="primary" onClick={() => locate(u)}>
                <Crosshair size={16} />
                {t('locate')} · {roomName(r)}
              </button>
            )}
            <button className="soft" onClick={overview}>
              <Map size={15} />
              {t('overview')}
            </button>
            {home.core && (
              <button className="inline" onClick={() => locate(g.units[home.core!])}>
                {t('homeRoom', roomName(home))}
              </button>
            )}
          </div>
        )}
        {!r.enemy && !r.core && surveyor && (
          <div className="stack tight">
            <button
              className="primary"
              onClick={async () => {
                if (await send({ op: 'expand', room: r.id, id: u?.id })) {
                  notify(t('queued', t('core'), d.rules.times.core))
                }
              }}
            >
              <Flag size={16} />
              {t('expand')} <Cost price={prices.expand} />
            </button>
            <small>{t('settlementStock', d.rules.plans.worker.credit!, d.rules.times.core)}</small>
          </div>
        )}
        {u && plan && (
          <>
            <div className="specs">
              <span>
                <HeartPulse />
                {t('hp')}
              </span>
              <b>
                {u.hp} / {plan.hp}
              </b>
              {movableUnit && own && (
                <>
                  <span>
                    <Route />
                    {t('fuel')}
                  </span>
                  <b>
                    {u.fuel} / {d.rules.fuel}
                  </b>
                </>
              )}
              {u.kind === 'worker' && own && (
                <>
                  <span>
                    <SquareStack />
                    {t('cargo')}
                  </span>
                  <b>{u.cargo ? u.cargo + ' ' + t(u.material) : '—'}</b>
                </>
              )}
              {plan.range && (
                <>
                  <span>
                    <Target />
                    {t('range')}
                  </span>
                  <b>{plan.range}</b>
                </>
              )}
              <span>
                <Shield />
                {t('sight')}
              </span>
              <b>{plan.sight}</b>
              {own && (hasCards || movableUnit) && (
                <>
                  <span>
                    <Play />
                    {t('action')}
                  </span>
                  <b>
                    {t(u.status)}
                    {u.cool > 0 ? ' · ' + u.cool : ''}
                  </b>
                </>
              )}
            </div>
            {own && (
              <div className="stack tight">
                <small className={u.online ? 'linkState' : 'danger'}>
                  {u.online && payer ? t('connected', roomName(payer), hops) : t('offline')}
                </small>
                {u.job && (
                  <>
                    <b>{t('progressTicks', t(u.job.kind), u.job.left, d.rules.times[u.job.kind])}</b>
                    <progress
                      max={d.rules.times[u.job.kind]}
                      value={d.rules.times[u.job.kind] - u.job.left}
                    />
                    <small>{t('producerName', u.job.producer)}</small>
                  </>
                )}
                {repair && <small>{t('repairing', roomName(repair), repair.repair!.left)}</small>}
              </div>
            )}
            {own && carrier(u) && <Hold u={u} room={r} />}
            {own && !u.job && u.online && (
              <>
                {u.kind === 'core' && <ChipWorks room={r} />}
                {u.kind === 'forge' && (
                  <button className="soft" disabled={!!u.cool} onClick={() => command('smelt')}>
                    <Anvil size={16} />
                    {t('smelt')}
                    <Cost
                      price={{
                        ...prices.smelt,
                        credit: prices.smelt.credit + shipping(d.rules, hops, prices.smelt),
                      }}
                    />
                  </button>
                )}
                {hasCards && (
                  <>
                    <div className="row">
                      <strong className="grow">{t('deck')}</strong>
                      <button
                        className="inline"
                        disabled={!u.cards[0]}
                        title={keyTitle('toggleAuto')}
                        onClick={() => operate('toggleAuto')}
                      >
                        {u.mode === 'main' ? <Pause size={15} /> : <Play size={15} />}
                        {t(u.mode)}
                      </button>
                    </div>
                    {(u.kind === 'barracks' || u.kind === 'freighter') && !u.cards[0] && (
                      <button className="soft" onClick={() => cards(u, 0)}>
                        {t(u.kind === 'freighter' ? 'configureRoute' : 'configureTraining')}
                      </button>
                    )}
                    <div className="ports">
                      {u.cards.map((key, i) => (
                        <button
                          key={i}
                          title={i === 0 ? keyTitle('portZero') : t('port', i)}
                          onClick={() => cards(u, i)}
                          aria-label={t('port', i)}
                        >
                          <span>{i}</span>
                          {cardName(key, d, t)}
                          <ChevronRight size={15} />
                        </button>
                      ))}
                    </div>
                    {!!u.trace.length && (
                      <small>
                        {t('trace')} {u.trace.map(([who, port]) => '#' + who + '∶' + port).join(' → ')}
                      </small>
                    )}
                  </>
                )}
                {(movableUnit || u.kind === 'tower') && (
                  <div className="row buttons">
                    <button
                      className="primary"
                      title={keyTitle('manual')}
                      onClick={() => operate('manual')}
                    >
                      <Hand size={16} />
                      {t('manual')}
                    </button>
                    {movableUnit && (
                      <button
                        className="soft"
                        title={keyTitle(u.order ? 'cancelOrder' : 'return')}
                        onClick={() => operate(u.order ? 'cancelOrder' : 'return')}
                      >
                        <House size={16} />
                        {t(u.order ? 'cancelOrder' : 'return')}
                      </button>
                    )}
                  </div>
                )}
                {u.kind === 'guard' && g.enemyCapital && (
                  <button
                    className="soft"
                    title={keyTitle('assault')}
                    onClick={() => operate('assault')}
                  >
                    <Target size={16} />
                    {t('assault')}
                  </button>
                )}
                {movableUnit && !!u.order && u.order.action !== 'home' && (
                  <button className="soft" title={keyTitle('return')} onClick={() => operate('return')}>
                    <House size={16} />
                    {t('return')}
                  </button>
                )}
                {movableUnit && payer && u.fuel < d.rules.fuel && (
                  <button
                    className="soft"
                    disabled={!supply}
                    onClick={async () => {
                      const reply = await send({ op: 'supply', id })
                      if (reply) notify(t('supplied', Number(reply.result)))
                    }}
                  >
                    <Route size={16} />
                    {t('supplyFrom', roomName(payer))}
                    <Cost price={{ credit: charge(supply) }} />
                  </button>
                )}
                {u.hp < plan.hp && !repair && (
                  <button className="soft" disabled={!!payer?.repair} onClick={() => command('repair')}>
                    {payer?.repair ? t('repairBusy') : t('repair', d.rules.repairHP, d.rules.repairTime)}{' '}
                    <Cost price={{ credit: charge(prices.repair.credit) }} />
                  </button>
                )}
                {(!d.lan?.guest || g.mode === 'duel') &&
                  u.kind !== 'core' &&
                  (confirm ? (
                    <div className="stack">
                      <p>{t('confirmScrap')}</p>
                      <div className="row">
                        <button className="soft grow" onClick={() => setConfirm(false)}>
                          {t('cancel')}
                        </button>
                        <button
                          className="primary alert grow"
                          onClick={async () => {
                            if (await command('scrap')) {
                              exit()
                              notify(t('done'))
                            }
                          }}
                        >
                          {t('confirm')}
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button className="inline danger" onClick={() => setConfirm(true)}>
                      <Trash2 size={15} />
                      {t('scrap')}
                    </button>
                  ))}
              </>
            )}
          </>
        )}
      </div>
    </aside>
  )
}
