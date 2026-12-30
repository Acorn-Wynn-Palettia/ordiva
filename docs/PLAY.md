# Ordiva · 浮岛试玩指南

## 第一次启动

完整解压压缩包。桌面版需要默认浏览器，网页版需要支持 WebAssembly、模块化 Worker 和 IndexedDB 的现代浏览器。基本玩法可以断网运行，无需模型账号。

| 下载内容 | 启动方法 |
| --- | --- |
| Windows x86-64 | 在解压目录运行 `Ordiva.exe`，保留旁边的 `_internal`。程序未签名 |
| Linux x86-64 | 在解压目录执行 `./Ordiva`。需要图形桌面和默认浏览器 |
| Web | 用现代桌面浏览器打开 `Ordiva.html`。如果浏览器禁止本地页面，改用桌面包或在可信本机静态服务器上提供该文件 |

桌面启动器默认只监听本机回环地址。浏览器没有自动打开时，可用 `Ordiva --no-browser --port 3717` 启动，在同机访问 `http://127.0.0.1:3717/`。手动模式用 Ctrl+C 结束。默认模式在约三分钟没有收到客户端请求后退出。

## 从第一笔晶币到点亮信标

1. 初次进入晨光岛，按左上「开始运行」。黄色采运机会从金色晶簇采集晶币，回到基地相邻格后才计入库存。右上可暂停、单步或切换 1、2、4、8 倍速。
2. 点下方绿色伐木机，在基地三步内的高亮地块放置。保留至少一条进出基地的通道。木材运到后才够建造炮塔、熔炉。
3. 在基地和未来信标附近放炮塔，留意它的四格射程。在空地建熔炉。预装冶炼卡会在基地有至少 100 晶币、2 木材且合金不足 5 时工作。
4. 在材料实验室试着注册「日光玻璃」。每份 10 晶币加 1 木材，标价 14 时原料总值 18，满足严格折损。注册后仍要生产才有库存。可以回收并在图层中查看。
5. 留出 95 晶币、4 木材、3 合金，建造信标。28 刻后开始第一波进攻。房间边缘出现红色袭击者时，用炮塔、巡卫机或墙体保护基地和信标。友方攻击不会生效。受损实体可手动修复。
6. 三波结束且信标存活即获胜。可以继续建设或从左上角新建另一局。所有教学步骤都可主动跳过，跳过不发资源、不完成胜利条件。

遇到停运，先点选机器看「行动」、行动金和货舱，再看路径图层。自动采运会预留返航、采集和卸货成本。遇到临时占位会重新找路或短暂等待。点如「从 B2 补充行动金」的按钮可把本基地的晶币划给它，最多补到 48。点「召回」可要求返航，行动金耗尽的返航机器每四刻最多拖回一格。拖援不能穿墙、穿人或代替正常采集。若所有卸货格都被占住，请手动移开挡路单位或拆墙。

## 让熔炉持续生产

在材料实验室注册「日光玻璃」，选中本岛熔炉，点材料旁的「自动生产」。草稿在基地不足 100 晶币时等待，库存低于 10 时生产一份。可调整门槛和配方。点「保存卡片」，再把它装到熔炉 0 号端口，替换先前的卡。若还要冶炼合金，可在默认等待行之前加一条低合金时冶炼的规则，或使用另一座熔炉。

每次生产成功扣一份原料，和冶炼共用六刻冷却。补足库存后停止，回收使库存下降后自动补货。原料不足时本次不扣费，补齐后再试。各基地用自己的库存。

## 用卡片组织协作

- 点击机器的 0 号端口，选择卡片并装载。每次装载每端口 2 芯片，卸载不返还，执行不重复收费。选基地可用 30 晶币和 1 木材制作 4 芯片。
- 每刻重新从 0 号卡的第一行开始，执行首个匹配动作。编辑副本只改变新卡，装载后才影响机器。可添加、排序条件，末行始终是默认动作。
- 例子是给基地 1 号端口装「均衡采运」，给多台采运机 0 号端口装「请示基地」。即使基地本身待命，机器也会依照基地提供的规则行动。检查器显示上次调用路径。1、2 号端口也可在同一台机器内组合。循环调用被拦截。
- 在卡库的「模型制卡」中选择机型。可复制提示词到外部模型并粘贴单张 JSON，或使用自有兼容接口、本地服务。主机方式需运营者另行配置。只有主机成功产出有效草稿扣游戏内额度，外部服务商可另行收费。外部模型需自行准备。
- 请勿把密钥写入目标、卡片或粘贴框。自有密钥在浏览器内存中短期使用，关闭制卡页面后清除。点击生成才会向所选服务发送请求。

## 拓荒和自由建造

点击左上角 Ordiva，选择空存档新建。拓荒和自由建造均有九个 15×15 的相连房间。建造时要**自行选择预装卡**，否则机器将处于待命。优先启动采晶机、伐木机和冶炼，再建防线。主岛基地被摧毁即失败。

