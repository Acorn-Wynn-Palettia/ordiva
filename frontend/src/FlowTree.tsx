import { useState, type ReactNode } from 'react'
import { Field, NumberField, Tip, usePlay } from './context'
import {
  address,
  argsCount,
  branchLabels,
  branches,
  flowFields,
  isCalc,
  opLabels,
  origin,
  worldOps,
} from './flow'
import type { Entry, Step, FlowRun } from './flow'
import type { Entity, Stock } from './types'
import { owned } from './types'
import { local } from './language'

export const responseText = (status: string, value: number) =>
  (
    ({
      number: String(value),
      accepted: local('已受理', 'Accepted'),
      denied: local('已拒绝', 'Declined'),
      unavailable: local('不可用', 'Unavailable'),
      unknown: local('未知', 'Unknown'),
      none: local('无值', 'No value'),
      fault: local('执行中止', 'Run stopped'),
      then: local('满足', 'True'),
      else: local('不满足', 'False'),
    }) as Record<string, string>
  )[status] ?? status

export const entryLabel = (e: Entry) =>
  [
    local('端口 ', 'Port ') + e.Port,
    e.Access === 'local' ? local('仅本机', 'Local only') : local('同席', 'Same seat'),
    e.Offer === 'receive'
      ? local('接收上限', 'Receive limit')
      : e.Offer === 'fund'
        ? local('拨付上限', 'Funding limit')
        : '',
    e.Inputs.length ? '(' + e.Inputs.join(', ') + ')' : '',
  ]
    .filter(Boolean)
    .join(' · ')

