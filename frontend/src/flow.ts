import { local } from './language'
import type { Card, Entity, Game, Stock } from './types'

export type Step = {
  Op: string
  Args: string[]
  As?: string
  To?: string
  Port?: number
  Then?: Step[]
  Else?: Step[]
  Unknown?: Step[]
}
export type Entry = {
  Port: number
  Access: 'team' | 'local'
  Offer?: 'receive' | 'fund'
  Inputs: string[]
  Steps: Step[]
}
export type Flow = { Params: { Name: string; Value: number }[]; Entries: Entry[] }
export type Draft = Flow & { Format: 'card-2'; Name: string; Desc: string }
export type FlowReceipt = {
  Actor: string
  Action: string
  Reason: string
  Tick: number
  Seq: number
  Amount: number
  Fee: number
  OK: boolean
}
export type TraceStep = {
  Actor: string
  Card: string
  Port: number
  Path: string
  Depth: number
  Op: string
  To?: string
  Provider?: string
  As?: string
  Args?: string[]
  Status: string
  Value: number
}
export type FlowRun = {
  Root: string
  Tick: number
  Status: string
  Value: number
  Fault?: string
  Steps: TraceStep[]
  Settled?: FlowReceipt[]
}
export type Services = {
  Mode: 'MAIN' | 'STATIC'
  OwnerID?: string
  Ports: Record<number, string>
  Params?: Record<string, Stock>
  Last?: FlowReceipt
  Run?: FlowRun
}

export const origin = '(0,0,0,0,0)'
export const upgradeNotice = () =>
  local(
    '首次登记服务卡后，旧版游戏将无法打开这个世界。需要回退时，请先备份存档。',
    'After the first service card is registered, older versions cannot open this world. Back up the save first if you need to go back.',
  )
export const address = (u: Entity) => u.Level + '@' + u.At.X + ',' + u.At.Y
export const worldOps = (level: string): Record<number, string> =>
  level === 'T2'
    ? {
        3: local('交付 · 接收答复、数量、保留额', 'Deliver · receive reply, amount, reserve'),
        5: local('前进一步 · X、Y、停靠距离', 'Step · X, Y, stop radius'),
        6: local('采集 · 数量', 'Collect · amount'),
        7: local('取款 · 拨付答复、数量', 'Withdraw · funding reply, amount'),
      }
    : { 4: local('调度 · X、Y、1 待命或 2 恢复', 'Signal · X, Y, 1 hold or 2 resume') }

export const opLabels = (): Record<string, string> => ({
  pos: local('调用服务', 'Call service'),
  if: local('条件分支', 'Branch'),
  return: local('返回', 'Return'),
  reject: local('拒绝', 'Decline'),
  set: local('赋值', 'Assign'),
  min: local('取较小值', 'Minimum'),
  max: local('取较大值', 'Maximum'),
  add: local('相加', 'Add'),
  sub: local('相减', 'Subtract'),
  eq: local('等于', 'Equal'),
  gt: local('大于', 'Greater'),
  ge: local('至少', 'At least'),
  lt: local('小于', 'Less'),
  le: local('至多', 'At most'),
  and: local('并且', 'And'),
  or: local('或者', 'Or'),
  not: local('取反', 'Not'),
  known: local('有数值', 'Is numeric'),
  denied: local('已拒绝', 'Declined'),
  accepted: local('已受理', 'Accepted'),
  failed: local('调用不可用', 'Unavailable'),
  none: local('无返回值', 'No value'),
})
export const branchLabels = () => ({
  Then: local('满足', 'If true'),
  Else: local('不满足', 'If false'),
  Unknown: local('信息未知', 'If unknown'),
})
export const branches = ['Then', 'Else', 'Unknown'] as const
export const argsCount = (op: string) =>
  ['pos', 'return', 'reject'].includes(op)
    ? 0
    : ['if', 'set', 'known', 'denied', 'accepted', 'failed', 'none', 'not'].includes(op)
      ? 1
      : 2
export const isCalc = (op: string) => !['if', 'pos', 'return', 'reject'].includes(op)
export function asDraft(c: Card): Draft {
  return { Format: 'card-2', Name: c.Name, Desc: c.Desc, Params: c.Flow!.Params, Entries: c.Flow!.Entries }
}
export function flowFields(u: Entity): Record<string, string> {
  const names: Record<string, [string, string]> = {
    balance: ['本机余额，含货量', 'Local Credit, including cargo'],
    cargo: ['随身货量', 'Cargo'],
    fee: ['一次行动费', 'Action fee'],
    free: ['可接收余额空间', 'Free Credit storage'],
    hp: ['耐久', 'Hit points'],
    available: ['指定产点库存，离开后未知', 'Source stock, unknown when away'],
    tick: ['世界步数', 'World tick'],
    x: ['本机世界 X', 'Own world X'],
    y: ['本机世界 Y', 'Own world Y'],
    callerX: ['直接调用者 X', 'Caller X'],
    callerY: ['直接调用者 Y', 'Caller Y'],
    homeX: ['原生产点 X', 'Home X'],
    homeY: ['原生产点 Y', 'Home Y'],
    sourceX: ['指定产点 X', 'Source X'],
    sourceY: ['指定产点 Y', 'Source Y'],
    toHome: ['至交接位的已知路线步数', 'Steps to handoff'],
    toSource: ['至产点的已知路线步数', 'Steps to source'],
    last: [
      '本机最近一笔服务结算，成功 1、失败 0、无记录未知',
      'Last own settlement, 1 success, 0 failure, unknown until first',
    ],
    lastAmount: [
      '最近成交请求的数量，失败为 0，无记录未知',
      'Last settled request amount, 0 on failure, unknown until first',
    ],
  }
  return Object.fromEntries((u.FlowFields || []).map((k) => ['@' + k, names[k] ? local(...names[k]) : k]))
}

