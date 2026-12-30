# Ordiva · 浮岛试玩指南

## 第一次启动

完整解压压缩包。桌面版需要默认浏览器，网页版需要支持 WebAssembly、模块化 Worker 和 IndexedDB 的现代浏览器。基本玩法可以断网运行，无需模型账号。

| 下载内容 | 启动方法 |
| --- | --- |
| Windows x86-64 | 在解压目录运行 `Ordiva.exe`，保留旁边的 `_internal`。程序未签名 |
| Linux x86-64 | 在解压目录执行 `./Ordiva`。需要图形桌面和默认浏览器 |
| Web | 用现代桌面浏览器打开 `Ordiva.html`。如果浏览器禁止本地页面，改用桌面包或在可信本机静态服务器上提供该文件 |

桌面启动器只监听本机回环地址。浏览器没有自动打开时，可用 `Ordiva --no-browser --port 3717` 启动，在同机访问 `http://127.0.0.1:3717/`。手动模式用 Ctrl+C 结束。默认模式在约三分钟没有收到客户端请求后退出。

## 从第一笔晶币到点亮信标

1. 初次进入晨光岛，按左上「开始运行」。黄色采运机会从金色晶簇采集晶币，回到基地相邻格后才计入库存。右上可暂停、单步或切换 1、2、4、8 倍速。
2. 点下方绿色伐木机，在基地三步内的高亮地块放置。保留至少一条进出基地的通道。木材运到后才够建造炮塔、熔炉。
3. 在基地和未来信标附近放炮塔，留意它的四格射程。在空地建熔炉。预装冶炼卡会在基地有至少 100 晶币、2 木材且合金不足 5 时工作。
4. 在材料实验室试着注册「日光玻璃」。每份 10 晶币加 1 木材，标价 14 时原料总值 18，满足严格折损。注册后仍要生产才有库存。可以回收并在图层中查看。
5. 留出 95 晶币、4 木材、3 合金，建造信标。28 刻后开始第一波进攻。房间边缘出现红色袭击者时，用炮塔、巡卫机或墙体保护基地和信标。友方攻击不会生效。受损实体可手动修复。
6. 三波结束且信标存活即获胜。可以继续建设或从左上角新建另一局。所有教学步骤都可主动跳过，跳过不发资源、不完成胜利条件。

遇到停运，先点选机器看「行动」、行动金和货舱，再看路径图层。自动采运会预留返航、采集和卸货成本。过密的墙体、被堵住的卸货格、耗尽的矿点或满仓会让机器等待。可以撤销手动指令、拆墙、召回或调整决策卡。

## 用卡片组织协作

- 点击机器的 0 号端口，选择卡片并装载。每次装载每端口 2 芯片，卸载不返还，执行不重复收费。选基地可用 30 晶币和 1 木材制作 4 芯片。
- 每刻重新从 0 号卡的第一行开始，执行首个匹配动作。编辑副本只改变新卡，装载后才影响机器。可添加、排序条件，末行始终是默认动作。
- 例子是给基地 1 号端口装「均衡采运」，给多台采运机 0 号端口装「请示基地」。即使基地本身待命，机器也会依照基地提供的规则行动。检查器显示上次调用路径。1、2 号端口也可在同一台机器内组合。循环调用被拦截。
- 在卡库的「模型制卡」中选择机型。可复制提示词到外部模型并粘贴单张 JSON，或使用自有兼容接口、本地服务。主机方式需运营者另行配置。只有主机成功产出有效草稿扣游戏内额度，外部服务商可另行收费。外部模型需自行准备。
- 请勿把密钥写入目标、卡片或粘贴框。自有密钥在浏览器内存中短期使用，关闭制卡页面后清除。点击生成才会向所选服务发送请求。

## 拓荒和自由建造

点击左上角 Ordiva，选择空存档新建。拓荒和自由建造均有九个 15×15 的相连房间。建造时要**自行选择预装卡**，否则机器将处于待命。优先启动采晶机、伐木机和冶炼，再建防线。主岛基地被摧毁即失败。

在主岛建巡卫机，选「手动指令」，再用世界地图切到相邻房间。点旗标旁一到两步的空地，等巡卫机抵达并转入待命。保持旗标格为空，点旗标并支付 125 晶币、6 木材和 2 合金开拓新基地。新基地有独立库存。拓荒模式要求主岛保有信标、至少两座基地并消灭四波敌人。自由建造只在主动召来敌人时发生袭击。

## 操作和存档

拖动平移，滚轮或双指缩放，准星回中。空格运行或暂停，句号单步，数字 1–7 建造，M 看地图，C 打开卡库，H 查看帮助，右键或 Esc 取消。窗口中的设置可切换中文或英文。打开对话框会暂停当前时间，关闭后恢复。

每次成功操作自动保存。四个槽位共享自建卡库，库存和进度分开。桌面默认保存到 Windows 的 `%LOCALAPPDATA%\Ordiva\world.sqlite` 或 Linux 的 `$XDG_DATA_HOME/ordiva/world.sqlite`（默认 `~/.local/share/ordiva/world.sqlite`）。备份前先退出。Web 版保存在当前浏览器和来源，移动 HTML 文件、切换浏览器或清除站点数据可能使进度不可用。不同版本的存档不自动迁移。

拓荒和自由建造在设置中可选「离线推进」。再次读取时，按上次操作后经过的秒数每秒补算一刻，最多 300 刻，敌人也会行动。默认关闭。

---

## English quick start

Extract the entire archive. Keep the desktop launcher's `_internal` folder next to the executable. Windows and Linux open a local browser window. The portable HTML edition contains its own Python interpreter. It needs a modern browser with WebAssembly and IndexedDB. A managed browser may block local pages.

Select **Begin**, then place a **Forester** near the base. Build a **Sentry** near the future beacon and a **Foundry** to refine alloy. Try a recipe in the materials lab. Build the beacon with 95 credits, 4 timber and 3 alloy. Keep the base and beacon alive through three waves. Choose the Ordiva menu for other saves and modes.

Select a machine to inspect its wallet, cargo, orders and card ports. Cards run from the first matching row. Port 0 is automatic, ports 1 and 2 are callable. Each installation costs 2 chips. In Frontier and Free build, choose a starter card yourself. Move a ranger next to a neighboring flag using Give order and the world map, then select the flag to settle. Frontier needs two bases, a home beacon and four cleared waves.

Drag to pan, use the wheel or pinch to zoom. Space toggles the clock, period steps, 1–7 build, M opens the world map, C opens cards and H shows help. The game saves locally. Offline progression is opt-in outside the tutorial. Model services are optional and never needed to play.