const symbol: Record<string, string> = {
  eq: '=',
  ge: '≥',
  le: '≤',
  gt: '>',
  lt: '<',
  sub: '−',
  add: '+',
  and: '∧',
  or: '∨',
}
function describe(s: Step, params: Stock, level: string) {
  const args = s.Args.map((a) =>
    a.startsWith('$') && params[a.slice(1)] !== undefined ? a + '·' + params[a.slice(1)] : a,
  )
  let summary = opLabels()[s.Op] + ' ' + args.join(', ')
  if (symbol[s.Op]) summary = args.join(' ' + symbol[s.Op] + ' ')
  if (s.Op === 'pos') {
    const name = s.To === origin ? worldOps(level)[s.Port!]?.split(' · ')[0] : ''
    summary =
      (s.To === origin ? 'T4' : s.To) + ':' + s.Port + ' ' + (name ?? '') + '(' + args.join(', ') + ')'
  }
  return (s.As ? s.As + ' ← ' : '') + summary
}
function replace<T>(list: T[], at: number, value: T) {
  return list.map((item, i) => (i === at ? value : item))
}
function newStep(Op: string): Step {
  const base: Step = { Op, Args: Array(argsCount(Op)).fill('0') }
  if (isCalc(Op)) return { ...base, As: 'value' }
  if (Op === 'pos') return { ...base, To: 'LOCAL', Port: 1, As: 'reply' }
  if (Op === 'if') return { ...base, Then: [newStep('return')] }
  return base
}
type EditProps = { unit: Entity; step: Step; variables: string[]; change: (s: Step) => void }
function StepFields({ unit, step: s, variables, change }: EditProps) {
  const { g } = usePlay()
  const targets = owned(g).filter((e) => e.ID !== unit.ID && e.FlowFields)
  const addressList = ['LOCAL', 'OWNER', origin, ...targets.map(address)]
  const services = worldOps(unit.Level)
  const targetLabels: Record<string, string> = {
    LOCAL: local('本机', 'This entity'),
    OWNER: local('所属实体', 'Owner entity'),
    [origin]: local('世界服务', 'World services'),
  }
  const arity: Record<number, number> = { 3: 3, 4: 3, 5: 3, 6: 1, 7: 2 }
  function endpoint(to: string, port: number) {
    const args = to === origin ? Array.from({ length: arity[port] || 0 }, (_, j) => s.Args[j] ?? '0') : s.Args
    change({ ...s, To: to, Port: port, Args: args })
  }
  const parameters = s.To === origin ? services[s.Port!]?.split(' · ')[1]?.split(/、|, /) : undefined
  return (
    <div className="flow-fields">
      <div className="cols">
        <Field label={local('步骤类型', 'Operation')}>
          <select value={s.Op} onChange={(e) => change(newStep(e.target.value))}>
            {Object.entries(opLabels()).map(([op, label]) => (
              <option key={op} value={op} translate="no">
                {label} · {op}
              </option>
            ))}
          </select>
        </Field>
        {(isCalc(s.Op) || s.Op === 'pos') && (
          <Field
            label={
              s.Op === 'pos'
                ? local('保存答复为（可空）', 'Reply name (optional)')
                : local('赋值给', 'Assign to')
            }
          >
            <input
              maxLength={24}
              value={s.As ?? ''}
              placeholder="result"
              onChange={(e) => change({ ...s, As: e.target.value || undefined })}
            />
          </Field>
        )}
      </div>
      {s.Op === 'pos' && (
        <>
          <div className="cols">
            <Field label={local('选择地址', 'Destination')}>
              <select
                value={addressList.includes(s.To!) ? s.To : 'fixed'}
                onChange={(e) => {
                  const to = e.target.value
                  endpoint(
                    to === 'fixed' ? 'T2@0,0' : to,
                    to === origin ? Number(Object.keys(services)[0]) : s.Port!,
                  )
                }}
              >
                {addressList.map((to) => (
                  <option key={to} value={to}>
                    {targetLabels[to] || targets.find((e) => address(e) === to)?.Name} · {to}
                  </option>
                ))}
                <option value="fixed">{local('其他固定位置', 'Other fixed position')}</option>
              </select>
            </Field>
            {s.To === origin ? (
              <Field label={local('世界端口', 'World port')}>
                <select value={s.Port} onChange={(e) => endpoint(origin, +e.target.value)}>
                  {Object.entries(services).map(([p, title]) => (
                    <option key={p} value={p}>
                      {p} · {title}
                    </option>
                  ))}
                </select>
              </Field>
            ) : (
              <NumberField
                label={local('调用端口', 'Call port')}
                value={s.Port!}
                max={63}
                set={(Port) => change({ ...s, Port })}
              />
            )}
          </div>
          {!['LOCAL', 'OWNER', origin].includes(s.To!) && (
            <Field label={local('层级与世界坐标', 'Level and world coordinates')}>
              <input
                value={s.To}
                placeholder="T3@-1,2"
                onChange={(e) => change({ ...s, To: e.target.value })}
              />
            </Field>
          )}
        </>
      )}
      {s.Args.map((a, i) => (
        <div key={i} className="flow-argument">
          <Field label={parameters?.[i] ?? local('输入 ', 'Input ') + (i + 1)}>
            <input
              value={a}
              maxLength={25}
              spellCheck={false}
              onChange={(e) => change({ ...s, Args: replace(s.Args, i, e.target.value) })}
            />
          </Field>
          <select
            aria-label={local('选值 ', 'Pick value ') + (i + 1)}
            value=""
            onChange={(e) => {
              if (e.target.value) change({ ...s, Args: replace(s.Args, i, e.target.value) })
            }}
          >
            <option value="">{local('引用值', 'Use value')}</option>
            {variables.map((v) => (
              <option key={v} translate="no" value={v}>
                {v} {flowFields(unit)[v] || ''}
              </option>
            ))}
          </select>
          {((s.Op === 'pos' && s.To !== origin) || s.Op === 'return') && (
            <button
              aria-label={local('移除输入 ', 'Remove input ') + (i + 1)}
              onClick={() => change({ ...s, Args: s.Args.filter((_, j) => i !== j) })}
            >
              −
            </button>
          )}
        </div>
      ))}
      {((s.Op === 'pos' && s.To !== origin && s.Args.length < 6) ||
        (s.Op === 'return' && !s.Args.length)) && (
        <button className="link" onClick={() => change({ ...s, Args: [...s.Args, '0'] })}>
          {local('＋ 增加输入', '＋ Add input')}
        </button>
      )}
    </div>
  )
}

