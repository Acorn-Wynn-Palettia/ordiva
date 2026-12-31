import { useState } from 'react'
import { Check, Keyboard, ListChecks, X } from 'lucide-react'
import {
  available,
  cardTargetVisible,
  unitLink,
  shipping,
  type Card,
  type Data,
  type Kind,
  type Unit,
} from './model'
import { cardName, Tool, useUI } from './ui'

export type Binding = { kind: Kind; card: string; signature?: number }
export type Bindings = Record<string, Binding>
const digits = '1234567890'.split('')

// Custom IDs are local to the library. A restored deck or another multiplayer
// seat may reuse a number. Check the content before charging for a shortcut.
function signature(c: Card) {
  const text = JSON.stringify([
    c.name,
    c.target,
    c.rules.map((r) => {
      // Preserve signatures of existing cards, including forge recipes.
      const fields = [r.when, r.n, r.do, r.recipe]
      if (r.route) {
        const { source, destination, resource, amount, reserve } = r.route
        return [...fields, source, destination, resource, amount, reserve]
      }
      return r.do === 'train' ? [...fields, r.equip] : fields
    }),
  ])
  let n = 0
  for (let i = 0; i < text.length; i++) n = (Math.imul(n, 31) + text.charCodeAt(i)) | 0
  return n
}
export function resolve(d: Data, b: Binding) {
  const valid = (key: string) => {
    const c = d.world.library[key]
    return (
      c &&
      c.target === b.kind &&
      cardTargetVisible(d.world, c.target) &&
      available(c, d.world) &&
      (b.signature === undefined ? d.rules.presets.includes(key) : signature(c) === b.signature)
    )
  }
  if (valid(b.card)) return b.card
  if (b.signature !== undefined) return Object.keys(d.world.library).find(valid)
}

export function readBindings(value: string | null): Bindings {
  try {
    const raw = JSON.parse(value || '{}')
    return Object.fromEntries(
      digits
        .filter((k) => typeof raw?.[k]?.kind === 'string' && typeof raw[k].card === 'string')
        .map((k) => [k, raw[k]])
    )
  } catch {
    return {}
  }
}

function CardOptions({ kind }: { kind?: Kind }) {
  const { t, d } = useUI()
  return (
    <>
      {Object.entries(d.world.library)
        .filter(
          ([, c]) =>
            (!kind || c.target === kind) && cardTargetVisible(d.world, c.target) && available(c, d.world)
        )
        .map(([id, c]) => (
          <option value={id} key={id}>
            {t(c.target)} · {cardName(id, d, t)}
          </option>
        ))}
    </>
  )
}

export function ShortcutEditor({
  bindings,
  change,
}: {
  bindings: Bindings
  change: (b: Bindings) => void
}) {
  const { d, t } = useUI()
  const [digit, setDigit] = useState('1')
  const selected = bindings[digit]
  const key = selected && resolve(d, selected)
  return (
    <div className="subpanel stack tight">
      <b className="row">
        <Keyboard size={18} />
        {t('shortcuts')}
      </b>
      <small>{t('bindHint', d.rules.chipFee)}</small>
      <div className="row wraps">
        <select aria-label={t('bindKey')} value={digit} onChange={(e) => setDigit(e.target.value)}>
          {digits.map((n) => (
            <option value={n} key={n}>
              Shift + {n}
              {bindings[n] ? ' •' : ''}
            </option>
          ))}
        </select>
        <select
          className="grow keyCard"
          aria-label={t('bindCard')}
          value={key || (selected ? 'missing' : '')}
          onChange={(e) => {
            const id = e.target.value
            const next = { ...bindings }
            if (!id) delete next[digit]
            else {
              const card = d.world.library[id]
              next[digit] = {
                kind: card.target,
                card: id,
                signature: d.rules.presets.includes(id) ? undefined : signature(card),
              }
            }
            change(next)
          }}
        >
          <option value="">{t('unbound')}</option>
          {selected && !key && (
            <option value="missing" disabled>
              {t('bindingGone')}
            </option>
          )}
          <CardOptions />
        </select>
      </div>
      {Object.keys(bindings).length > 0 && (
        <div className="row wraps">
          {digits
            .filter((n) => bindings[n])
            .map((n) => {
              const card = resolve(d, bindings[n])
              return (
                <button key={n} className="inline" onClick={() => setDigit(n)}>
                  ⇧{n} · {card ? cardName(card, d, t) : t('bindingGone')}
                </button>
              )
            })}
        </div>
      )}
    </div>
  )
}

export function Selection({
  units,
  change,
  exit,
  apply,
  settings,
  feedback,
}: {
  units: Unit[]
  change: (ids: string[]) => void
  exit: () => void
  apply: (key: string) => void
  settings: () => void
  feedback: string
}) {
  const { d, t } = useUI()
  const g = d.world
  const [chosen, setChosen] = useState('')
  const first = units.find((u) => d.rules.operations[u.kind])
  const key = chosen || (first && d.rules.defaults[first.kind]) || ''
  const card = g.library[key]
  const compatible = units.filter((u) => u.kind === card?.target)
  const ready = compatible.filter((u) => u.online && !u.job && u.cards[0] !== key)
  const fees = ready.reduce(
    (total, u) => total + shipping(d.rules, unitLink(g, u)?.hops || 0, { chips: d.rules.chipFee }),
    0
  )
  const counts = new Map<Kind, number>()
  for (const u of units) counts.set(u.kind, (counts.get(u.kind) || 0) + 1)
  return (
    <aside className="inspector surface batch" aria-label={t('multi')}>
      <div className="row inspectorHead">
        <ListChecks size={22} />
        <h2 className="grow">{t('picked', units.length)}</h2>
        <Tool className="circle" icon={Keyboard} label={t('shortcuts')} onClick={settings} />
        <Tool className="circle" icon={X} label={t('close')} onClick={exit} />
      </div>
      <div className="details stack">
        <p>{t('multiHint')}</p>
        <div className="row wraps">
          {Array.from(counts, ([kind, n]) => (
            <span className="kindCount" key={kind}>
              {t(kind)} × {n}
            </span>
          ))}
        </div>
        <label className="stack tight">
          {t('batchCard')}
          <select value={key} onChange={(e) => setChosen(e.target.value)}>
            <option value="">{t('chooseCard')}</option>
            <CardOptions />
          </select>
        </label>
        {card && (
          <>
            <button
              className="inline"
              onClick={() =>
                change(
                  Object.values(g.units)
                    .filter((u) => u.side === 'me' && u.kind === card.target)
                    .map((u) => u.id)
                )
              }
            >
              {t('selectKind', t(card.target))}
            </button>
            <small>
              {t(
                'eligible',
                ready.length,
                units.length - compatible.length,
                ready.length * d.rules.chipFee,
                fees
              )}
            </small>
            <button className="primary" disabled={!units.length} onClick={() => apply(key)}>
              <Check size={16} />
              {t('equipGroup')}
            </button>
          </>
        )}
        {feedback && (
          <p role="status" className="batchReport">
            {feedback}
          </p>
        )}
      </div>
    </aside>
  )
}
