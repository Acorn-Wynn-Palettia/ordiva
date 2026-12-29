import { useState } from 'react'
import './flow.css'
import { ConfirmButton, Field, NumberField, Pair, Tip, usePlay } from './context'
import { cardTitle, t, unitsLabel } from './i18n/display'
import { local } from './language'
import { saveFile } from './net'
import { cardText } from './provider'
import {
  asDraft,
  canUseFlow,
  defaults,
  wiring,
  flowFields,
  origin,
  templates,
  upgradeNotice,
  valuesFor,
  worldOps,
} from './flow'
import type { Draft, FlowRun, FlowReceipt, Step } from './flow'
import { EntryView, responseText } from './FlowTree'
import { owned } from './types'
import type { Entity, Card, Result } from './types'

const faultText = (code: string) =>
  (
    ({
      limit: local('达到调用或步骤上限', 'Call or step limit reached'),
      cycle: local('检测到循环调用', 'Recursive call detected'),
      overflow: local('数值超出允许范围', 'Value outside the allowed range'),
    }) as Record<string, string>
  )[code] || code

function Settlement({ receipt: r }: { receipt: FlowReceipt }) {
  return (
    <div className="flow-receipt">
      <b className={r.OK ? 'good' : 'warn'}>
        {r.OK ? local('结算成功', 'Settled') : local('结算拒绝', 'Settlement rejected')}
      </b>
      <span>
        {r.Tick ? 't' + r.Tick + ' · ' : ''}
        {r.Actor} · {t(r.Action)} · {local('行动费 ', 'Fee ')}
        {r.Fee}
      </span>
      <p>{r.Reason}</p>
    </div>
  )
}
function Trace({ value: r }: { value: FlowRun }) {
  return (
    <div className="flow-trace">
      <div className="row wrap">
        <span className="badge">t{r.Tick}</span>
        <b>
          {local('入口答复', 'Entry reply')} · {responseText(r.Status, r.Value)}
        </b>
        {r.Fault && <span className="warn">{faultText(r.Fault)}</span>}
      </div>
      {r.Settled?.length ? (
        r.Settled.map((receipt, i) => <Settlement key={i} receipt={receipt} />)
      ) : (
        <Tip>{local('本次调用没有待结算的行动。', 'No world action submitted by this run.')}</Tip>
      )}
      <details>
        <summary>
          {local('查看调用轨迹', 'Call trace')} · {r.Steps.length}
        </summary>
        {r.Steps.map((s, i) => (
          <div className="flow-event" key={i} style={{ marginInlineStart: Math.min(5, s.Depth) * 9 }}>
            <small>
              {s.Actor}:{s.Port} · {s.Card} · {s.Path}
            </small>
            <code>
              {s.As ? s.As + ' ← ' : ''}
              {s.To ?? s.Op}({s.Args?.join(', ')}){s.Provider ? ' → ' + s.Provider : ''}
            </code>
            <b>{responseText(s.Status, s.Value)}</b>
          </div>
        ))}
      </details>
    </div>
  )
}