// Closed steps only need their summaries. A full card may have dozens of
// steps, each with editable arguments and their own list of valid values.
function StepEditor({ title, children }: { title: ReactNode; children: ReactNode }) {
  const [open, toggle] = useState(false)
  return (
    <details onToggle={(ev) => toggle(ev.currentTarget.open)}>
      <summary>{title}</summary>
      {open && children}
    </details>
  )
}
type TreeProps = {
  unit: Entity
  params: Stock
  steps: Step[]
  prefix?: string
  vars: string[]
  change?: (list: Step[]) => void
  run?: FlowRun
  card?: string
  port: number
}
function Steps({ unit, params, steps, prefix = '', vars, change, run, card, port }: TreeProps) {
  const [yes, no, unknown] = Object.values(branchLabels())
  return (
    <div className="flow-steps">
      {steps.map((step, i) => {
        const path = prefix + (i + 1)
        const available = Array.from(
          new Set([...vars, ...steps.slice(0, i).flatMap((s) => (s.As ? [s.As] : []))]),
        )
        const hits =
          run?.Steps.filter(
            (t) => t.Actor === unit.ID && t.Card === card && t.Port === port && t.Path === path,
          ) ?? []
        const update = (s: Step) => change?.(replace(steps, i, s))
        const move = (delta: number) => {
          const next = [...steps]
          next.splice(i, 1)
          next.splice(i + delta, 0, step)
          change?.(next)
        }
        const title = (
          <>
            <span className="flow-index">{i + 1}</span>
            <span translate="no">{describe(step, params, unit.Level)}</span>
            {hits.map((hit, j) => (
              <b key={j} className="flow-read">
                {responseText(hit.Status, hit.Value)}
              </b>
            ))}
          </>
        )
        return (
          <div
            key={i}
            className={
              'flow-statement ' + (hits.length ? 'visited ' : '') + (step.Op === 'pos' ? 'call' : '')
            }
          >
            {change ? (
              <StepEditor title={title}>
                <StepFields unit={unit} step={step} variables={available} change={update} />
                <div className="row wrap">
                  <button disabled={i === 0} onClick={() => move(-1)}>
                    {local('↑ 上移', '↑ Move up')}
                  </button>
                  <button disabled={i + 1 === steps.length} onClick={() => move(1)}>
                    {local('↓ 下移', '↓ Move down')}
                  </button>
                  <button onClick={() => change([...steps.slice(0, i), newStep('set'), ...steps.slice(i)])}>
                    {local('在前面插入', 'Insert before')}
                  </button>
                  <button className="warn" onClick={() => change(steps.filter((_, j) => j !== i))}>
                    {local('删除步骤', 'Remove step')}
                  </button>
                </div>
              </StepEditor>
            ) : (
              <div className="flow-line">{title}</div>
            )}
            {step.Op === 'if' &&
              branches.map((branch, j) => {
                const list = step[branch] || []
                const label = [yes, no, unknown][j]
                if (!list.length && !change)
                  return branch === 'Unknown' ? (
                    <div key={branch} className="flow-unknown">
                      {local('未知时结束此次调用', 'Unknown ends this call')}
                    </div>
                  ) : null
                const setBranch = change
                  ? (next: Step[]) =>
                      update({ ...step, [branch]: next.length || branch === 'Then' ? next : undefined })
                  : undefined
                if (!list.length && change && branch !== 'Then')
                  return (
                    <button className="link" key={branch} onClick={() => setBranch?.([newStep('return')])}>
                      {'＋ ' + label}
                    </button>
                  )
                return (
                  <div className="flow-branch" key={branch}>
                    <small>{label}</small>
                    <Steps
                      unit={unit}
                      port={port}
                      params={params}
                      steps={list}
                      prefix={path + '.' + branch.toLowerCase() + '.'}
                      vars={available}
                      change={setBranch}
                      run={run}
                      card={card}
                    />
                  </div>
                )
              })}
          </div>
        )
      })}
      {change && (
        <button className="flow-add" onClick={() => change([...steps, newStep('set')])}>
          {local('＋ 添加步骤', '＋ Add step')}
        </button>
      )}
    </div>
  )
}

