# Ordiva 交付报告 · 跨界中继、自动造兵与物流、双教程

2026-12-31 · Python + React · `llm/gpt-py-react` · OpenAI Codex · GPT-6 · Persistent

**先导出已有存档。** 本开发版可读取本分支 v1–v4 存档，写入 v5，旧版无法读回 v5。要直接试新玩法，选「世界与存档 → 拓荒群岛」，建议先用 15×15、种子 3。按 **K** 可以查看并调整建造、操作和装卡键。

## 下载开发版

[本轮玩法提交 611549f](https://github.com/Acorn-Wynn-Palettia/ordiva/commit/611549fc5691b8dddee9e4fa9a23b719c0b55dd0) · [完整差异](https://github.com/Acorn-Wynn-Palettia/ordiva/compare/1e22ba50ce744dd647f918815fad1c1aa701d3c1...611549fc5691b8dddee9e4fa9a23b719c0b55dd0) · [GitHub Actions](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553) · [中英玩法指南](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/PLAY.md)

本次为工作分支构建，未打标签或改动现有 Beta 1。下载与校验值对应上方的玩法提交。归档报告的后续提交只改文档。下载需登录 GitHub。开发制品保留 30 天，预计至 2027-01-30。先解开 GitHub 外层 ZIP，再完整解压里面的平台包。桌面版须保留同目录的 `_internal`。

| 下载 | 解压后启动 | 从解压包实测晨光岛 |
| --- | --- | --- |
| [Windows x64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/artifacts/18333606166) | `Ordiva.exe` | [通过 · 第 213 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/job/164014651504) |
| [Linux x86-64](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/artifacts/18333441280) | `./Ordiva` | [通过 · 第 209 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/job/164014651313) |
| [Web 单文件](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/artifacts/18332014369) | `Ordiva.html` | [通过 · 第 207 刻](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52973399553/job/164014650902) |

云端命令行下载被拒后，已通过 GitHub 连接器下载三个外层 ZIP，SHA-256 均匹配 GitHub 记录。已核对内层的启动文件、启动说明和本轮玩法指南，Windows 指南仅换行格式有差异。以下为内层平台包的 SHA-256。

```text
93bb0112f08361b2bf1e25b5bee497c28f2b6f49a387b68ff8f32c113edf8b2e Ordiva-windows-x86_64.zip
320e843908d99dea91def90cae3f803c82a0f74c3e921218c701cfc0ec86b360 Ordiva-linux-x86_64.tar.gz
8946c37be1d8b9311aa633b18d4720fee3e1356c423da6fde4d08d989d51fd77 Ordiva-web.zip
```

## 五项玩法与操作调整

| 范围 | 实际改动 | 保留的规则 |
| --- | --- | --- |
| 信标 | 信标能跨到无主和敌方房间。放置预览显示出资基地与费用。完工后可再接下一跳。AI 也按同一套规则付费接力。 | 只有信标免房间控制权检查。每跳最多八步，必须看得见、接得上、地块可用且能支付。建造耗时四刻。信标不占岛，普通建筑仍需房间控制权。 |
| 兵营 | 选中兵营，打开「配置自动造兵」，将「巡卫补员」装到 0 号端口。预设维持所属基地至少一台巡卫机，在制订单计数。编辑副本可调整目标及新机预装卡。 | 手动和自动共用同一条生产线，三步内选址。每台 98 晶币、2 木材、5 刻，另计中继损耗。预装巡卫卡另需 2 芯片。缺料、忙碌或无空位时等待。 |
| 运输机 | 在「配置自动物流 → 新建运输线路」选择两座己方基地、晶币／木材／合金／芯片、每趟上限和来源保留量，保存后装卡。真实装货、移动、部分卸货、空返、重试。 | 载重 384，距己方基地三步内装卸。保留量限制取货，补行动金另付。缺货、满仓、堵路、断链或端点失守时保留已有货物。熔炉只负责制造，只有殖民机能建基地。 |
| 建造与按键 | 按运输、战斗、生产、特殊分组。晨光岛默认 1–6，九岛世界 1–9。顶栏、设置、卡库和多选均有入口。改建造键和操作键时，遇到冲突就交换两键，恢复默认值只影响当前页。 | 建造键按模式独立保存，操作键跨局共用，保留 Shift 加数字绑定与原自建卡签名。偏好存于浏览器，不随存档传给其他玩家。 |
| 教程 | 晨光岛保留七步、三波，新局不展示兵营和巡卫机。通关可选「下一课」，预选空槽。拓荒群岛可直接进入。五项可选引导涉及采运收入、信标接力、殖民建站、兵营下单和自动交货。 | 引导能收起、跳过或提前达成，不发奖励。完整保留九岛经济、视野、联机和胜利条件。清除四波后仍须保有主基地、至少一座分基地和主岛信标。 |

**两种自动化都运行已安装的决策卡，无需持续调用模型。** 兵营卡本身只在装载时消耗芯片，每台新机及其预装卡分别结算。运输卡在登记、装载和运行时检查两座基地的权属，不能借其他实体的卡获得额外能力。

[晨光岛实机建造栏](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/images/first-light.jpg) · [物流配置示例](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/images/logistics.jpg)

### 为什么这样处理

- 跨界信标由实际覆盖该格、经过信标最少的己方线路出资，建成后归原基地管理。这样无需预先占岛，也不会借用敌方库存或让普通设施越权。选址尽量留出旗标和装卸通道。
- 原有熔炉卡已具备可视规则、0 号端口执行和按条件重试。兵营和运输机沿用相同机制，分别复用付费生产和实物装卸。兵营自动选址在同价候选中优先选择能走回基地的格子，减少新机落在封闭地块的情况。
- 玩家可以先保卫分基地，再学习自动补员和物流。引导结束后，目标栏继续显示波次、基地数和主岛信标状态。跨界信标、尚在施工的主岛信标都不计入最后一项。

## 实测与发现

[首次构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52971747241)中，Web 通过，Linux 与 Windows 在速进暂停后立即重载时分别看到 145 对 144、147 对 146。这与速进时最后一次请求仍在处理、界面提前读取了时钟相符。复测改为用暂停状态下的单步按钮逐刻确认，重载前另检查 3 木材及 24/384 载重。仍严格要求读档刻数完全相同、目标库存只增加 3。

[第二次构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/runs/52972654973)的 Windows 和 Linux 通过，Web 在第 163 刻检查时尚未入库。按相同开局逐刻回放，运输机恰好在第 163 刻抵达，第 164 刻才卸货。最终脚本从开局起逐刻核对，要求第 163 刻 C2 仍有 6 木材，第 164 刻才变为 9 并完成引导。两次调整只改验收脚本，没有改动游戏速度、存档或交货规则。

- **147 项自动测试通过**，比基线增加 29 项。Ruff、TypeScript、Prettier 与 Git 差异检查通过。另用修改前存下的五种模式 v4 存档库和单槽备份验证升级，核对房间、实体和时钟后继续运行。
- **用户入口。** 本地 Linux 解压包与经回环 HTTP 加载的独立 HTML 都通过了七步入门、跳过、下一课、殖民、兵营卡生产、货运中途重载和跨界信标测试。C2 木材由 6 增至 9。A2 的信标由 B2 出资，基地数仍为 2。云端受管 Chromium 禁止直接访问文件 URL，独立 HTML 的文件入口由 GitHub Actions 实测。三个作业均通过 147 项规则和持久化测试、实机教程及自动交货。Windows 和 Linux 解压包另测本机 HTTPS 访客加入、协作、对抗及撤销。
- **编辑兵营卡。** 在桌面源码界面将补员目标从 1 改为 2，并将巡卫机预装卡设为空。世界地图确认两台巡卫机完成生产、各有 48 行动金。基地只为安装兵营卡消耗 2 枚芯片。
- **缺货等待与熔炉独立性。** 在实际界面把 B2 木材保留量设为 54、单趟上限设为 3，当时只有 46。运输机按规则等货。拆掉制造它的熔炉后，伐木机继续入库，运输机自动恢复运行，C2 从 6 木材增到第 173 刻的 9、第 197 刻的 12。全程未重装卡片。
- **拓荒实战。** 拓荒种子 3 有一局在防守中失去分基地，另一局保住两座基地但失去主岛信标。这两局都未提前获胜。提前给 C2 布防、用卡每趟最多运 60 晶币且 B2 留 120 的一局，第 613 刻清除 14 台敌机后获胜，继续进入余晖。各局布防位置、时间也有差异，不能据此推断某种货物必胜。
- **断链与复建。** [整局回归](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/tests/test_frontier.py)从普通开局开始，完成自动下单和交货，主动拆掉主岛信标。四波清场后第 700 刻付费重建，前三刻仍在施工，第 704 刻完工才判胜。浏览器另一次实测在第 239 刻拆除，目标栏显示主岛信标 0/1。四波清场后在原址重建，完工后第 653 刻结算并可继续建设。
- **快捷键。** 在独立浏览器会话复现旧版自建卡签名和预设绑定。改建造键、重置、刷新后原装卡配置逐字节相同，Shift+7 安装正确卡片并扣 2 枚芯片。Linux 默认启动器重启保留三类改键，端口被占用时使用临时端口。中文物流表单在 340、390、640、800、1024 像素视口均未横向溢出。

### 跨界路线实测

运行 [`python -m scripts.relay_probe --duels 500`](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/scripts/relay_probe.py)。以下为自由建造种子 3，按正常开局采运、冶炼、付费建信标和开拓 C2，运输机每趟最多送 3 木材，来源保留 10。观察结束刻不代表首趟耗时。

| 房间边长 | 开拓前信标数 | 观察结束刻 | C2 木材 |
| ---: | ---: | ---: | ---: |
| 15 | 1 | 224 | 6 → 15 |
| 31 | 3 | 346 | 6 → 12 |
| 63 | 8 | 651 | 6 → 12 |
| 127 | 16 | 1289 | 6 → 12 |

另取 15 格对抗种子 0–499，分别由 A2 和 C2 正常付费经营，用兵营卡造出巡卫机后，由脚本调用玩家出击指令。1,000 局均攻下未操作的对方主基地，最晚第 334 刻。结果说明样本内有双向进攻路径，不能推断真人胜率或所有随机地图均可通关。

## 文档和未验项

- [任务书](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/specification.md) 升至 v2.5.0。依据实际引擎与存档更新跨界权限、卡片字段、快捷键、双教程和迁移规范，同步修订署名与附录。
- 根据本轮最后一项交付要求，[AGENTS.md](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/llm/gpt-py-react/AGENTS.md) 和[任务书 v2.5.1 第 2.5 节](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/llm/gpt-py-react/docs/specification.md) 区分推送失败和单个平台的构建失败。开发版可先交付同一提交中通过的制品，列出失败项。推送持续失败时保留本地提交。此调整不改变正式发布条件。
- [README](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/README.md) 和 [玩法指南](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/PLAY.md) 更新实际入口、默认按键、配置实例及备份说明，替换旧版限制与实机图。归档时在 README 补上本报告入口，注明运行卡片仍需基地管理网络。[CHANGELOG](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/CHANGELOG.md) 单列本轮开发变化，保留旧版记录。
- [TODO](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/TODO.md) 依据跨界实测关闭原覆盖缺口，保留多机拥堵、长线成本、真人对战与首次上手验证。[构建说明](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/BUILD.md) 和 [验收记录](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/611549fc5691b8dddee9e4fa9a23b719c0b55dd0/docs/ACCEPTANCE.md) 增加复现命令、测试边界与历史版本区分。
- 尚未验证真实触屏、不同键盘布局、Windows 人工双击、桌面默认浏览器自启、跨设备局域网或公网、真实外部模型服务。联机只测同机回环。切换浏览器、网页文件位置或本机端口后可能暂时看不到原按键配置。构建包未签名。