type Feedback = (r: Result) => void
export function ServiceSettings({
  unit: u,
  report,
  select,
}: {
  unit: Entity
  report: Feedback
  select: (id: string) => void
}) {
  const { g, run, working } = usePlay()
  const s = u.Services!
  const options = owned(g).filter((e) => e.ID !== u.ID && e.FlowFields)
  const [mode, setMode] = useState<string>(s.Mode)
  const [target, setTarget] = useState(s.OwnerID || '')
  const entry = g.Cards[s.Ports[0]]?.Flow?.Entries.find((e) => e.Port === 0)
  const main = entry?.Inputs.length === 0
  const missing = target && !options.some((o) => o.ID === target)
  const dirty = mode !== s.Mode || target !== (s.OwnerID || '')
  return (
    <div className="well service-settings">
      <div className="row wrap">
        <span className="badge">{s.Mode}</span>
        <b>
          {s.Mode === 'MAIN'
            ? local('每步从端口 0 开始', 'Run from port 0 every tick')
            : local('仅响应请求', 'Respond only')}
        </b>
      </div>
      <div className="flow-ports">
        {Object.entries(s.Ports).map(([p, id]) => (
          <button className="flow-port" key={p} onClick={() => select(id)}>
            <code>:{p}</code>
            <span translate="no">
              {g.Cards[id]?.Name} · v{g.Cards[id]?.Version}
            </span>
          </button>
        ))}
      </div>
      {u.Hold || u.Order ? (
        <Tip>
          {local(
            '当前待命或已有手动指派。恢复自动后才调度 MAIN。',
            'On hold or under manual orders. Resume automatic operation to run MAIN.',
          )}
        </Tip>
      ) : null}
      <details>
        <summary>{local('模式与 OWNER', 'Mode and OWNER')}</summary>
        <div className="flow-fields">
          <Field label={local('运行模式', 'Execution mode')}>
            <select value={mode} onChange={(e) => setMode(e.target.value)}>
              <option value="MAIN" disabled={!main}>
                MAIN · {local('主动运行', 'Run automatically')}
              </option>
              <option value="STATIC">STATIC · {local('仅应答', 'Respond only')}</option>
            </select>
          </Field>
          {!main && (
            <Tip>
              {local(
                'MAIN 需要已接入且没有必填输入的端口 0。',
                'MAIN needs an attached port 0 with no inputs.',
              )}
            </Tip>
          )}
          <Field label={local('所属实体 · OWNER', 'Owner entity · OWNER')}>
            <select value={target} onChange={(e) => setTarget(e.target.value)}>
              <option value="">{local('未指定', 'Unset')}</option>
              {missing && (
                <option value={target}>{local('原目标不可用', 'Previous target unavailable')}</option>
              )}
              {options.map((o) => (
                <option key={o.ID} value={o.ID}>
                  {o.Level} · {unitsLabel(g, o)}
                </option>
              ))}
            </select>
          </Field>
          <Tip>
            {local(
              'OWNER 只定位同席实体，不转移权限。固定坐标不会随实体移动。',
              'OWNER locates an entity on this seat without granting authority. Fixed addresses stay put.',
            )}
          </Tip>
          <button
            disabled={!dirty || !!missing || working}
            onClick={async () =>
              report(await run({ Op: 'configure', Actor: u.ID, Mode: mode, Target: target }))
            }
          >
            {local('应用运行设置', 'Apply settings')}
          </button>
        </div>
      </details>
      {s.Run && <Trace value={s.Run} />}
      {s.Last && !s.Run?.Settled?.some((r) => r.Actor === u.ID && r.Tick === s.Last!.Tick) && (
        <details>
          <summary>{local('本机最近结算', 'Last local settlement')}</summary>
          <Settlement receipt={s.Last} />
        </details>
      )}
    </div>
  )
}

function ParameterControls({ unit, card, report }: { unit: Entity; card: Card; report: Feedback }) {
  const { run, working } = usePlay()
  const [params, adjust] = useState(valuesFor(unit, card))
  const save = async (reset: boolean) => {
    const r = await run({ Op: 'parameters', Actor: unit.ID, Card: card.ID, Goods: reset ? {} : params })
    if (r.OK && reset) adjust(defaults(card.Flow!))
    report(r)
  }
  const bad = Object.values(params).some((n) => !Number.isInteger(n) || Math.abs(n) > 1e6)
  return (
    <div className="flow-tune">
      <strong>{local('仅调整这台实体', 'Adjust this entity only')}</strong>
      <div className="flow-values">
        {card.Flow!.Params.map((p) => (
          <NumberField
            key={p.Name}
            min={-1000000}
            label={'$' + p.Name}
            value={params[p.Name]}
            set={(n) => adjust({ ...params, [p.Name]: n })}
          />
        ))}
      </div>
      <div className="row wrap">
        <button disabled={working || bad} onClick={() => save(false)}>
          {local('应用参数', 'Apply parameters')}
        </button>
        <button className="link" disabled={working} onClick={() => save(true)}>
          {local('恢复卡片默认值', 'Reset defaults')}
        </button>
      </div>
      <Tip>
        {local(
          '不换装、不扣芯片。下方卡面展示当前生效值。',
          'No reload or Chip fee. The card below shows effective values.',
        )}
      </Tip>
    </div>
  )
}
function saveCard(draft: Draft) {
  saveFile(draft, 'ordiva-card-2.json', true)
}
function Connections({ links }: { links: ReturnType<typeof wiring> }) {
  const { g } = usePlay()
  return (
    <>
      {!!links.missing.length && (
        <p className="warn">
          {local(
            '当前无法接通，请核对地址、端口、权限和输入个数',
            'Currently unreachable. Check address, port, access and input count.',
          )}{' '}
          <code translate="no">{links.missing.join(' · ')}</code>
        </p>
      )}
      {!!links.effects.length && (
        <div className="flow-effects">
          <strong>{local('可能发生的行动与授权', 'Possible actions and permissions')}</strong>
          <div className="flow-ports">
            {links.effects.map((x) => (
              <span className="flow-port" translate="no" key={x}>
                {x}
              </span>
            ))}
          </div>
          <Tip>
            {local(
              '根据当前连线列出所有分支。成功执行一次行动收取 ',
              'Includes all connected branches. Fee per successful action ',
            )}
            {g.Config.Fee}
            {local(' 信用币，交接金额另计。', ' Credit, plus any transferred amount.')}
          </Tip>
        </div>
      )}
    </>
  )
}

