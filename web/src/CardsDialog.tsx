import { useState } from 'react'
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  Check,
  Copy,
  FileJson,
  Keyboard,
  Pencil,
  Plus,
  Save,
  SquareStack,
  Trash2,
  WandSparkles,
} from 'lucide-react'
import { generate, preflight, promptFor, routeDraft, sample } from './cards'
import { hostRequest } from './transport'
import { Icon, Modal, NumberField, Tabs, Tool, cardName, useUI } from './ui'
import {
  available,
  friendlyBases,
  cardTargetVisible,
  type FreightRoute,
  unitLink,
  shipping,
  needsRecipe,
  roomName,
  type Card,
  type CardRule,
  type Kind,
  type Unit,
} from './model'
import type { T } from './i18n'

function condition(t: T, k: string) {
  return t(k === 'cargo' ? 'cargoCondition' : k)
}
const materialKey = (k: string) => (k === 'chips' ? 'chip' : k)

function RouteFields({ plan, change }: { plan: FreightRoute; change: (plan: FreightRoute) => void }) {
  const { d, t } = useUI()
  const bases = friendlyBases(d.world)
  const limit = (k: string) => Math.floor(d.rules.hold / d.rules.weights[k])
  const { resource, amount, reserve } = plan
  const swap = () => change({ ...plan, source: plan.destination, destination: plan.source })
  return (
    <div className="routeFields">
      {(['source', 'destination'] as const).map((field) => {
        const id = plan[field]
        const other = field === 'source' ? 'destination' : 'source'
        return (
          <label key={field}>
            {t(field)}
            <select
              value={bases.some((b) => b.id === id) ? id : ''}
              onChange={(e) =>
                e.target.value === plan[other] ? swap() : change({ ...plan, [field]: e.target.value })
              }
            >
              <option value="" disabled>
                {t('selectBase')}
              </option>
              {bases.map((b) => (
                <option key={b.id} value={b.id}>
                  {roomName(b)} · {t(materialKey(resource))}{' '}
                  {b[resource as 'credit' | 'wood' | 'alloy' | 'chips']}
                </option>
              ))}
            </select>
          </label>
        )
      })}
      <label>
        {t('routeMaterial')}
        <select
          value={resource}
          onChange={(e) => {
            const key = e.target.value
            change({
              ...plan,
              resource: key,
              amount: Math.min(amount, limit(key)),
              reserve: Math.min(reserve, d.rules.storageLimits[key]),
            })
          }}
        >
          {Object.keys(d.rules.weights).map((k) => (
            <option value={k} key={k}>
              {t(materialKey(k))}
            </option>
          ))}
        </select>
      </label>
      <NumberField
        label={t('perTrip', limit(resource))}
        n={amount}
        min={1}
        max={limit(resource)}
        set={(n) => change({ ...plan, amount: n })}
      />
      <NumberField
        label={t('keepStock')}
        n={reserve}
        max={d.rules.storageLimits[resource]}
        set={(n) => change({ ...plan, reserve: n })}
      />
    </div>
  )
}

