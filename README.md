# Ordiva · 浮岛

在一座会自行运转的浮岛上，给机器装上你设计的决策卡。让采运机把晶币和木材运回基地，把木材炼成合金，最后点亮信标，守住从岛边登陆的袭击者。

**[下载 Ordiva v0.1.0-beta.1](https://github.com/Acorn-Wynn-Palettia/ordiva/releases/tag/llm/gpt-py-react-v0.1.0-beta.1)** · [Beta 1 玩法](https://github.com/Acorn-Wynn-Palettia/ordiva/blob/dcc6ae4a944cad2ad9a3ef0cb5b3b9d7f7b371ea/docs/PLAY.md) · [开发版玩法](docs/PLAY.md) · [构建](docs/BUILD.md) · [实测范围](docs/ACCEPTANCE.md)

**Beta 1 预发行版**包括跨岛镜头、AI 势力、桌面协作和双人对抗。

**当前开发版**另有信标中继、分岛制芯片、会换卡和改选前哨的 AI，以及截击货运的紫色劫掠者。从 [GitHub Actions 开发构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/workflows/ci.yml?query=branch%3Allm%2Fgpt-py-react) 选择通过检查的提交，登录 GitHub 后在运行页底部下载对应平台制品。升级前请先导出存档。新版可读本分支 Beta 1 的备份，旧版无法读回升级后的存档。

![Ordiva 中文实机画面，晨光岛的第一节教学](docs/images/first-light.jpg)

## 第一次玩

完整解压，在 Windows 打开 `Ordiva.exe`，Linux 运行 `./Ordiva`，Web 版用支持本地存储和 WebAssembly 的现代浏览器打开 `Ordiva.html`。桌面版会在默认浏览器打开本地游戏。无需账号、API Key 或外部模型。

1. 点击**开始运行**。黄色采晶机实际运回的晶币才会进入基地库存。
2. 放一台绿色伐木机，给它留出返回基地的通道。接着建炮塔和熔炉。
3. 试着发明一种材料，或跳过该步骤。建好信标后倒计时开始，守住三波即可通关。
4. 点击机器查看行动金与卡片。把「均衡采运」装到基地 1 号端口，给采运机装上「请示基地」，即可让多台机器共享同一个规则入口。

晨光岛提供预装卡，拓荒群岛和自由建造要自行配卡。可从世界地图定位单位、派巡卫机前往旗标，在旗标上直接建立基地。机器能从所属基地补充行动金，行动金用尽时可慢速拖回。材料实验室登记配方后，用「自动生产」编辑并装载熔炉卡，按目标库存补货。

**跨岛观察**　九岛世界中拖动画面即可跨岛。拉远时围绕画面中心显示 1–4 岛，可直接点选邻岛的地格和单位。放大只看一岛，缩放不会把镜头拉回主基地。

**部署与补给**　开发版中，信标可在本岛三步内部署机器，并提供十步建筑视野。也能靠基地或移动侦察建设。每次装卡从实体所属基地扣 2 枚芯片。点击顶部芯片查看本岛生产进度、手动开工或设置自动补货。

**基地对抗**　在「世界与存档」新建「对抗 AI 势力」或桌面版「双人对抗」。A2 和 C2 各自经营，争夺中岛和矿点。选巡卫机，在世界地图点「进攻」加岛名。摧毁对方主基地即获胜。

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

- [交付报告归档](docs/reports/) · [Beta 1 与四项玩法复审](docs/reports/2026-12-31-beta-and-colonies.md) · [动态视图、联机与阵营对抗](docs/reports/2026-12-30-islands-and-conflict.md) · [跨岛建设、生产与协作](docs/reports/Ordiva-2026-12-30-d838c25.md)
- [项目任务书](docs/specification.md) · [Agent 工作规范](AGENTS.md)
- [更新记录](CHANGELOG.md) · [待办和验收缺口](TODO.md)
- [GitHub Actions](.github/workflows/ci.yml) · [许可证](LICENSE)

## English

**Ordiva** is an automation and defense game. Build a supply chain, combine visible decision cards and zoom out to manage up to four islands at once. Defend the beacon or take on a rival colony. Desktop hosts can invite one guest for co-op or PvP on a trusted LAN or via their own reachable HTTPS endpoint. The standalone HTML edition supports solo play, including the AI rival. No model service is needed. Extract the playtest, start the launcher or open the portable HTML, then press **Begin**. See the [English quick start](docs/PLAY.md#english-quick-start).

The development build adds optional beacon deployment, local chip production, adaptive rival tactics and supply-line raids. Export your Beta 1 worlds before upgrading. Older builds cannot open upgraded saves.