export function FlowCard({
  card,
  unit,
  edit,
  report,
}: {
  card: Card
  unit: Entity
  edit: () => void
  report: Feedback
}) {
  const { g, working, run } = usePlay()
  const loaded = unit.Cards?.includes(card.ID)
  const flow = card.Flow!
  const draft = asDraft(card)
  const params = valuesFor(unit, card)
  const links = wiring(g, unit, flow.Entries, loaded ? card.ID : undefined)
  const { conflicts } = links
  const canLoad = canUseFlow(unit, card) && g.Me.Chip >= g.Config.LoadFee
  const override = conflicts.length > 0
  const equip = async () =>
    report(
      await run(
        loaded
          ? { Op: 'unload', Actor: unit.ID, Card: card.ID }
          : { Op: 'load', Actor: unit.ID, Cards: [card.ID], Mode: override ? 'replace' : undefined },
      ),
    )
  const main = flow.Entries.some((e) => e.Port === 0 && !e.Inputs.length)
  return (
    <div className="stack flow-card">
      <div className="well">
        <h3>
          <span translate="no">{cardTitle(card)}</span>{' '}
          <span className="badge">card-2 · v{card.Version}</span>
        </h3>
        <p translate="no">{card.Desc}</p>
        <Pair label={local('制卡来源', 'Source')}>{card.Source}</Pair>
        {!loaded && (
          <Tip>
            {local(
              '装入服务卡后暂停原预设的自动决策，手动指令仍优先。卸下最后一张服务卡后恢复预设。',
              'Service cards suspend preset automation. Manual orders still take priority. Unload the last service card to restore presets.',
            )}
          </Tip>
        )}
        {!loaded && !unit.Services && (
          <Pair label={local('装入后', 'After loading')}>{main ? 'MAIN' : 'STATIC'}</Pair>
        )}
        {!loaded && override && (
          <p className="warn">
            {local('将替换端口', 'Replaces ports')} <span translate="no">{conflicts.join(' · ')}</span>
          </p>
        )}
        <Connections links={links} />
        {!loaded && !canLoad && (
          <Tip>
            {local(
              '请检查芯片余额、实体类型和可读字段。',
              'Check Chip balance, entity type, and readable fields.',
            )}
          </Tip>
        )}
        <div className="row wrap">
          <ConfirmButton
            className={loaded ? '' : 'primary'}
            disabled={working || unit.Disabled || (!loaded && !canLoad)}
            onConfirm={equip}
            message={
              !loaded && override
                ? local(
                    '替换这些入口？未重新装入的旧入口将断开。',
                    'Replace these entries? Old entries not reloaded will be disconnected.',
                  )
                : undefined
            }
          >
            {loaded
              ? local('已装载 · 卸下', 'Loaded · Unload')
              : local('装载服务卡 · ', 'Load service card · ') + g.Config.LoadFee + local(' 芯片', ' Chip')}
          </ConfirmButton>
          <button onClick={edit}>{local('编辑卡面', 'Edit card')}</button>
          <button onClick={() => saveCard(draft)}>{local('导出原卡', 'Export original')}</button>
        </div>
      </div>
      {loaded && flow.Params.length > 0 && (
        <ParameterControls key={card.ID + JSON.stringify(params)} unit={unit} card={card} report={report} />
      )}
      {flow.Entries.map((e) => (
        <EntryView
          key={e.Port}
          entry={e}
          unit={unit}
          params={params}
          card={card.ID}
          run={loaded ? unit.Services?.Run : undefined}
        />
      ))}
      <details className="well">
        <summary>{local('原卡 DSL · 不含单机改值', 'Original DSL · excludes overrides')}</summary>
        <pre>{JSON.stringify(draft, null, 2)}</pre>
      </details>
    </div>
  )
}