选中巡卫机，打开世界地图，在右侧选择房间后点「前往旗标」。也可以下达手动指令后用地图或方向键切换房间并点选落脚格。切换房间会保留正在下令的单位。世界地图能查看基地库存，点击基地或移动单位即可定位。

巡卫机抵达旗标或附近两步内后，点旗标或巡卫机并选择「建立基地」。原基地支付 125 晶币、6 木材、2 合金。旗标上的己方移动单位会让到相邻空格，没位置时先清出一格。新基地获得 80 晶币和这台巡卫机，各基地库存独立。拓荒模式要求主岛保有信标、至少两座基地并消灭四波敌人。自由建造只在主动召来敌人时发生袭击。

## 操作和存档

拖动平移，滚轮或双指缩放，准星回中。空格运行或暂停，句号单步，数字 1–7 建造，M 看地图，C 打开卡库，H 查看帮助，右键或 Esc 取消。窗口中的设置可切换中文或英文。打开对话框会暂停当前时间，关闭后恢复。

每次成功操作自动保存。四个槽位共享自建卡库，库存和进度分开。桌面默认保存到 Windows 的 `%LOCALAPPDATA%\Ordiva\world.sqlite` 或 Linux 的 `$XDG_DATA_HOME/ordiva/world.sqlite`（默认 `~/.local/share/ordiva/world.sqlite`）。Web 版保存在当前浏览器和来源，移动 HTML 文件、切换浏览器或清除站点数据可能使进度不可用。要迁移时点左上「世界与存档」，在源槽点向下箭头导出 JSON，在目标槽点向上箭头选取备份并导入。已有世界须确认覆盖。备份包含这个世界和共享自定义卡库，不含模型配置、额度和联机凭据。导入合并卡库，保留其他槽。请保管好备份，只导入可信来源的文件。本格式不读取历史分支存档。

拓荒和自由建造在设置中可选「离线推进」。再次读取时，按上次操作后经过的秒数每秒补算一刻，最多 300 刻，敌人也会行动。默认关闭。

## 双人局域网协作

1. 房主在桌面版进入拓荒群岛或自由建造，选择「世界与存档」→「局域网协作」。核实本机私网 IPv4，点「开启协作」。`127.0.0.1` 仅供同机测试。
2. 将访客地址和一次性邀请码私下交给同一可信网络内的一位队友。队友在浏览器打开地址并输入邀请码。这里使用未加密 HTTP，请勿在公共网络使用或向公网转发端口。
3. 双方共同管理同一阵营。访客能建设、调度、补给、使用预设或已装载卡片。房主管理时钟、存档、拆除、配方登记和制卡。房主关闭对话框后可以运行游戏，访客打开自己的面板不会暂停房主。
4. 同一标签页刷新可以重连。房主点「关闭协作」后旧邀请和访客权限失效。要更换队友请重新开启。遇到访问失败请核实双方同网、本机地址和系统的私网访问权限。独立 HTML 不提供开房服务。

---

## English quick start

Extract the entire archive. Keep the desktop launcher's `_internal` folder next to the executable. Windows and Linux open a local browser window. The portable HTML edition contains its own Python interpreter. It needs a modern browser with WebAssembly and IndexedDB. A managed browser may block local pages.

Select **Begin**, then place a **Forester** near the base. Build a **Sentry** near the future beacon and a **Foundry** to refine alloy. Try a recipe in the materials lab. Build the beacon with 95 credits, 4 timber and 3 alloy. Keep the base and beacon alive through three waves. Choose the Ordiva menu for other saves and modes.

Select a machine to inspect its wallet, cargo, orders and card ports. Cards run from the first matching row. Port 0 is automatic, ports 1 and 2 are callable. Each installation costs 2 chips. In Frontier and Free build, choose a starter card yourself. Use the world map to send a ranger to a flag, or keep an order active across rooms with the arrow keys. Settle directly on the flag with a free neighboring tile. A stranded machine can draw credits from home or take a slow tow home. Frontier needs two bases, a home beacon and four cleared waves.

Drag to pan, use the wheel or pinch to zoom. Space toggles the clock, period steps, 1–7 build, M opens the world map, C opens cards and H shows help. The game saves locally. Offline progression is opt-in outside the tutorial. Model services are optional and never needed to play.

Register a recipe in **Materials lab**, choose a foundry, then **Automate**. Adjust the target stock, save and install the card in port 0. Each batch uses the same ingredients as manual production and shares the six-tick smelting cooldown.

Use **Worlds & saves** to export or import one world and the shared card collection. On desktop, open **LAN co-op** in Frontier or Free build. Choose this computer’s private IPv4 address. Share the guest address and single-use code privately with one teammate. The host controls time and saves. Use a trusted LAN only. The connection uses plain HTTP. Stop hosting to revoke access. The portable HTML edition is single-player.