export const defaults = (flow: Flow) => Object.fromEntries(flow.Params.map((p) => [p.Name, p.Value])) as Stock
export const valuesFor = (actor: Entity, card: Card) => ({
  ...defaults(card.Flow!),
  ...actor.Services?.Params?.[card.ID],
})
export function eachStep(steps: Step[]): Step[] {
  return steps.flatMap((step) => [step, ...branches.flatMap((k) => eachStep(step[k] || []))])
}
export const canUseFlow = (unit: Entity, c: Card) =>
  c.Flow &&
  c.Scope === unit.Level &&
  !!unit.FlowFields &&
  c.Flow.Entries.every((e) =>
    eachStep(e.Steps).every((s) =>
      s.Args.every((a) => !a.startsWith('@') || unit.FlowFields!.includes(a.slice(1))),
    ),
  )

// Template functions produce only regular, editable DSL. The engine has no
// special case for a template, its name, or its parameter names.
const calc = (Op: string, As: string, ...Args: string[]): Step => ({ Op, As, Args })
const call = (To: string, Port: number, Args: string[], As: string): Step => ({
  Op: 'pos',
  To,
  Port,
  Args,
  As,
})
const end = (...Args: string[]): Step => ({ Op: 'return', Args })
const when = (test: string, ...Then: Step[]): Step => ({ Op: 'if', Args: [test], Then })
const entry = (Port: number, Steps: Step[], Inputs: string[] = [], Offer?: Entry['Offer']): Entry => ({
  Port,
  Access: Inputs.length ? 'team' : 'local',
  Inputs,
  Steps,
  ...(Offer ? { Offer } : {}),
})
const flow = (Name: string, Desc: string, params: Stock, ...Entries: Entry[]): Draft => ({
  Format: 'card-2',
  Name,
  Desc,
  Params: Object.entries(params).map(([Name, Value]) => ({ Name, Value })),
  Entries,
})
const request = (port: number, ...args: string[]): Step[] => [call(origin, port, args, 'ack'), end('ack')]

export function templates(g: Game, u: Entity): Draft[] {
  const parent = g.Units[u.Home]
  const target = u.Services?.OwnerID ? 'OWNER' : parent ? address(parent) : 'OWNER'
  const blank = flow(
    local('新服务卡', 'New service'),
    local('返回本机余额', 'Return local balance'),
    {},
    entry(0, [end('@balance')]),
  )
  if (u.Level === 'T1')
    return [
      flow(
        local('请求同格调度', 'Request a signal'),
        local('听取协调建议，本格调度由信标提交', 'Ask for advice, then signal from this beacon'),
        { signal: 1 },
        entry(0, [
          call(target, 8, ['$signal'], 'advice'),
          when('advice', ...request(4, '@x', '@y', 'advice')),
        ]),
      ),
      blank,
    ]
  if (u.Level === 'T3') {
    const receive = entry(2, [calc('min', 'offer', '@free', 'want'), end('offer')], ['want'], 'receive')
    const fund = entry(
      7,
      [
        calc('sub', 'spare', '@balance', '$keep'),
        calc('ge', 'ok', 'spare', 'need'),
        when('ok', end('need')),
        { Op: 'reject', Args: [] },
      ],
      ['need'],
      'fund',
    )
    return [
      flow(
        local('接收整批交付', 'Batch receiver'),
        local('只答复可接收的数量，不承诺保留空间', 'Quote available room without reserving it'),
        {},
        receive,
      ),
      flow(
        local('接收与补给', 'Receive and refuel'),
        local(
          '端口 2 接收，端口 7 在保留额之上拨付。并发取款共用可拨额度',
          'Receive on 2 and offer funds on 7. Concurrent draws share the grant',
        ),
        { keep: 5 },
        receive,
        fund,
      ),
      flow(
        local('协调信标', 'Beacon coordinator'),
        local('把获准信号返回给信标', 'Reply with a permitted signal'),
        {},
        entry(
          8,
          [calc('eq', 'allowed', 'signal', '1'), when('allowed', end('signal')), end('2')],
          ['signal'],
        ),
      ),
      blank,
    ]
  }
  const helper = entry(1, [
    calc('sub', 'cash', '@balance', '@fee'),
    calc('sub', 'cash', 'cash', '$keep'),
    calc('max', 'cash', 'cash', '0'),
    calc('min', 'can', '@cargo', 'cash'),
    end('can'),
  ])
  const deliver = [
    call('LOCAL', 1, [], 'can'),
    calc('ge', 'ready', 'can', '$batch'),
    when(
      'ready',
      call(target, 2, ['$batch'], 'offer'),
      calc('ge', 'fits', 'offer', '$batch'),
      when('fits', ...request(3, 'offer', '$batch', '$keep')),
    ),
  ]
  const circuit = [
    calc('ge', 'full', '@cargo', '$batch'),
    when(
      'full',
      calc('gt', 'away', '@toHome', '0'),
      when('away', ...request(5, '@homeX', '@homeY', '1')),
      ...deliver,
      end(),
    ),
    calc('eq', 'base', '@toHome', '0'),
    calc('lt', 'low', '@balance', '$fuel'),
    calc('and', 'refuel', 'base', 'low'),
    when(
      'refuel',
      calc('sub', 'need', '$fuel', '@balance'),
      calc('add', 'need', 'need', '@fee'),
      call(target, 7, ['need'], 'grant'),
      ...request(7, 'grant', 'need'),
    ),
    calc('gt', 'travel', '@toSource', '0'),
    when('travel', ...request(5, '@sourceX', '@sourceY', '0')),
    calc('sub', 'left', '$batch', '@cargo'),
    calc('ge', 'enough', '@available', 'left'),
    when('enough', ...request(6, 'left')),
  ]
  return [
    flow(
      local('整批交付', 'Batch delivery'),
      local('在生产点相邻格交付，须有接收服务', 'Hand off beside a base with a receiver'),
      { batch: 24, keep: 2 },
      entry(0, deliver),
      helper,
    ),
    flow(
      local('短途往返', 'Short haul'),
      local(
        '教程短线。需装采集和运输，生产点装接收与补给',
        'Tutorial route. Requires gather, haul and a base with Receive and refuel',
      ),
      { batch: 24, keep: 2, fuel: 8 },
      entry(0, circuit),
      helper,
    ),
    flow(
      local('预留行动费', 'Reserve funds'),
      local('替换端口 1 的计算', 'Replace the calculation on port 1'),
      { keep: 4 },
      helper,
    ),
    blank,
  ]
}