type EntryProps = {
  unit: Entity
  entry: Entry
  params: Stock
  card?: string
  run?: FlowRun
  change?: (entry: Entry) => void
  remove?: () => void
}
export function EntryView({ unit, entry: e, params, card, run, change, remove }: EntryProps) {
  const variables = [
    ...e.Inputs,
    ...Object.keys(params).map((k) => '$' + k),
    ...Object.keys(flowFields(unit)),
  ]
  const disconnected = card && unit.Cards?.includes(card) && unit.Services?.Ports[e.Port] !== card
  return (
    <section className={'flow-entry' + (disconnected ? ' disconnected' : '')}>
      <header>
        <strong translate="no">{entryLabel(e)}</strong>
        {disconnected && <span className="warn">{local('未接入', 'Disconnected')}</span>}
      </header>
      {change && (
        <details className="flow-contract">
          <summary>{local('编辑入口和访问权限', 'Edit entry and permissions')}</summary>
          <div className="cols">
            <NumberField
              label={local('端口号', 'Port number')}
              value={e.Port}
              max={63}
              set={(Port) => change({ ...e, Port })}
            />
            <Field label={local('访问范围', 'Access')}>
              <select
                value={e.Access}
                onChange={(v) =>
                  change({ ...e, Access: v.target.value as Entry['Access'], Offer: undefined })
                }
              >
                <option value="local">{local('仅本机', 'Local only')}</option>
                <option value="team">{local('同席实体', 'Same seat')}</option>
              </select>
            </Field>
          </div>
          {unit.Level === 'T3' && e.Access === 'team' && (
            <Field label={local('答复的交易权限', 'What the reply authorizes')}>
              <select
                value={e.Offer || ''}
                onChange={(v) => change({ ...e, Offer: (v.target.value || undefined) as Entry['Offer'] })}
              >
                <option value="">{local('无 · 仅普通答复', 'None · ordinary reply')}</option>
                <option value="receive">{local('接收货款上限', 'Maximum receipt')}</option>
                <option value="fund">{local('允许取款上限', 'Maximum withdrawal')}</option>
              </select>
            </Field>
          )}
          <Field label={local('输入名 · 用逗号分隔', 'Input names · comma-separated')}>
            <input
              placeholder="amount,limit"
              value={e.Inputs.join(',')}
              onChange={(v) =>
                change({
                  ...e,
                  Inputs: v.target.value ? v.target.value.split(/[,，]/).map((s) => s.trim()) : [],
                })
              }
            />
          </Field>
          {remove && (
            <button className="warn" onClick={remove}>
              {local('删除入口', 'Remove entry')}
            </button>
          )}
        </details>
      )}
      {e.Offer === 'fund' && (
        <Tip>
          {local(
            '此入口允许同席相邻单位在答复金额内取款，仍需通过世界结算。',
            'An adjacent unit on this seat may withdraw up to the reply amount, subject to settlement.',
          )}
        </Tip>
      )}
      <Steps
        unit={unit}
        params={params}
        steps={e.Steps}
        vars={variables}
        card={card}
        run={run}
        port={e.Port}
        change={change ? (Steps) => change({ ...e, Steps }) : undefined}
      />
    </section>
  )
}