function renamed(steps: Step[], from: string, to: string): Step[] {
  return steps.map((s) => ({
    ...s,
    Args: s.Args.map((a) => (a === '$' + from ? '$' + to : a)),
    Then: s.Then && renamed(s.Then, from, to),
    Else: s.Else && renamed(s.Else, from, to),
    Unknown: s.Unknown && renamed(s.Unknown, from, to),
  }))
}
export function FlowStudio({ unit, source, report }: { unit: Entity; source?: Card; report: Feedback }) {
  const { g, working, run, receiptPending } = usePlay()
  const presets = templates(g, unit)
  const [base, select] = useState(source?.ID || '0')
  const [custom, set] = useState<Draft>()
  const [preview, show] = useState<FlowRun>()
  const [error, tell] = useState('')
  const cards = Object.values(g.Cards).filter((c) => canUseFlow(unit, c))
  const original = cards.find((c) => c.ID === base)
  const draft = custom ?? (original ? asDraft(original) : presets[+base] || presets[0])
  const params = defaults(draft)
  const change = (d: Draft) => {
    set(d)
    show(undefined)
    tell('')
  }
  const canTest = g.Sandbox && g.Tick !== undefined
  const review = async (trial: boolean) => {
    tell('')
    show(undefined)
    try {
      const payload = cardText(JSON.stringify(draft), [], true)
      const r = await run({ Op: trial ? 'previewFlow' : 'compose', Actor: unit.ID, Payload: payload })
      if (trial && r.Preview) show(r.Preview)
      if (!r.OK) tell(r.Message)
      else if (!trial) report(r)
    } catch (err) {
      tell(err instanceof Error ? err.message : local('卡片格式无效', 'Invalid card'))
    }
  }
  const links = wiring(g, unit, draft.Entries)
  const nextPort = Array.from({ length: 64 }, (_, i) => i).find(
    (p) => !draft.Entries.some((e) => e.Port === p),
  )!
  const buttons = (
    <div className="row wrap">
      <button
        className="primary"
        disabled={working || receiptPending || unit.Disabled}
        onClick={() => review(false)}
      >
        {local('校验并登记', 'Validate and register')}
      </button>
      {canTest && (
        <button disabled={working || unit.Disabled || receiptPending} onClick={() => review(true)}>
          {local('隔离试跑一步', 'Try one isolated tick')}
        </button>
      )}
      <button className="link" onClick={() => saveCard(draft)}>
        {local('导出草稿', 'Export draft')}
      </button>
    </div>
  )
  return (
    <div className="stack flow-card flow-studio">
      <div className="well">
        {g.DSLVersion === 'card-1' && <p className="warn">{upgradeNotice()}</p>}
        <Field label={local('从模板或原卡开始', 'Start from a template or card')}>
          <select
            value={base}
            onChange={(e) => {
              select(e.target.value)
              set(undefined)
              show(undefined)
              tell('')
            }}
          >
            {presets.map((p, i) => (
              <option key={i} value={i}>
                {p.Name}
              </option>
            ))}
            {cards.map((c) => (
              <option translate="no" key={c.ID} value={c.ID}>
                {c.Name} · v{c.Version}
              </option>
            ))}
          </select>
        </Field>
        <div className="cols">
          <Field label={local('卡名', 'Card name')}>
            <input
              value={draft.Name}
              maxLength={48}
              onChange={(e) => change({ ...draft, Name: e.target.value })}
            />
          </Field>
          <Field label={local('说明', 'Description')}>
            <input value={draft.Desc} onChange={(e) => change({ ...draft, Desc: e.target.value })} />
          </Field>
        </div>
        <Tip>
          {local(
            '点击步骤可改写卡片。手工登记免费，装载才消耗芯片。',
            'Select a step to edit it. Manual registration is free. Loading consumes Chip.',
          )}
        </Tip>
        {unit.Level === 'T2' && (
          <Tip>
            {local(
              '若要自动往返，先给生产点装「接收与补给」，再为采运机选择「短途往返」。整批交付只处理相邻格。',
              'For a round trip, load Receive and refuel at the base and Short haul on the courier. Batch delivery handles adjacent handoffs only.',
            )}
          </Tip>
        )}
        <details>
          <summary>{local('变量、地址与权限', 'Variables, addresses and permissions')}</summary>
          <Tip>
            {local(
              '输入可用整数、@观测、$参数或先前命名的值。每步从端口 0 重新开始。LOCAL 由当前执行者解析，OWNER 需要在装载后指定。',
              'Use integers, @observations, $parameters, or earlier named values. Each tick restarts at port 0. LOCAL follows the current service. Set OWNER after loading.',
            )}
          </Tip>
          {Object.entries(flowFields(unit)).map(([k, title]) => (
            <Pair key={k} label={<code>{k}</code>}>
              {title}
            </Pair>
          ))}
          <h3>
            T4 · <code>{origin}</code>
          </h3>
          {Object.entries(worldOps(unit.Level)).map(([p, title]) => (
            <Pair key={p} label={':' + p}>
              {title}
            </Pair>
          ))}
          <Tip>
            {local(
              '服务的答复不会预留库存。交付和取款需要同席相邻生产点的对应交易答复。待结算的行动在后续步骤出错时仍独立处理。',
              'A reply does not reserve stock. Delivery and withdrawal require the matching offer from an adjacent base on this seat. Accepted actions settle independently, even after a later error.',
            )}
          </Tip>
        </details>
      </div>
      <div className="flow-tune">
        <strong>{local('卡片参数', 'Card parameters')}</strong>
        {draft.Params.map((p, i) => (
          <div key={i} className="flow-argument">
            <Field label={local('参数名', 'Parameter name')}>
              <input
                maxLength={24}
                value={p.Name}
                onChange={(ev) => {
                  const Name = ev.target.value
                  change({
                    ...draft,
                    Params: draft.Params.map((q, k) => (k === i ? { ...p, Name } : q)),
                    Entries: draft.Entries.map((e) => ({ ...e, Steps: renamed(e.Steps, p.Name, Name) })),
                  })
                }}
              />
            </Field>
            <NumberField
              label={local('默认值', 'Default') + ' $' + p.Name}
              value={p.Value}
              min={-1000000}
              set={(Value) =>
                change({ ...draft, Params: draft.Params.map((q, k) => (k === i ? { ...p, Value } : q)) })
              }
            />
            <button
              aria-label={local('移除参数 ', 'Remove parameter ') + p.Name}
              onClick={() => change({ ...draft, Params: draft.Params.filter((_, j) => i !== j) })}
            >
              −
            </button>
          </div>
        ))}
        {draft.Params.length < 8 && (
          <button
            className="link"
            onClick={() =>
              change({
                ...draft,
                Params: [...draft.Params, { Name: 'param' + (draft.Params.length + 1), Value: 1 }],
              })
            }
          >
            {local('＋ 添加参数', '＋ Add parameter')}
          </button>
        )}
      </div>
      <div className="well">
        {buttons}
        {canTest && (
          <Tip>
            {local(
              '试跑在副本上使用当前草稿与默认参数，按 MAIN 运行下一步，不保存世界变化。',
              'Preview uses this draft and its defaults in MAIN mode on a copy for one tick. Nothing is committed.',
            )}
          </Tip>
        )}
        <Connections links={links} />
        {error && (
          <p role="alert" className="warn">
            {error}
          </p>
        )}
        {preview && g.Tick !== undefined && <Trace value={preview} />}
      </div>
      {draft.Entries.map((e, i) => (
        <EntryView
          key={i}
          unit={unit}
          params={params}
          entry={e}
          card={preview?.Steps[0]?.Card}
          run={g.Tick !== undefined ? preview : undefined}
          change={(updated) =>
            change({ ...draft, Entries: draft.Entries.map((x, j) => (i === j ? updated : x)) })
          }
          remove={
            draft.Entries.length > 1
              ? () => change({ ...draft, Entries: draft.Entries.filter((_, j) => i !== j) })
              : undefined
          }
        />
      ))}
      {draft.Entries.length < 8 && (
        <button
          onClick={() =>
            change({
              ...draft,
              Entries: [
                ...draft.Entries,
                { Port: nextPort, Access: 'local', Inputs: [], Steps: [{ Op: 'return', Args: [] }] },
              ],
            })
          }
        >
          {local('＋ 添加端口', '＋ Add port')}
        </button>
      )}
      <details className="well">
        <summary>{local('查看当前草稿 DSL', 'View draft DSL')}</summary>
        <pre>{JSON.stringify(draft, null, 2)}</pre>
      </details>
    </div>
  )
}
