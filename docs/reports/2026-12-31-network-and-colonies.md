# Ordiva 交付报告 · 管理网络、殖民与经营对抗

2026-12-31 · Python + React · `llm/gpt-py-react` · OpenAI Codex · GPT-6 · Persistent

## 从这里开始

**要体验完整跨岛玩法，请选 15×15。** 拓荒和自由建造可用种子 **3**，对抗可用种子 **5**。新建页提供一键切换，原来的尺寸和种子不会自动改变。建议先导出已有存档。开发版可升级本分支 v1–v3 存档，旧版本不能读取升级后的 v4。

**[开发提交 48a480b](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/48a480ba121e36a0adf9909776988785d98dbeb0)** · [三端构建和测试](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628) · [完整代码差异](https://github.com/Acorn-Wynn-Palettia/ordiva/compare/9f6a99040096e023fd1bf65d35c1471e649e0c4a...48a480ba121e36a0adf9909776988785d98dbeb0)

这是工作分支的开发制品，未创建新标签或 Release，已发布的 Beta 1 保持不变。下载需要登录 GitHub。平台制品保留 30 天，预计至 2027-01-30。先解开 GitHub 外层 ZIP，再完整解压里面的平台包。

| 下载 | 平台包 | 启动入口 | 解压后教程实测 |
| --- | --- | --- | --- |
| [Windows x64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/artifacts/18316726927) | `Ordiva-windows-x86_64.zip` | `Ordiva.exe` | [通过，第 211 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/job/163880127089) |
| [Linux x86-64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/artifacts/18317156307) | `Ordiva-linux-x86_64.tar.gz` | `./Ordiva` | [通过，第 221 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/job/163880126690) |
| [Web 单文件](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/artifacts/18316014933) | `Ordiva-web.zip` | `Ordiva.html` | [通过，第 219 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52932989628/job/163880126985) |

三个外层 ZIP 均已下载，并与 GitHub 记录的 SHA-256 核对。另查验了内层平台包的入口、启动说明和本次玩法指南。以下为解开外层 ZIP 后各平台包的 SHA-256。

```text
5f9a1c161cb2e439d23bb4bf76cdf7aff3b196e445f0c06d00d0c583138a4193  Ordiva-windows-x86_64.zip
4ed7e827f2a88dd69f47292b629d404a8662414d6a4f28e8009e8fa473c26fe0  Ordiva-linux-x86_64.tar.gz
3ee3b5fc594d2452748740ca63b14457efa3856849b9dad42bde6ec4c198c8db  Ordiva-web.zip
```

**固定半径的影响**　按本轮确认，每段信号覆盖固定八格，玩家和 AI 同样受限。建筑须落在己方控制的房间，殖民机和旗位都要联网。31 格及以上，最近的邻岛旗位也在边界信标的覆盖范围外。这些尺寸可以建设、守岛和测试调度，当前无法完成拓荒的第二基地目标或对抗的攻占目标。15 格也受旗位和地形影响，种子 0–499 中有 19 张拓荒图即使把信标放到主岛任一可用格，也接不到任何邻岛旗标。其余地图仍须考虑实际路线和经济条件。本轮没有让信号随地图放大，也没有增加移动中继或无主岛的建设特权。

**对抗图还要看进攻方向。** 对 500 个 15 格对抗种子做距离检查，即使忽略路径阻挡、费用和对手争夺，仍有 143 个只有 C2 能让巡卫机接近到足以攻击对方主基地的位置，91 个只有 A2 可以。其余 266 个仅满足双方进攻的必要距离条件。新建页会提示风险。推荐种子 5 用两局按游戏规则扣费的指令验证，另一方静止时，A2、C2 分别在第 229、218 刻攻下对方主基地。[检查方法和数据](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/ACCEPTANCE.md)

## 玩家能做什么

| 阶段 | 实际规则与操作 | 验证 |
| --- | --- | --- |
| P0 弹窗 | 在文本框内按住拖出、取消手势、窗口失焦都保留草稿。同一指针在遮罩上短点、Esc 和关闭按钮仍可正常关闭。 | Chromium 实际操作单行和多行文本框，保留草稿与正常关闭均通过。 |
| P1 管理 | 打开「管理网络」可见基地、信标和实际中继线。看见目标不授予操作权。手动、决策卡、移动、补给和施工都校验管理连接。线路中断时优先换用备用路径，无路时暂停。 | 拆去上游信标，再过 16 刻并重载，炮塔仍剩 5 刻。重建后恢复完工。[查看两跳线路实机图](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/images/management.jpg) |
| P1 生产与维修 | 基地建造建筑、采运机和殖民机。兵营造巡卫机，熔炉造运输机。开工预付并占格，完工前不能使用。失联后停工，生产者被毁时失去未交付的订单。维修不要求控制所在房间，每基地同时一个目标，六刻最多恢复 24 点。 | 实测失联复工、备用路径、生产者损失、工地受损、维修限额、跨房维修及存档续作。 |
| P1 殖民与运输 | 只有殖民机能建基地。殖民机与运输机均限 384 载重，可用 ½、⅓ 等预设按库存部分装载。友方移动单位占住旗位时可让位。殖民机付费后用八刻转成基地，余货就是新库存。 | 拓荒种子 3 第 108 刻开拓 C2，余 83 晶币和实际运入的 4 枚芯片，最终守住两座基地并击毁四波 14 台敌机。另测无芯片抵达和满仓装卸。 |
| P2 地图和操作 | 晨光岛固定 15 格，正式局可选 15、31、63、127 格。用 Shift 点选或「多选」混选，按机型批量装卡。可绑定 Shift 加数字键。快捷键按机型和卡片标识匹配，独立于分类工具栏的顺序。 | 两台采运机和一座基地混选，按兼容机型收费并反馈跳过原因。重载后快捷键继续生效，重复装同卡不扣费。另测窄屏、中文切换和大图镜头。 |
| P2 野怪与教学 | 保留教程全图观察。边境敌人先在**整个世界外一格**排队，三刻后穿过真实外沿。房间接缝不出怪。世界内部仅有明确巢穴可出怪，巢穴和出怪格都必须在视野及管理范围外。教程暂时移除创建自定义资源这一步，材料实验室、配方和自动生产仍可用。 | 四档世界的外沿、内部接缝、入口受阻后改道、巢穴遮蔽、读档和清场条件通过。正常通关、七次主动跳过和独立配方生产均通过。 |
| P3 经营对手 | 简单档只派一台巡卫机主动出击，标准档可协防、集结与护航，困难档还会分兵侧翼、补给前哨、撤回伤员并依照侦察记忆重选目标。三档用相同的资源、工期、视野、网络和指令。 | 困难档种子 0 读档后经营两翼，种子 3 实测运货、伏击与返程。标准档既可攻破玩家基地，玩家也能通过实际采运、建设和反攻取得胜利。 |

## 为什么这样结算

- **传输按实际流量与中继数计费。** 晶币、木材、合金、芯片分别按 1、8、44、32 折算。每次加收 `向上取整(折算值 × 中继数 / 20)` 晶币，直连为零。两跳给机器送 40 行动金，实际支出 44。账户只剩 11 时最多送 10。固定设施按本岛线路结算，邻岛的重叠覆盖不会抵扣这笔费用。实物运送由机器支付移动成本。
- **新基地必须带足启动资金。** 建立时消耗实载 45 晶币、6 木材、2 合金，另须留出 68 晶币造第一台采运机。⅓ 均衡配载满舱为 128 晶币、12 木材、4 合金、4 芯片，到达后扣除建造费。若没带芯片，新基地的芯片库存就是零，运输机可以后续补给。
- **难度改变决策频率、情报时效和协同。** 简单、标准、困难分别每 8、4、2 刻调度。种子 5 的无防守对局中，同时主动出击的巡卫机峰值为 1、3、4 台。另用三个种子各跑三种难度，玩家只付费建两台采运机和三座炮塔。修复了信标处在敌塔射程外却引发全军救援的问题。种子 78 标准档此前到第 850 刻仍无击毁，复测第 446 刻攻下主基地。困难档会分兵，未必最快攻下同一个目标。样本不能证明真人对局平衡。

## 验证与边界

- **本地与 GitHub**　云端 Linux 本地 118 项规则与接口测试、Ruff、Prettier、TypeScript 和打包检查通过。GitHub 三端各通过相同的 118 项测试，并通过 Chromium 从解压后的成品游玩。桌面版还验证启动器重启、HTTPS 访客、两浏览器协作、双方独立扣费、攻占胜负和关房撤销。联机测试使用同机回环。
- **Web 入口**　云端浏览器策略禁止直接打开本地文件，本地使用静态 HTTP 服务测试解压后的单文件版。GitHub Runner 已直接从文件 URL 通过教程、重新加载、批量装卡、跨岛开拓、备份恢复和 AI 对抗。
- **下载包复验**　另在云端解压 GitHub Linux 成品，使用含中文和空格的临时目录，分别放入五种模式的旧版 SQLite 测试存档并通过桌面入口导入对应 JSON。两种升级路径导出的世界完全一致，重启后仍匹配。四种非双人对抗模式各多跑 40 刻，双人对抗未接入第二位玩家时保持暂停。
- **127×127**　拓荒种子 3，三台采运机和一座炮塔。第 155–1060 刻共 906 个样本，单刻中位 1.54 ms，P95 为 5.78 ms。40 次四刻请求含内存存档与 JSON 编解码，P95 为 37.82 ms。第 1220 刻导出 59,585 字节并恢复。这些耗时不含磁盘、网络和画面绘制。用围墙封死基地附近通路的复现中，单刻峰值从约 2,495 ms 降到 2.7 ms。另用 2,400 组路径与独立广度优先搜索对照。可用 [size_probe](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/scripts/size_probe.py) 复测四档经营场景。
- **迁移和续局**　五种模式的 v3 存档库和备份分别升级，对照库存、在制芯片与基地编号，继续 40 刻后再导出和恢复。新版本三个大图的困难 AI 及 15 格三档 AI 均从第 200 刻恢复，推进到第 300 刻，世界状态与连续运行一致。另用 10 个种子和 3 档难度在不同工期、运货和殖民途中做 678 次续局对照，全部吻合。
- **未验证**　跨设备局域网、真实跨公网可达性和弱网体验，实体触屏、默认浏览器自动弹出、低配设备长时满编帧率和真人多线对抗。本轮没有调用真实 LLM。困难 AI 使用有限情报与一条补给线，仍可能受拥堵、断联和不可达目标限制。

## 分阶段提交

[弹窗手势](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/3624211b3d8555035f3696dc85c2ad0686c20ff2) · [网络结算](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/5ccebd2cadc68a7d505504dd2100452533089764) · [生产与货运](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/c62d652e860664e05934c3a8e28de5fdfc8258fe) · [管理界面](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/d09014dc520ee57e5520c94e62f0c2cab68397a9) · [地图和存储](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/bc84d21d177eec92953f2bcc3fd41ded7e00cc3f) · [批量装卡](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/231bbd8d9ccc401b4c3518310514b695558ab2d2) · [七步教程](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/7cce4a5bd0ee5e07820385905b7c6cd208b3cf68) · [世界外沿](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/8b6d32b1b0807ebddc2f8b2d0758dbc956d944a1) · [难度和记忆](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/ba0d1e4292eca0117732111a49ce81d7efb42aa6) · [AI 经营](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/35370da5604e0f387ceab4f57088aca047fc0ea8) · [寻路优化](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/6dacde2f55a6250d25c9bcb0d0e27ea79f00136e) · [重叠网络计费](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/b0b18ecd3272ac13f7355898211f8990209b5af1) · [支援与出击](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/eb8a98b0ce09a109b97f5a907945685a3e66af0f) · [双向开局](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/48a480ba121e36a0adf9909776988785d98dbeb0)

## 维护与审查入口

- [任务书 v2.4.0](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/specification.md) 记录生效的权限、结算、生产、存档和难度规则，更新修改者、模型、章节版本及修订记录。
- [README](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/README.md) 区分开发版与已发布 Beta 1，添加开局建议、操作入口与实机图。[玩法指南](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/PLAY.md) 补充付费、配载和跨岛步骤。
- [CHANGELOG](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/CHANGELOG.md) 标明新旧规则和升级方向。[TODO](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/TODO.md) 保留固定信号、设备、人机与跨网络验证缺口。[验收记录](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/ACCEPTANCE.md) 和 [构建说明](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/48a480ba121e36a0adf9909776988785d98dbeb0/docs/BUILD.md) 给出对照数据和复测方法。
