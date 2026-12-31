# Ordiva · 浮岛

在浮岛上给机器装上你设计的决策卡。让采运机把晶币和木材运回基地，冶炼合金、点亮信标，守住从世界边界或巢穴出动的敌人。

**[下载 Ordiva v0.1.0-beta.1](https://github.com/Acorn-Wynn-Palettia/ordiva/releases/tag/llm/gpt-py-react-v0.1.0-beta.1)** · [Beta 1 玩法](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/dcc6ae4a944cad2ad9a3ef0cb5b3b9d7f7b371ea/docs/PLAY.md) · [开发版玩法](docs/PLAY.md) · [构建](docs/BUILD.md) · [实测范围](docs/ACCEPTANCE.md)

**Beta 1 预发行版**包括跨岛镜头、AI 势力、桌面协作和双人对抗。

**当前开发版**提供多跳信标网络、计时生产、兵营、殖民机与运输机、批量装卡和三档经营型 AI。从 [GitHub Actions 开发构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/workflows/ci.yml?query=branch%3Allm%2Fgpt-py-react) 选择通过检查的提交，登录后下载平台制品。升级前先导出备份。当前开发版能读取本分支 v1–v3 存档，旧版不能读回 v4。

![Ordiva 中文实机画面，晨光岛的第一节教学](docs/images/first-light.jpg)

## 第一次玩

完整解压，在 Windows 打开 `Ordiva.exe`，Linux 运行 `./Ordiva`，Web 版用支持本地存储和 WebAssembly 的现代浏览器打开 `Ordiva.html`。桌面版会在默认浏览器打开本地游戏。无需账号、API Key 或外部模型。

1. 点击**开始运行**。黄色采晶机实际运回的晶币才会进入基地库存。
2. 放一台绿色伐木机，给它留出返回基地的通道。接着建炮塔和熔炉。
3. 备好 95 晶币、4 木材、3 合金，建信标。建成后倒计时开始，守住三波即可通关。材料实验室仍可单独使用。
4. 点击机器查看行动金与卡片。把「均衡采运」装到基地 1 号端口，给采运机装上「请示基地」，即可让多台机器共享同一个规则入口。

**跨岛开局**　晨光岛为 15×15。其他模式可选 15、31、63、127 格边长。每跳管理半径固定为八格。31×31 及以上的邻岛旗标超出范围，只能经营主岛，无法完成拓荒或对抗的胜利目标。部分 15 格对抗图也只有一方能攻到对面。想跨岛可在新建界面选 15×15，拓荒、自由建造用种子 3，对抗用已验证双方都能进攻的种子 5。

**跨岛观察**　九岛世界中拖动画面即可跨岛。拉远时围绕画面中心显示 1–4 岛，可直接点选邻岛的地格和单位。放大只看一岛，缩放不会把镜头拉回主基地。

**建设与补给**　点「管理网络」查看基地和信标连接。只有联网才能管理、运行卡片和补给，断线时生产和维修暂停。基地造建筑、采运机和殖民机，兵营造巡卫机，熔炉造运输机。给殖民机装货并接通信号，派它去旗标建立基地。新库存来自船上余货，后续可用运输机补给。

![两个信标把 B2 基地接到炮塔工地，界面同时显示两跳线路、每发费用和剩余工期](docs/images/management.jpg)

**批量装卡**　按住 Shift 点选或点「多选」，按机型选择决策卡。只给匹配且可操作的单位装卡，逐个扣所属基地的芯片。可在设置中绑定 Shift 加数字键。材料实验室可为熔炉制作自动补货卡。

**基地对抗**　新建「对抗 AI 势力」后选简单、标准或困难。桌面版另有「双人对抗」。A2 和 C2 分别经营、争夺中岛和矿点。巡卫机可沿管理网络进攻，摧毁对方主基地即获胜。

**联机与存档**　桌面版可在可信局域网或自备的公网 HTTPS 地址邀请一名玩家。双人对抗为敌对，其他非教学世界为协作，也能合作对抗 AI。房主管理时钟和存档。请先看[地址与证书设置](docs/PLAY.md#邀请另一名玩家)，只对外开放访客端口。四个槽位支持 JSON 备份。双人对抗存档仅限桌面版，其余模式可在同分支桌面与 Web 间迁移。独立 HTML 仅单人。

## 在源码目录运行

使用 Python 3.12、Node.js 24 和 npm。

```sh
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python launcher.py
```

桌面程序使用 Python 标准库和 SQLite。网页版本把同一套 Python 规则打包到浏览器 Worker。界面使用 React、TypeScript 与 Canvas。每次成功操作自动保存。

## 开发入口

- [交付报告归档](docs/reports/) · [管理网络、殖民与经营对抗](docs/reports/2026-12-31-network-and-colonies.md) · [Beta 1 与四项玩法复审](docs/reports/2026-12-31-beta-and-colonies.md) · [动态视图、联机与阵营对抗](docs/reports/2026-12-30-islands-and-conflict.md) · [跨岛建设、生产与协作](docs/reports/Ordiva-2026-12-30-d838c25.md)
- [项目任务书](docs/specification.md) · [Agent 工作规范](AGENTS.md)
- [更新记录](CHANGELOG.md) · [待办和验收缺口](TODO.md)
- [GitHub Actions](.github/workflows/ci.yml) · [许可证](LICENSE)

## English

**Ordiva** is an automation and defense game. Build a supply chain, combine visible decision cards and zoom out to manage up to four islands at once. Defend the beacon or take on a rival colony. Desktop hosts can invite one guest for co-op or PvP on a trusted LAN or via their own reachable HTTPS endpoint. The standalone HTML edition supports solo play, including the AI rival. No model service is needed. Extract the playtest, start the launcher or open the portable HTML, then press **Begin**. See the [English quick start](docs/PLAY.md#english-quick-start).

The development build adds linked beacons, timed construction, cargo-funded colonies, batch card shortcuts and three AI difficulties. For an inter-island game, select 15×15 and seed 3 for Frontier or Free build, or seed 5 for combat. With the fixed eight-tile range, larger rooms support home-island play only. Export your saves before upgrading. Older builds cannot read v4 saves.