function RuleRows({ card }: { card: Card }) {
  const { t, d } = useUI()
  return (
    <div className="rules">
      {card.rules.map((r, i) => (
        <div className="row rule" key={i}>
          <span>
            {r.when === 'lowCustom' ? r.recipe + ' · ' : ''}
            {condition(t, r.when)} {r.n || ''}
          </span>
          <ArrowRight size={15} />
          <b>
            {t(r.do)} {r.do === 'make' ? r.recipe : ''}
            {r.do === 'train' && ' · ' + cardName(r.equip || null, d, t)}
            {r.route && (
              <>
                <br />
                {roomName({ id: r.route.source })} → {roomName({ id: r.route.destination })}
                <br />
                {t('shipment', t(materialKey(r.route.resource)), r.route.amount, r.route.reserve)}
              </>
            )}
          </b>
        </div>
      ))}
    </div>
  )
}
type Props = { unit?: Unit; port: number; recipe?: string }
export function CardsDialog({ unit, port, recipe }: Props) {
  const { t, d, send, close, notify, cardShortcuts } = useUI()
  const restricted = unit && !(unit.kind === 'core' && port > 0)
  const [target, setTarget] = useState<Kind>(
    unit?.cards[port] ? d.world.library[unit.cards[port]]?.target : unit?.kind || 'worker'
  )
  const [tab, setTab] = useState(recipe ? 'editor' : 'library')
  const [card, setCard] = useState<Card | undefined>(() =>
    recipe
      ? {
          target: 'forge',
          name: t('productionCard', recipe),
          rules: [
            { when: 'lowFunds', n: 100, do: 'wait' },
            { when: 'lowCustom', n: 10, do: 'make', recipe },
            { when: 'always', n: 0, do: 'wait' },
          ],
        }
      : undefined
  )
  const [chosen, choose] = useState<string>(unit?.cards[port] || '')
  const [json, showJson] = useState('')
  const { world: g, rules } = d
  const payer = unit && g.rooms[unit.home]
  const fee = unit ? shipping(rules, unitLink(g, unit)?.hops || 0, { chips: rules.chipFee }) : 0
  const editable = !d.lan?.guest || g.mode === 'duel'
  function changeTarget(k: Kind) {
    setTarget(k)
    choose('')
    setCard(undefined)
    showJson('')
  }
  function edit(k?: string) {
    setCard(k ? { ...g.library[k], name: cardName(k, d, t) } : sample(d, target, t, unit?.home))
    setTab('editor')
  }
  function added(k: string) {
    setTarget(g.library[k]?.target || target)
    choose(k)
    setTab('library')
    notify(t('savedCard'))
  }
  async function equip(k: string | null) {
    if (!unit) return
    if (await send({ op: 'load', id: unit.id, card: k, port })) {
      close()
      notify(t(k ? 'loaded' : 'unloaded', port))
    }
  }
  const entries = Object.entries(g.library)
    .filter(([, c]) => c.target === target)
    .sort(([a], [b]) => Number(b === rules.defaults[target]) - Number(a === rules.defaults[target]))
  const active = g.library[chosen]?.target === target ? chosen : entries[0]?.[0]
  const selected = g.library[active]
  return (
    <Modal icon={SquareStack} title={t('deck') + (unit ? ' · ' + t('port', port) : '')} wide>
      <div className="stack">
        {editable && (
          <Tabs
            active={tab}
            items={d.lan?.guest ? ['library', 'editor'] : ['library', 'editor', 'generate']}
            set={setTab}
          />
        )}
        <div className="row wraps">
          <div className="row grow">
            <Icon name={target} size={33} />
            <b>{t('type')}</b>
            <select
              aria-label={t('type')}
              value={target}
              disabled={!!restricted}
              onChange={(e) => changeTarget(e.target.value as Kind)}
            >
              {Object.keys(rules.operations)
                .filter((k) => k === target || cardTargetVisible(g, k as Kind))
                .map((k) => (
                  <option key={k} value={k}>
                    {t(k)}
                  </option>
                ))}
            </select>
          </div>
          {tab === 'library' && (
            <button className="soft" onClick={cardShortcuts}>
              <Keyboard size={16} />
              {t('shortcuts')}
            </button>
          )}
          {payer && (
            <span className="cost" data-testid="card-stock">
              {roomName(payer)}
              <Icon name="chip" size={21} />
              {payer.chips}
            </span>
          )}
        </div>
        {target === 'freighter' && (
          <p className="subpanel">
            {t(friendlyBases(g).length < 2 ? 'missingDepot' : 'routeHint', rules.deployReach)}
          </p>
        )}
        {target === 'barracks' && (
          <p className="subpanel">
            {t(
              'trainHint',
              rules.plans.guard.credit!,
              rules.plans.guard.wood!,
              rules.times.guard,
              rules.chipFee
            )}
          </p>
        )}
        {tab === 'library' && (
          <div className="collection">
            <div className="cardList">
              {entries.map(([k]) => (
                <button
                  key={k}
                  className="choice"
                  aria-pressed={active === k}
                  onClick={() => {
                    choose(k)
                    showJson('')
                  }}
                >
                  <span>{cardName(k, d, t)}</span>
                  {unit?.cards[port] === k && <Check size={16} />}
                </button>
              ))}
              {editable && (
                <button className="soft" onClick={() => edit()}>
                  <Plus size={17} />
                  {t(target === 'freighter' ? 'newRoute' : 'newCard')}
                </button>
              )}
            </div>
            {selected && (
              <div className="cardView stack">
                <div className="row">
                  <h3 className="grow">{cardName(active, d, t)}</h3>
                  <small>{t(rules.presets.includes(active) ? 'preset' : 'custom')}</small>
                </div>
                <RuleRows card={selected} />
                {!available(selected, g) && (
                  <p className="danger">
                    {t(target === 'freighter' ? 'missingDepot' : 'missingRecipe')}
                  </p>
                )}
                <div className="row wraps">
                  {editable && (
                    <button className="soft" onClick={() => edit(active)}>
                      <Pencil size={16} />
                      {t('edit')}
                    </button>
                  )}
                  <button
                    className="soft"
                    onClick={() => showJson(json ? '' : JSON.stringify(selected, null, 2))}
                  >
                    <FileJson size={16} />
                    {t('viewJson')}
                  </button>
                </div>
                {json && (
                  <textarea
                    aria-label={t('viewJson')}
                    readOnly
                    value={json}
                    onFocus={(e) => e.target.select()}
                  />
                )}
                <p>{t('portHelp', rules.chipFee)}</p>
                {payer && payer.chips < rules.chipFee && unit?.cards[port] !== active && (
                  <p className="danger">
                    {t('needChip')} {roomName(payer)}
                  </p>
                )}
                {unit && !unit.online && <p className="danger">{t('offline')}</p>}
                {unit ? (
                  <div className="row wraps">
                    <button
                      className="primary grow"
                      disabled={
                        unit.cards[port] === active ||
                        !available(selected, g) ||
                        !unit.online ||
                        !!unit.job ||
                        (!!payer && (payer.chips < rules.chipFee || payer.credit < fee))
                      }
                      onClick={() => equip(active)}
                    >
                      {t('useCard')}
                      <Icon name="chip" size={21} />
                      {rules.chipFee}
                      {fee > 0 && (
                        <>
                          <Icon name="credit" size={21} />
                          {fee}
                        </>
                      )}
                    </button>
                    {unit.cards[port] && (
                      <button
                        className="soft"
                        disabled={!unit.online || !!unit.job}
                        onClick={() => equip(null)}
                      >
                        {t('removeCard')}
                      </button>
                    )}
                  </div>
                ) : (
                  <p>{t('equipHint')}</p>
                )}
              </div>
            )}
          </div>
        )}
        {tab === 'editor' && (
          <Editor card={card || sample(d, target, t, unit?.home)} update={setCard} added={added} />
        )}
        {tab === 'generate' && <Workshop key={target} target={target} base={card} added={added} />}
      </div>
    </Modal>
  )
}

