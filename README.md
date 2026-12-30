# Ordiva · 浮岛

在一座会自行运转的浮岛上，给机器装上你设计的决策卡。让采运机把晶币和木材运回基地，把木材炼成合金，最后点亮信标，守住从岛边登陆的袭击者。

**[下载已发布的 alpha.1](https://github.com/Acorn-Wynn-Palettia/ordiva/releases/tag/llm/gpt-py-react-v0.1.0-alpha.1)** · [玩法与启动指南](docs/PLAY.md) · [构建](docs/BUILD.md) · [实测范围](docs/ACCEPTANCE.md)

**本分支的新功能**请从 [GitHub Actions 开发构建](https://github.com/Acorn-Wynn-Palettia/ordiva/actions/workflows/ci.yml?query=branch%3Allm%2Fgpt-py-react) 选择通过检查的提交，在运行页底部按平台下载制品。上方 alpha.1 是较早的试玩包。

![Ordiva 中文实机画面，晨光岛的第一节教学](docs/images/first-light.jpg)

## 第一次玩

完整解压，在 Windows 打开 `Ordiva.exe`，Linux 运行 `./Ordiva`，Web 版用支持本地存储和 WebAssembly 的现代浏览器打开 `Ordiva.html`。桌面版会在默认浏览器打开本地游戏。无需账号、API Key 或外部模型。

1. 点击**开始运行**。黄色采晶机实际运回的晶币才会进入基地库存。
2. 放一台绿色伐木机，给它留出返回基地的通道。接着建炮塔和熔炉。
3. 试着发明一种材料，或跳过该步骤。建好信标后倒计时开始，守住三波即可通关。
4. 点击机器查看行动金与卡片。把「均衡采运」装到基地 1 号端口，给采运机装上「请示基地」，即可让多台机器共享同一个规则入口。

晨光岛提供预装卡，拓荒群岛和自由建造要自行配卡。可从世界地图定位单位、派巡卫机前往旗标，在旗标上直接建立基地。机器能从所属基地补充行动金，行动金用尽时可慢速拖回。材料实验室登记配方后，用「自动生产」编辑并装载熔炉卡，按目标库存补货。

左上「世界与存档」提供四个存档槽，可下载 JSON 备份，在同分支的桌面和网页端间迁移。桌面端可在可信局域网中邀请一位队友协作，访客用浏览器加入，房主管理时间与存档。独立 HTML 只支持单人。

## 在源码目录运行

使用 Python 3.12、Node.js 24 和 npm。

```sh
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python launcher.py
```

桌面程序使用 Python 标准库和 SQLite。网页版本把同一套 Python 规则打包到浏览器 Worker。界面使用 React、TypeScript 与 Canvas。每次成功操作自动保存。

## 开发入口

- [交付报告归档](docs/reports/) · [跨岛建设、生产与协作](docs/reports/Ordiva-2026-12-30-d838c25.md)

- [项目任务书](docs/specification.md) · [Agent 工作规范](AGENTS.md)
- [更新记录](CHANGELOG.md) · [待办和验收缺口](TODO.md)
- [GitHub Actions](.github/workflows/ci.yml) · [许可证](LICENSE)

## English

**Ordiva** is an automation and defense game for solo play or two-player LAN co-op on desktop. The standalone HTML edition runs solo. Build a supply chain, combine visible decision cards, explore the neighboring islands and defend the beacon. No model service is needed. Extract the playtest, start the launcher or open the portable HTML, then press **Begin**. See the [English quick start](docs/PLAY.md#english-quick-start).
