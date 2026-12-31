import {
  createContext,
  useContext,
  useEffect,
  useRef,
  type ButtonHTMLAttributes,
  type PointerEvent,
  type ReactNode,
} from 'react'
import { X, type LucideIcon } from 'lucide-react'
import { sprite } from './art'
import type { Action } from './shortcuts'
import { translator, type Lang, type T } from './i18n'
import { roomName, type Data, type Price, type Room, type Send, type Sprite } from './model'

export type UI = {
  t: T
  operate: (action: Action) => void
  keyTitle: (action: Action, label?: string) => string
  cardShortcuts: () => void
  lang: Lang
  d: Data
  send: Send
  toast?: ReactNode
  refreshHost: (host: NonNullable<Data['host']>) => void
  close: () => void
  notify: (s: string, error?: boolean) => void
}
export const Context = createContext<UI>({ t: translator('en') } as UI)
export function useUI() {
  return useContext(Context)
}
export function Icon({ name, size = 30 }: { name: Sprite; size?: number }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const c = ref.current!.getContext('2d')!
    c.setTransform(1, 0, 0, 1, 0, 0)
    c.clearRect(0, 0, 216, 216)
    const [scale, offset] = (
      {
        core: [2.12, 30],
        worker: [3.54, 17],
        logger: [3.54, 17],
        guard: [3.54, 17],
        colonist: [2.9, 21],
        freighter: [3.26, 14],
        barracks: [2.14, 28],
        raider: [3.7, 17],
        harrier: [3.1, 17],
        tower: [2.28, 26],
        wall: [2.6, 12],
        forge: [2.3, 25],
        beacon: [1.98, 35],
        crystal: [3, 19],
        tree: [2.35, 32],
        credit: [5.5, 3],
        wood: [5.25, 6],
        alloy: [5.15, 7],
        chip: [5.35, 5],
        token: [5.95, 9],
      } as Partial<Record<Sprite, number[]>>
    )[name] || [2.6, 12]
    c.translate(108, 108 + offset * scale)
    c.scale(scale, scale)
    sprite(c, name)
  }, [name])
  return (
    <canvas
      ref={ref}
      width={216}
      height={216}
      style={{ width: size, height: size }}
      aria-hidden="true"
    />
  )
}
export function Tool({
  icon: Graphic,
  label,
  tip,
  children,
  ...rest
}: {
  icon: LucideIcon
  label: string
  tip?: string
} & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type="button" title={tip || label} aria-label={label} {...rest}>
      <Graphic size={21} strokeWidth={2.35} aria-hidden />
      {children}
    </button>
  )
}
export function Cost({
  price,
  card = false,
}: {
  price: Partial<Price> & { chip?: number }
  card?: boolean
}) {
  const { t, d } = useUI()
  return (
    <span className="cost">
      {(['credit', 'wood', 'alloy', 'chip'] as const).map((k) => {
        const n = k === 'chip' && card ? d.rules.chipFee : price[k]
        return n || (k === 'chip' && n === 0) ? (
          <span key={k} title={t(k)}>
            <Icon name={k} size={21} />
            {n}
          </span>
        ) : null
      })}
    </span>
  )
}
export function ChipWorks({ room }: { room: Room }) {
  const { d, send, t } = useUI()
  const r = d.rules
  const full = room.chips + r.chipBatch > r.chipLimit
  return (
    <div className="chipWorks">
      <div className="row">
        <b>
          {roomName(room)} · {t('chip')} {room.chips}
        </b>
        <small>{t('chipLimit', r.chipLimit)}</small>
      </div>
      <div className="row">
        <Cost price={r.prices.chips} />
        <small>{t('chipDuration', r.chipTime)}</small>
      </div>
      <button
        className="soft"
        disabled={room.chipTicks > 0 || full}
        onClick={() => send({ op: 'chips', room: room.id })}
      >
        {room.chipTicks
          ? t('chipProgress', r.chipBatch, room.chipTicks)
          : full
            ? t('chipFull')
            : t('chips', r.chipBatch)}
      </button>
      <label className="row">
        <input
          type="checkbox"
          checked={room.autoChips}
          onChange={(e) => send({ op: 'chips', room: room.id, auto: e.target.checked })}
        />
        {t('chipAuto', r.chipTarget)}
      </label>
      <small>{t('chipBuffer', r.chipReserve.credit, r.chipReserve.wood)}</small>
    </div>
  )
}
export function Modal({
  title,
  icon: Graphic,
  wide,
  children,
}: {
  title: string
  icon: LucideIcon
  wide?: boolean
  children: ReactNode
}) {
  const { close, t, toast } = useUI()
  const ref = useRef<HTMLDialogElement>(null)
  // A selection drag can generate a click targeted at the dialog itself.
  const press = useRef<{ id: number; x: number; y: number } | null>(null)
  function backdrop(e: PointerEvent<HTMLDialogElement>) {
    if (e.target !== e.currentTarget) return false
    const r = e.currentTarget.getBoundingClientRect()
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
  }
  function clearPress() {
    press.current = null
  }
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    window.addEventListener('blur', clearPress)
    return () => {
      window.removeEventListener('blur', clearPress)
      el.close()
    }
  }, [])
  return (
    <dialog
      ref={ref}
      className={wide ? 'wide' : ''}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault()
        close()
      }}
      onPointerDownCapture={(e) => {
        press.current =
          e.isPrimary && e.button === 0 && backdrop(e)
            ? { id: e.pointerId, x: e.clientX, y: e.clientY }
            : null
      }}
      onPointerCancelCapture={clearPress}
      onPointerMoveCapture={(e) => {
        const start = press.current
        if (start && Math.hypot(start.x - e.clientX, start.y - e.clientY) > 6) clearPress()
      }}
      onPointerUpCapture={(e) => {
        const start = press.current
        clearPress()
        if (
          start?.id === e.pointerId &&
          e.button === 0 &&
          backdrop(e) &&
          Math.hypot(start.x - e.clientX, start.y - e.clientY) <= 6
        )
          close()
      }}
    >
      <header className="panelTitle">
        <Graphic />
        <h2>{title}</h2>
        <Tool className="circle" label={t('close')} onClick={close} icon={X} />
      </header>
      <div className="modalBody">{children}</div>
      {toast}
    </dialog>
  )
}
export function Tabs({
  items,
  active,
  set,
}: {
  items: string[]
  active: string
  set: (s: string) => void
}) {
  const { t } = useUI()
  return (
    <div className="tabs">
      {items.map((k) => (
        <button key={k} aria-pressed={active === k} onClick={() => set(k)}>
          {t(k)}
        </button>
      ))}
    </div>
  )
}
export function NumberField({
  label,
  n,
  min = 0,
  max,
  set,
}: {
  label: string
  n: number
  min?: number
  max: number
  set: (n: number) => void
}) {
  return (
    <label>
      {label}
      <input
        type="number"
        inputMode="numeric"
        min={min}
        max={max}
        value={n || ''}
        placeholder="0"
        onChange={(e) => set(Math.max(0, Math.min(max, Math.trunc(Number(e.target.value)))))}
      />
    </label>
  )
}
export function cardName(k: string | null, d: Data, t: T) {
  return k ? (d.rules.presets.includes(k) ? t(k) : d.world.library[k]?.name || t('none')) : t('noCard')
}
