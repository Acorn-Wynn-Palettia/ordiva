# Ordiva · 浮岛

在浮岛上给机器装上你设计的决策卡。让采运机把晶币和木材运回基地，冶炼合金、点亮信标，守住从世界边界或巢穴出动的敌人。

**[下载 Ordiva v0.1.1-alpha.1](https://github.com/Acorn-Wynn-Palettia/ordiva/releases/tag/llm/gpt-py-react-v0.1.1-alpha.1)** · [玩法指南](docs/PLAY.md) · [构建](docs/BUILD.md) · [实测范围](docs/ACCEPTANCE.md)

**v0.1.1-alpha.1 预发行版**提供 Windows、Linux 和 Web 包。拓荒群岛作为第二教程，带你跨房间铺设信标、用殖民机建基地、让兵营自动补员并配置运输线路。墙体能拦截敌方射击，炮塔在墙后仍可向 5 格内的敌人开火。按 **K** 管理快捷键。

**升级前请先导出备份。** 本版能读取本分支 v1–v4 存档并写入 v5，旧版无法读回。可查看 [上一预发行版 v0.1.0-beta.1](https://github.com/Acorn-Wynn-Palettia/ordiva/releases/tag/llm/gpt-py-react-v0.1.0-beta.1) 和 [GitHub Actions 开发构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/workflows/ci.yml?query=branch%3Allm%2Fgpt-py-react)。

![Ordiva 中文实机画面，晨光岛的第一节教学](docs/images/first-light.jpg)

## 第一次玩

完整解压，在 Windows 打开 `Ordiva.exe`，Linux 运行 `./Ordiva`，Web 版用支持本地存储和 WebAssembly 的现代浏览器打开 `Ordiva.html`。桌面版会在默认浏览器打开本地游戏。无需账号、API Key 或外部模型。

1. 点击**开始运行**。黄色采晶机实际运回的晶币才会进入基地库存。
2. 放一台绿色伐木机，给它留出返回基地的通道。接着建炮塔和熔炉。
3. 备好 95 晶币、4 木材、3 合金，建信标。建成后倒计时开始，守住三波即可通关。材料实验室仍可单独使用。
4. 点击机器查看行动金与卡片。把「均衡采运」装到基地 1 号端口，给采运机装上「请示基地」，即可让多台机器共享同一个规则入口。

**第二教程 · 拓荒群岛**　晨光岛是单岛入门，使用 1–6 建造。胜利后点「下一课」，或直接在「世界与存档」新建拓荒群岛。九岛世界的建造键为 1–9，边长可选 15、31、63、127 格。想先练习短途运输，可选 15×15、种子 3。五项引导可以跳过，获胜仍需守住主基地和主岛信标、拥有分基地并清除四波敌人。

**跨岛观察**　九岛世界中拖动画面即可跨岛。拉远时围绕画面中心显示 1–4 岛，可直接点选邻岛的地格和单位。放大只看一岛，缩放不会把镜头拉回主基地。

**跨界中继**　点「管理网络」查看基地和信标连线。每跳最多八步。只要己方能看见、接得上且能付费，信标就能建到无主或敌方房间。完工后可以继续向前接力。信标不会占岛，普通建筑仍需本岛控制权。把装好货的殖民机派往联网的旗标才能建立基地。

**自动生产与补给**　给兵营装上「巡卫补员」，缺员时它会自动下单。让熔炉造一台运输机，选「配置自动物流 → 新建运输线路」，设置两座基地、物资、每趟上限和来源保留量，保存并装卡。缺货或满库时机器会等候，恢复后继续。两类卡都无需持续调用模型，执行时仍需接入基地管理网络。

![运输机卡片编辑器，设置从 B2 到 C2，每趟最多运 3 木材，B2 保留 12](docs/images/logistics.jpg)

**批量装卡**　按住 Shift 点选或点「多选」，按机型选择决策卡。只给匹配且可操作的单位装卡，逐个扣所属基地的芯片。在顶栏「快捷键」里可调整建造、实体操作和 Shift 加数字装卡。材料实验室可为熔炉制作自动补货卡。

**基地对抗**　新建「对抗 AI 势力」后选简单、标准或困难。桌面版另有「双人对抗」。A2 和 C2 分别经营、争夺中岛和矿点。巡卫机可沿管理网络进攻，摧毁对方主基地即获胜。炮塔射程 5 格，巡卫机 3 格。把墙建在炮塔迎敌的一面，能挡住正面来火，己方仍可隔墙还击。

**联机与存档**　桌面版可在可信局域网或自备的公网 HTTPS 地址邀请一名玩家。双人对抗为敌对，拓荒群岛、自由建造和对抗 AI 支持协作。晨光岛仅单人。房主管理时钟和存档。请先看[地址与证书设置](docs/PLAY.md#邀请另一名玩家)，只对外开放访客端口。四个槽位支持 JSON 备份。双人对抗存档仅限桌面版，其余模式可在同分支桌面与 Web 间迁移。独立 HTML 仅单人。

## 在源码目录运行

使用 Python 3.12、Node.js 24 和 npm。

```sh
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python launcher.py
```

桌面程序使用 Python 标准库和 SQLite。网页版本把同一套 Python 规则打包到浏览器 Worker。界面使用 React、TypeScript 与 Canvas。每次成功操作自动保存。

## 开发入口

- [交付报告归档](docs/reports/) · [v0.1.1-alpha.1 发布报告](docs/reports/2026-12-31-v0.1.1-alpha.1.md) · [墙体掩护与炮塔射程](docs/reports/2026-12-31-wall-cover-and-tower-range.md) · [跨界中继、自动化与双教程](docs/reports/2026-12-31-relays-and-automation.md) · [管理网络、殖民与经营对抗](docs/reports/2026-12-31-network-and-colonies.md) · [Beta 1 与四项玩法复审](docs/reports/2026-12-31-beta-and-colonies.md) · [动态视图、联机与阵营对抗](docs/reports/2026-12-30-islands-and-conflict.md) · [跨岛建设、生产与协作](docs/reports/Ordiva-2026-12-30-d838c25.md)
- [项目任务书](docs/specification.md) · [Agent 工作规范](AGENTS.md)
- [更新记录](CHANGELOG.md) · [待办和验收缺口](TODO.md)
- [GitHub Actions](.github/workflows/ci.yml) · [许可证](LICENSE)

## English

**Ordiva** is an automation and defense game. Build a supply chain, combine visible decision cards and zoom out to manage up to four islands at once. Defend the beacon or take on a rival colony. Desktop hosts can invite one guest for co-op or PvP on a trusted LAN or via their own reachable HTTPS endpoint. The standalone HTML edition supports solo play, including the AI rival. No model service is needed. Extract the playtest, start the launcher or open the portable HTML, then press **Begin**. See the [English quick start](docs/PLAY.md#english-quick-start).

Version 0.1.1-alpha.1 adds a second, optional guide in Frontier. Try 15×15 and seed 3 for a short supply route. Extend the network across borders with paid beacons, settle an island with a colony ship, train replacement rangers at the barracks and set up a freight route. Sentries fire up to 5 tiles and rangers up to 3. Build a wall in front of a sentry to intercept incoming fire while it shoots back. Press **K** to configure build, action and card keys. Export saves before upgrading. This build reads v1–v4 backups and writes v5. Older builds cannot open v5.