function Editor({
  card,
  update,
  added,
}: {
  card: Card
  update: (c: Card) => void
  added: (k: string) => void
}) {
  const { t, d, send } = useUI()
  const recipes = Object.keys(d.world.blueprints)
  const custom = card.target === 'forge' && recipes.length > 0
  const allowed = [
    ...d.rules.operations[card.target]!,
    ...d.rules.common,
    ...(card.target === 'core' ? [] : ['owner']),
  ]
  const rows = card.rules
  function set(rules: CardRule[]) {
    update({ ...card, rules })
  }
  function change(i: number, r: Partial<CardRule>) {
    set(
      rows.map((v, j) => {
        if (i !== j) return v
        const next = { ...v, ...r }
        if (needsRecipe(next)) next.recipe ??= recipes[0]
        else delete next.recipe
        if (next.do === 'train') {
          if (next.equip === undefined) next.equip = d.rules.defaults.guard || null
        } else delete next.equip
        if (next.do === 'haul') next.route ??= routeDraft(d)
        else delete next.route
        return next
      })
    )
  }
  function move(i: number, n: number) {
    const a = rows.slice()
    ;[a[i], a[n]] = [a[n], a[i]]
    set(a)
  }
  async function save() {
    const result = await send({ op: 'register', card: { ...card, name: card.name.trim() } })
    if (result?.result) added(String(result.result))
  }
  return (
    <div className="stack">
      <label>
        {t('cardName')}
        <input
          value={card.name}
          maxLength={32}
          onChange={(e) => update({ ...card, name: e.target.value })}
        />
      </label>
      <p>{t('rulesHelp')}</p>
      {rows.map(({ when, n, do: action }, i) => {
        const last = i === rows.length - 1
        return (
          <div className="ruleEdit row wraps" key={i}>
            <select
              disabled={last}
              aria-label={t('express')}
              value={when}
              onChange={(e) =>
                change(i, { when: e.target.value, n: d.rules.queries[e.target.value] ? 1 : 0 })
              }
            >
              {Object.keys(d.rules.queries)
                .filter(
                  (k) =>
                    (last ? k === 'always' : k !== 'always') &&
                    (k !== 'cargo' || card.target === 'worker') &&
                    (k !== 'lowGuards' || card.target === 'barracks') &&
                    (k !== 'lowCustom' || custom || when === 'lowCustom')
                )
                .map((k) => (
                  <option key={k} value={k}>
                    {condition(t, k)}
                  </option>
                ))}
            </select>
            {!!d.rules.queries[when] && (
              <NumberField
                label={when === 'lowGuards' ? t('guardTarget') : ''}
                n={n}
                min={1}
                max={d.rules.queries[when]}
                set={(n) => change(i, { n })}
              />
            )}
            <ArrowRight size={16} />
            <select
              value={action}
              aria-label={t('then')}
              onChange={(e) => change(i, { do: e.target.value })}
            >
              {allowed
                .filter((k) => k !== 'make' || custom || action === 'make')
                .map((k) => (
                  <option key={k} value={k}>
                    {t(k)}
                  </option>
                ))}
            </select>
            {rows[i].route && (
              <RouteFields plan={rows[i].route!} change={(route) => change(i, { route })} />
            )}
            {action === 'train' && (
              <select
                aria-label={t('guardEquip')}
                value={rows[i].equip || ''}
                onChange={(e) => change(i, { equip: e.target.value || null })}
              >
                <option value="">{t('noCard')}</option>
                {d.rules.presets
                  .filter((k) => d.world.library[k]?.target === 'guard')
                  .map((k) => (
                    <option key={k} value={k}>
                      {cardName(k, d, t)}
                    </option>
                  ))}
              </select>
            )}
            {needsRecipe(rows[i]) && (
              <select
                className="recipeChoice"
                aria-label={t('formula')}
                value={recipes.includes(rows[i].recipe || '') ? rows[i].recipe : ''}
                onChange={(e) => change(i, { recipe: e.target.value })}
              >
                <option value="" disabled>
                  {t('missingRecipe')}
                </option>
                {recipes.map((name) => (
                  <option key={name} value={name}>
                    {name}
                  </option>
                ))}
              </select>
            )}
            {!last && (
              <div className="row tight">
                <Tool
                  icon={ArrowUp}
                  className="small"
                  label={t('up')}
                  disabled={!i}
                  onClick={() => move(i, i - 1)}
                />
                <Tool
                  icon={ArrowDown}
                  className="small"
                  label={t('down')}
                  disabled={i >= rows.length - 2}
                  onClick={() => move(i, i + 1)}
                />
                <Tool
                  icon={Trash2}
                  className="small danger"
                  label={t('remove')}
                  onClick={() => set(rows.filter((_, j) => i !== j))}
                />
              </div>
            )}
          </div>
        )
      })}
      {card.target === 'freighter' && !available(card, d.world) && (
        <small className="danger">
          {t(rows.some((r) => r.route && !r.route.amount) ? 'badRoute' : 'missingDepot')}
        </small>
      )}
      <div className="row buttons">
        <button
          className="soft"
          disabled={rows.length >= 8}
          onClick={() =>
            set([...rows.slice(0, -1), { when: 'lowFunds', n: 80, do: 'wait' }, rows.at(-1)!])
          }
        >
          <Plus size={16} />
          {t('addRule')}
        </button>
        <button className="primary" disabled={!available(card, d.world)} onClick={save}>
          <Save size={16} />
          {t('saveCard')}
        </button>
      </div>
    </div>
  )
}

