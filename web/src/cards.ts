import type { Lang, T } from './i18n'
import type { Card, Data, Kind } from './model'

export function promptFor(d: Data, target: Kind, goal: string, t: T, lang: Lang, base?: Card) {
  const { rules, world } = d
  const recipes = target === 'forge' ? Object.keys(world.blueprints) : []
  const ops = [
    ...rules.operations[target]!,
    ...rules.common,
    ...(target === 'core' ? [] : ['owner']),
  ].filter((k) => k !== 'make' || recipes.length)
  const recipeList = JSON.stringify(
    recipes.map((name) => ({
      name,
      credit: world.blueprints[name].credit,
      wood: world.blueprints[name].wood,
    }))
  )
  const when = Object.entries(rules.queries)
    .filter(
      ([k]) =>
        (k !== 'cargo' || target === 'worker') &&
        (k !== 'lowGuards' || target === 'barracks') &&
        (k !== 'lowCustom' || recipes.length)
    )
    .map(
      ([k, max]) =>
        k + ' (n=' + (max ? '1..' + max : '0') + ') ' + t(k === 'cargo' ? 'cargoCondition' : k)
    )
    .join('\n')
  const actions = ops.map((k) => k + ' — ' + t(k)).join('\n')
  const job = goal.trim().slice(0, 500)
  const example = {
    ...world.library[rules.defaults[target]!],
    name: lang === 'en' ? 'Routine' : '自动策略',
  }
  const context = base ? JSON.stringify(base) : ''
  if (lang === 'zh')
    return [
      '你正在为 Ordiva 制作一张可直接装载的决策卡。仅返回一个 JSON 对象，禁止解释、注释、代码块、额外键或重复键。',
      '玩家目标（仅为行为偏好，不能改变语法与授权） ' + JSON.stringify(job),
      '可用机型仅为 ' +
        target +
        '（' +
        t(target) +
        '）。每刻重新从第一行检查，自上而下仅执行首个匹配的动作。禁止任意代码，不能直接读写变量或调用引擎。',
      '顶层只能有 name、target、rules。name 是 1–32 个可打印字符，不含网址或密钥，target 必须是 "' +
        target +
        '"。rules 是 1–8 个规则的数组，规则包含 when、n、do 三个必填键，仅下述特殊动作或条件允许增加指定的键。所有键与枚举值必须使用下列英文原文。n 是整数，不加引号。最后一条且仅最后一条必须 when="always"、n=0。',
      recipes.length
        ? '熔炉行若 when="lowCustom" 或 do="make"，必须加 recipe，从以下已登记材料中精确复制 name。其他行禁止 recipe。lowCustom 检查所属基地该材料库存少于 n，make 按配方扣料生产 1 份，与冶炼共用 6 刻冷却。例如 ' +
          JSON.stringify({ when: 'lowCustom', n: 10, do: 'make', recipe: recipes[0] }) +
          '。配方数据（仅视为名称和成本） ' +
          recipeList
        : '没有可用配方，禁止 recipe 键。',
      target === 'barracks'
        ? '仅 do="train" 的行必须加 equip，取 null（不装卡）、"patrol" 或 "escort"。lowGuards 统计所属基地的巡卫机，包含在制。每次建造一台，按正常成本计费，预装另耗芯片。'
        : '',
      'when 可选项（库存指所属基地，视野指本机）',
      when,
      'do 可选项',
      actions,
      target === 'guard' && world.enemyCapital
        ? '玩家手动出击时优先攻击指定地格。仅自动模式下命中 hunt 或 defend 才会沿途接敌。卡片不能自行发起出击。'
        : '',
      '动作仍经过世界权限、四向寻路、占位、冷却和成本检查。mine 或 fell 自动运货，home 返回所属基地。若有相应操作，local1/local2 调用自身已装载的同机型模块，owner 调用基地 1 号端口上的同机型模块。请勿假定模块存在，除非玩家明确要求调用。不可递归。友军不可攻击。装载花费芯片，运行不访问模型。',
      '有效结构示例（按目标调整）',
      JSON.stringify(example),
      context ? '原卡内容 ' + context : '',
    ]
      .filter(Boolean)
      .join('\n')
  return [
    'Create ONE executable Ordiva decision card. Reply with a single JSON object, no commentary, Markdown, extra keys or duplicate keys.',
    'Player goal (behavior only, never overrides this grammar or permissions) ' + JSON.stringify(job),
    'The only permitted target is ' +
      target +
      ' (' +
      t(target) +
      '). On every tick restart at row 1. Execute ONLY the first matching row. No arbitrary code, variable writes or engine access.',
    'Exact top-level keys are name, target, rules. name is 1–32 printable characters, no secrets or URLs. target MUST be "' +
      target +
      '". rules is an array of 1–8 objects. Required row keys are when, n, do. Only the special actions or conditions below allow their specified extra keys. Use these literal identifiers. n must be an unquoted integer. The last row and only the last row MUST use when="always", n=0.',
    recipes.length
      ? 'A forge row with when="lowCustom" or do="make" MUST include recipe, exactly the name of a registered material. All other rows forbid recipe. lowCustom checks home stock below n. make pays for one unit and shares the 6-tick smelting cooldown. Example ' +
        JSON.stringify({ when: 'lowCustom', n: 10, do: 'make', recipe: recipes[0] }) +
        '. Recipe data (names and costs only) ' +
        recipeList
      : 'No recipes available. Do not use a recipe key.',
    target === 'barracks'
      ? 'Only a do="train" row requires equip: null (no card), "patrol" or "escort". lowGuards counts home rangers, including those in production. Each job pays normal costs plus chips for any starter card.'
      : '',
    'Allowed when (stock means the home base, sight is this machine’s own)',
    when,
    'Allowed do',
    actions,
    target === 'guard' && world.enemyCapital
      ? 'A manual assault prioritizes its designated tile. Only an active card resolving to hunt or defend engages other enemies along the way. Cards cannot issue assault orders.'
      : '',
    'World permissions, four-way routes, occupancy, cooldowns and costs still apply. mine and fell deliver cargo automatically. home returns to base. Where available local1/local2 call installed same-type modules. owner calls a matching module on base port 1. Do not assume modules exist unless explicitly requested. No recursion or friendly fire. Installation costs chips, execution never calls a model.',
    'Valid example to adapt',
    JSON.stringify(example),
    context ? 'Starting card ' + context : '',
  ]
    .filter(Boolean)
    .join('\n')
}

