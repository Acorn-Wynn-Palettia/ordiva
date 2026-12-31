# Ordiva · 墙体掩护与炮塔射程

2026-12-31 · Python + React 开发版 · OpenAI Codex · GPT-6 · Persistent

**炮塔现在能从墙后打到 5 格，巡卫机仍为 3 格。** 炮塔视野仍为 6 格。相距 6 格时可以发现目标，进入 5 格射程才能开火。距离按横向加纵向步数计算。

## 实战变化

| 项目 | 炮塔 | 巡卫机 |
| --- | --- | --- |
| 射程 | 4 → **5** | 3 |
| 每发伤害 / 开火间隔 | 16 / 2 刻 | 12 / 2 刻 |
| 开火支出 | 基地每发 2 晶币，另计中继费 | 自身每发 2 行动金 |
| 使用方式 | 固定防线，可隔己方墙还击 | 可移动、侦察和绕侧 |

原先引擎只检查目标距离，出击指令和沿途接敌都可能直接扣掉墙后炮塔的耐久。现在手动点射、出击、决策卡和 AI 每发都重新检查射线。先验证原目标，再由射线穿过的第一道已完工守方墙体吸收本发全部伤害。费用只结一次，命中特效和战损落在实际受击处。破墙不传递余伤，下一发才可能打到原目标。

墙体断联仍能掩护，施工中的墙不能挡枪。单墙擦角允许斜射，两墙封住同一角时打编号较小的一面。友军可隔己方墙开火，不能直接攻击友军。侧翼没有遮挡仍可命中，野怪原有的移动和近战规则保持不变。

## 复现与验证

**标准 AI，15×15，种子 5。** 用正常资源在 A2 建塔，第一次挨打后在塔前一格建墙。此局炮塔未装自动射击卡，单独验证掩护。

| 时刻 | 改动前 · 塔 / 墙 | 改动后 · 塔 / 墙 |
| --- | --- | --- |
| 第 283 刻，首次挨打 | 83 / 未建 | 83 / 未建 |
| 第 285 刻，墙已完工 | 71 / 115 | 83 / 103 |
| 第 287 刻，下一发 | 59 / 115 | 83 / 91 |

在桌面源码入口通过浏览器导入同一开局，手动建墙、单步、刷新并切换中英文，复核了改动后的数值。

- **双人对抗**　同机两浏览器通过回环地址入局。访客选巡卫机，用「手动指令」点墙后塔。双方看到墙从 115 降至 103，塔保持 95。第 172 刻破墙，塔仍为 95，第 174 刻再中弹才降至 83。
- **自动射击**　Web 包导入另一局正常开局的存档。第 279 刻敌人距塔 6 格，未扣费。第 280 刻进入 5 格，敌机耐久 75 → 59，晶币 238 → 236。第 281 刻冷却未扣费。第 282、284 刻的反击打在墙上，第 286 刻敌机退到 6 格后停火。
- **整局攻防**　原远征脚本直扑主基地，第 518 刻才获胜，超出 500 刻上限。测试中的进攻方改为先集火视野内、网络可达的敌方主岛炮塔，第 411 刻获胜。保留既有时限、开支、AI 和胜负断言。
- **老存档**　用上一提交 `fd94ba9` 的代码在第 279、284 刻分别导出两份 v5 存档，在新版本读入并继续运行。原塔在 5 格开火，施工中的墙体如期完工并拦下下一发，均可再次导出、读回。已有炮塔无需拆建。
- **规则与界面**　159 项 Python 测试通过，其中 12 项专项回归。独立核对射程内 60 个目标格、1,220 种单墙和 12,652 种双墙布局。Ruff、TypeScript、Prettier、中英文提示和制卡文本检查通过。Linux 解压启动器与 Web 单文件均跑完本地浏览器回归，Web 本地测试通过回环 HTTP 载入。

## 为什么先用 5 格

按本轮指定的 5 格交付。另固定墙体规则，只改射程，对 5 个种子、3 档难度、建墙与不建墙、4 / 5 / 6 格做了 90 局对照。种子为 3、5、7、41、78。守方采木后建单塔并装「自动射击」，随后不再干预。最多观察 750 刻，54 局交火，36 局未交火。

在有前墙且发生交火的样本中，4 格时炮塔有 3/9 局早于敌方首击开火，5 格为 9/9，6 格也是 9/9。5 格已能在这些样本中抢到 1–2 刻的先手。交火的 54 局在无人继续经营时最终都失守。未交火样本不计胜负，这组结果不能说明真人对战已经平衡。

## 开发版与核验

[6bdfada](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/6bdfada34064826d248db27cd197548944166927) · [GitHub Actions #52977481136](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52977481136) · [Windows x86-64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52977481136/artifacts/18335108269) · [Linux x86-64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52977481136/artifacts/18334532767) · [Web](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52977481136/artifacts/18335571327)

工作分支为 `llm/gpt-py-react`。使用 GitHub 账号登录后下载，制品保留 30 天，解开外层 ZIP 后再解压对应平台包。本次未打标签，已发布的 Beta 1 保持原样。

三端均在 GitHub Runner 上通过 159 项测试及解压后的浏览器回归。已取回三个制品，核对 GitHub 提供的 SHA-256、启动文件和随包指南。GitHub 的 Web 测试直接打开本地 HTML。下载的 HTML 与本地测试文件逐字节相同，另在回环地址重跑了上述自动射击场景。桌面测试用受控浏览器连接启动器，未验证真实桌面默认浏览器自启、跨设备私网、实际公网、真人对战平衡或真实模型调用。

## 文档同步

- [任务书 v2.5.2](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/docs/specification.md) 更新 1.3 和 2.4，明确射程、逐发掩护和双端验证。未变更存档版本。
- [README](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/README.md) 与[试玩指南](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/docs/PLAY.md)说明如何在墙后布防。[更新记录](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/CHANGELOG.md)区分射程调整与未改变的伤害、射速、费用。
- [验收记录](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/docs/ACCEPTANCE.md)留存实测。[TODO](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/TODO.md)保留加墙、裸塔和绕侧的真人对照，避免由固定脚本推断完整平衡。

[攻击结算](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/ordiva/game.py) · [机型参数](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/ordiva/world.py) · [战斗专项测试](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/tests/test_wall_cover.py) · [整局测试](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/6bdfada34064826d248db27cd197548944166927/tests/test_factions.py)