function Workshop({ target, base, added }: { target: Kind; base?: Card; added: (k: string) => void }) {
  const { t, lang, d, send, notify, refreshHost } = useUI()
  const [route, setRoute] = useState('external'),
    [goal, setGoal] = useState(''),
    [text, setText] = useState('')
  const [model, setModel] = useState(''),
    [url, setURL] = useState(''),
    [key, setKey] = useState(''),
    [loading, busy] = useState(false)
  const [host, setHost] = useState(d.host)
  const local = route === 'local'
  const prompt = promptFor(d, target, goal, t, lang, base)
  async function copy() {
    try {
      await navigator.clipboard.writeText(prompt)
      notify(t('copied'))
    } catch {
      notify(t('clipboard'), true)
    }
  }
  async function call() {
    busy(true)
    try {
      if (route === 'host') {
        const out = await hostRequest(prompt, target)
        setHost(out.host)
        refreshHost(out.host)
        setText(JSON.stringify(out.card, null, 2))
      } else {
        const answer = await generate(url, key, model, prompt, local)
        const { raw, card } = preflight(answer)
        if (card.target !== target) throw new Error('wrongKind')
        setText(raw)
      }
    } catch (e) {
      notify(t((e as Error).message), true)
    } finally {
      busy(false)
    }
  }
  async function submit() {
    try {
      const { raw, card } = preflight(text)
      if (card.target !== target) throw new Error('wrongKind')
      const res = await send({ op: 'register', text: raw })
      if (res?.result) added(String(res.result))
    } catch (e) {
      notify(t((e as Error).message), true)
    }
  }
  return (
    <div className="stack workshop">
      <Tabs
        items={['external', 'api', 'local', 'host']}
        active={route}
        set={(k) => {
          if (!loading) {
            setRoute(k)
            setURL(k === 'local' ? 'http://127.0.0.1:11434/v1' : '')
            setKey('')
            setModel('')
            setText('')
          }
        }}
      />
      <label>
        {t('goal')}
        <input value={goal} maxLength={500} onChange={(e) => setGoal(e.target.value)} />
      </label>
      {route === 'external' ? (
        <>
          <p>{t('externalHelp')}</p>
          <label>
            {t('prompt')}
            <textarea readOnly value={prompt} onFocus={(e) => e.target.select()} />
          </label>
          <button className="soft" onClick={copy}>
            <Copy size={16} />
            {t('copy')}
          </button>
        </>
      ) : (
        <>
          {route === 'host' ? (
            host?.enabled ? (
              <div className="row">
                <p className="grow">{t('hostHelp', host.fee)}</p>
                <Icon name="token" size={24} />
                {host.tokens}
              </div>
            ) : (
              <p>{t('noHost')}</p>
            )
          ) : (
            <>
              <p>
                {t(local ? 'localHelp' : 'apiHelp')} {t('private')}
              </p>
              <label>
                {t('endpoint')}
                <input
                  type="url"
                  value={url}
                  onChange={(e) => setURL(e.target.value)}
                  autoComplete="off"
                  placeholder="https://…/v1"
                />
              </label>
              <div className="fields">
                <label>
                  {t('model')}
                  <input value={model} onChange={(e) => setModel(e.target.value)} autoComplete="off" />
                </label>
                <label>
                  {t('key')}
                  <input
                    type="password"
                    autoComplete="off"
                    value={key}
                    onChange={(e) => setKey(e.target.value)}
                  />
                </label>
              </div>
            </>
          )}
          <button
            className="soft"
            disabled={loading || (route === 'host' && !host?.enabled)}
            onClick={call}
          >
            <WandSparkles size={17} />
            {t(loading ? 'busyGenerating' : 'submit')}
          </button>
        </>
      )}
      <label>
        {t('paste')}
        <textarea
          value={text}
          spellCheck={false}
          maxLength={8192}
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      <button className="primary" disabled={loading || !text.trim()} onClick={submit}>
        {t('import')}
        <ArrowRight size={17} />
      </button>
    </div>
  )
}