// Read the projected port tables without executing any step. Include every
// branch, even branches which may not run. A service may call another actor.
export function wiring(g: Game, unit: Entity, entries: Entry[], installed?: string) {
  const conflicts = new Set<string>()
  const missing = new Set<string>()
  const effects = new Set<string>()
  const series = 'pos-' + unit.Level + '-' + Math.min(...entries.map((e) => e.Port))
  const own = new Map<number, Entry>()
  const seen = new Set<string>()
  const active = Object.values(g.Units).filter((u) => u.Owner === g.Me.ID && u.FlowFields)
  const lookup = (e: Entity, p: number) => {
    const id = e.Services?.Ports[p]
    return id ? g.Cards[id]?.Flow?.Entries.find((x) => x.Port === p) : undefined
  }
  for (const [p, id] of Object.entries(unit.Services?.Ports || {})) {
    const entry = lookup(unit, +p)
    if (!installed && (g.Cards[id]?.Family === series || entries.some((e) => e.Port === +p)))
      conflicts.add(':' + p + ' ' + g.Cards[id]?.Name)
    else if (entry) own.set(+p, entry)
  }
  if (!installed) entries.forEach((e) => own.set(e.Port, e))
  function check(actor: Entity, entry: Entry) {
    const key = actor.ID + ':' + entry.Port
    if (seen.has(key)) return
    seen.add(key)
    if (entry.Offer === 'fund') effects.add(actor.ID + ' · ' + local('可授权拨付', 'May authorize funding'))
    if (entry.Offer === 'receive')
      effects.add(actor.ID + ' · ' + local('可授权收货', 'May authorize receipt'))
    for (const step of eachStep(entry.Steps)) {
      if (step.Op !== 'pos') continue
      if (step.To === origin) {
        effects.add(
          actor.ID + ' → T4:' + step.Port + ' ' + (worldOps(actor.Level)[step.Port!]?.split(' · ')[0] ?? ''),
        )
        continue
      }
      const targets =
        step.To === 'LOCAL'
          ? [actor]
          : active.filter((t) =>
              step.To === 'OWNER' ? t.ID === actor.Services?.OwnerID : address(t) === step.To,
            )
      const target = targets.length === 1 ? targets[0] : undefined
      const next = target?.ID === unit.ID ? own.get(step.Port!) : target && lookup(target, step.Port!)
      if (
        !target ||
        !next ||
        (target.ID !== actor.ID && next.Access !== 'team') ||
        next.Inputs.length !== step.Args.length
      ) {
        missing.add(actor.ID + ' → ' + step.To + ':' + step.Port)
        continue
      }
      check(target, next)
    }
  }
  for (const e of entries) {
    if (!installed || unit.Services?.Ports[e.Port] === installed) check(unit, e)
  }
  return { conflicts: [...conflicts], missing: [...missing], effects: [...effects] }
}