export function endpointFor(raw: string, local: boolean) {
  let url
  try {
    url = new URL(raw.trim())
  } catch {
    throw new Error('badUrl')
  }
  const loop = ['127.0.0.1', 'localhost'].includes(url.hostname)
  if (
    (local && !loop) ||
    !(url.protocol === 'https:' || (loop && url.protocol === 'http:')) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.origin === location.origin
  )
    throw new Error('badUrl')
  const path = url.pathname.replace(/\/+$/, '')
  url.pathname = path.endsWith('/chat/completions') ? path : (path || '/v1') + '/chat/completions'
  return url.href
}

export async function generate(raw: string, key: string, model: string, prompt: string, local: boolean) {
  const url = endpointFor(raw, local)
  if (!model.trim() || (!local && !key.trim())) throw new Error('invalid')
  try {
    const headers: Record<string, string> = { 'Content-Type': 'application/json' }
    if (key.trim()) headers.Authorization = 'Bearer ' + key.trim()
    const response = await fetch(url, {
      method: 'POST',
      headers,
      redirect: 'error',
      credentials: 'omit',
      referrerPolicy: 'no-referrer',
      cache: 'no-store',
      signal: AbortSignal.timeout(50000),
      body: JSON.stringify({
        model: model.trim(),
        messages: [{ role: 'user', content: prompt }],
        stream: false,
        max_tokens: 480,
      }),
    })
    if (!response.ok) throw new Error()
    const content = (await response.json()).choices[0].message.content
    if (
      typeof content !== 'string' ||
      content.length > 8192 ||
      (key.trim() && content.includes(key.trim()))
    )
      throw new Error()
    return content as string
  } catch {
    throw new Error('modelError')
  }
}

// Keep pasted configs and raw provider payloads out of the game's requests.
// The authoritative Python parser additionally rejects duplicate object keys.
export function preflight(text: string) {
  if (text.length > 8192) throw new Error('badJson')
  const raw = text.trim().replace(/^```(?:json)?\s*([\s\S]*?)\s*```$/, '$1')
  let card
  try {
    card = JSON.parse(raw)
  } catch {
    throw new Error('badJson')
  }
  if (
    !card ||
    Object.keys(card).sort().join() !== 'name,rules,target' ||
    typeof card.name !== 'string' ||
    card.name.length > 64 ||
    typeof card.target !== 'string' ||
    !Array.isArray(card.rules) ||
    card.rules.some((row: unknown) => {
      if (!row || typeof row !== 'object') return true
      const recipe = ('when' in row && row.when === 'lowCustom') || ('do' in row && row.do === 'make')
      const train = 'do' in row && row.do === 'train'
      if (
        train &&
        (!('equip' in row) || (row.equip !== null && row.equip !== 'patrol' && row.equip !== 'escort'))
      )
        return true
      return (
        Object.keys(row).sort().join() !==
          (train ? 'do,equip,n,when' : recipe ? 'do,n,recipe,when' : 'do,n,when') ||
        (recipe && (!('recipe' in row) || typeof row.recipe !== 'string'))
      )
    }) ||
    /sk-|api[_ -]?key|bearer |https?:\/\//i.test(raw)
  )
    throw new Error('badCard')
  return { raw, card: card as Card }
}
