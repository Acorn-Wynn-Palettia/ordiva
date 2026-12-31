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

- 点击机器的 0 号端口，选择卡片并装载。每次安装或换卡从**所属基地**扣 2 枚芯片。机器出岛后仍从原基地扣。卸载不返还，运行不重复扣芯片。卡库上方显示实际付款岛和库存。
- 主基地有 14 枚启动芯片，晨光岛的采晶机已用 2 枚。点顶部芯片或选基地，用 48 晶币和 2 木材预付一批，24 刻后得到 2 枚。每岛同时只能做一批，最多备货到 16 枚。已装的卡片不占库存。
- 可逐岛勾选「自动补到 4 枚」。存量可再补一整批且扣完后还剩至少 100 晶币、2 木材时开工。关掉自动补货后，已付费的批次继续完成。各岛可以并行生产。
- 每刻重新从 0 号卡的第一行开始，执行首个匹配动作。编辑副本只改变新卡，装载后才影响机器。可添加、排序条件，末行始终是默认动作。
- 例子是给基地 1 号端口装「均衡采运」，给多台采运机 0 号端口装「请示基地」。即使基地本身待命，机器也会依照基地提供的规则行动。检查器显示上次调用路径。1、2 号端口也可在同一台机器内组合。循环调用被拦截。
- 在卡库的「模型制卡」中选择机型。可复制提示词到外部模型并粘贴单张 JSON，或使用自有兼容接口、本地服务。主机方式需运营者另行配置。只有主机成功产出有效草稿扣游戏内额度，外部服务商可另行收费。外部模型需自行准备。
- 请勿把密钥写入目标、卡片或粘贴框。自有密钥在浏览器内存中短期使用，关闭制卡页面后清除。点击生成才会向所选服务发送请求。

## 拓荒和自由建造

点击左上角 Ordiva，选择空存档新建。拓荒和自由建造均有九个 15×15 的相连房间。建造时要**自行选择预装卡**，否则机器将处于待命。优先启动采晶机、伐木机和冶炼，再建防线。主岛基地被摧毁即失败。

选中巡卫机，打开世界地图，在右侧选择房间后点「前往旗标」。也可以下达手动指令后用地图或方向键切换房间并点选落脚格。切换房间会保留正在下令的单位。世界地图能查看基地库存，点击基地或移动单位即可定位。

巡卫机抵达旗标或附近两步内后，点旗标或巡卫机并选择「建立基地」。原基地支付 125 晶币、6 木材、2 合金。旗标上的己方移动单位会让到相邻空格，没位置时先清出一格。新基地获得 80 晶币、4 枚本地芯片和这台巡卫机。各岛分别记账。

**信标中继**　采运机和巡卫机可在本岛基地或本岛信标三步内部署。建筑需要在己方已建基地的岛上，并在当前视野内。派巡卫机侦察也能选址。每岛可放一个信标，持续提供十步视野。放置时青色标出信标扩展的范围。失去中继后已部署的机器仍能行动。

拓荒模式要求主岛保有信标、至少两座基地并消灭四波敌人。自由建造只在主动召来敌人时发生袭击。两者从第二波起每波有一台紫色劫掠者优先截击载货采运机。红色袭击者仍会扑向信标和基地。留意运输线上的防守空隙。

## 操作和存档

拖动平移，滚轮或双指缩放，准星回到当前房间中心。九岛世界放大时只看一岛，缩小时依据画面中心逐步显示周围 1–4 岛。拖过边界会改变右侧房间标识和上方库存。看准岛名和世界坐标，可以直接点邻岛的地块、建筑或旗标。空格运行或暂停，句号单步，数字 1–7 建造，M 看地图，C 打开卡库，H 查看帮助，右键或 Esc 取消。窗口中的设置可切换中文或英文。打开对话框会暂停当前时间，关闭后恢复。

每次成功操作自动保存。四个槽位共享自建卡库，库存和进度分开。桌面默认保存到 Windows 的 `%LOCALAPPDATA%\Ordiva\world.sqlite` 或 Linux 的 `$XDG_DATA_HOME/ordiva/world.sqlite`（默认 `~/.local/share/ordiva/world.sqlite`）。Web 版保存在当前浏览器和来源，移动 HTML 文件、切换浏览器或清除站点数据可能使进度不可用。要迁移时点左上「世界与存档」，在源槽点向下箭头导出 JSON，在目标槽点向上箭头选取备份并导入。已有世界须确认覆盖。备份包含这个世界和共享自定义卡库，不含模型配置、额度和联机凭据。导入合并卡库，保留其他槽。请保管好备份，只导入可信来源的文件。本格式不读取历史分支存档。

**从 Beta 1 升级**　更新前先导出备份。此开发版会把本分支旧版各方的共享芯片转入仍存活的主基地。既有前哨从零库存开始，已装卡不变，超过 16 枚的旧库存可以继续使用。新版保存后旧版无法读回，回到 Beta 1 时请使用原备份。

拓荒、自由建造和对抗 AI 在设置中可选「离线推进」。再次读取时，按上次操作后经过的秒数每秒补算一刻，最多 300 刻，敌人也会行动。默认关闭。

## 与另一座基地对抗

新建「对抗 AI 势力」可在桌面或独立 HTML 中游玩。桌面另有「双人对抗」，新建后点「邀请对手」开房。房主从 A2、对手从 C2 起步。双方各有 395 晶币和 14 枚芯片。双方可以采同一处矿、争夺中岛 B2，主基地先被摧毁的一方落败。

- 选巡卫机，在世界地图点「进攻」加敌岛名，或在检查器点「出击」后选择目标格。巡卫机会攻击该格并驻守，目标移动后不会被隔空跟踪。自动模式下卡片命中追击或守卫时，还会沿途接敌。出击可动用返程行动金。可主动补给或召回，行动金不足时进入返航。
- 敌方基地位置以红色标识。双方主岛位置公开，其他敌军及前哨依赖当前视野。攻下非主基地会清空该岛库存、移除所属设施，幸存机器会退回所属阵营的主岛。旗标可重新争夺。
- AI 会为熔炉配卡、调整采运分工，并根据眼前的防线选择前哨、增援或回防。双人合作可以共同迎战 AI，双人对抗由另一名玩家控制敌方。对抗局没有信标胜利或胜后续玩。

## 邀请另一名玩家

桌面房主进入教程外的进行中世界，在「世界与存档」选择连接方式。每次允许一位受邀玩家。双人对抗使用独立阵营，其他模式为协作。连接方式不改变阵营。

1. **局域网**。选择「局域网协作」或「局域网对抗」，填写本机私网 IPv4，点「开启房间」。使用未加密 HTTP，仅供可信私网使用。不要将局域网端口转发至公网。`127.0.0.1` 只能在同一台机器上访问。
2. **公网联机**。准备公网可达的 HTTPS 地址和证书。填写对外的域名或 IPv4 及端口，例如 `play.example.org:8443`。省略外部端口表示 443。本机访客端口可以不同，需要自行确保转发正确。游戏不提供穿透、自动映射或中继。
   - **游戏直接提供 HTTPS**。启动桌面游戏前，在环境变量 `ORDIVA_TLS_CERT` 和 `ORDIVA_TLS_KEY` 分别指定 PEM 证书链和匹配的无口令私钥文件路径。私钥只允许房主账户读取。证书需受访客浏览器信任，并包含所填域名或 IP。填写本机监听 IPv4，按需仅开放访客端口。
   - **本机反向代理**。由已有的同机 HTTPS 代理处理证书，转发站点根路径到 `http://127.0.0.1:本机访客端口`，保留原始 Host 和 Origin。游戏只在回环地址接收该代理流量。不要转发桌面启动器的房主端口。
3. **加入**。房主将访客链接与一次性邀请码私下发给对方。访客用浏览器打开链接，或在桌面版选择「通过地址加入」，输入完整链接或公网域名和端口。核对地址及证书后输入邀请码。不要忽略证书警告。访问失败请核实域名解析、外部端口、代理和防火墙。
4. **暂停、重连与结束**。房主管理时间和存档，联机中不能切换世界。访客刷新原标签页可重连。双人对抗在访客未加入或超过 20 秒没有有效联机请求时暂停。重连后由房主恢复运行。点「关闭房间」立即撤销本次邀请与席位，重新开房可换人。

协作访客能建设、调度、补给和使用预设或已装载卡。拆除、配方登记和制卡由房主管理。对抗访客可编辑己方卡片、配方和拆除己方建筑。两种访客都不使用房主模型。只加入可信房间，房主机器保存双方世界数据，包括对战访客在本局创建的卡片与配方。进行中的双人对抗先关闭房间再导出，备份只在桌面版恢复。不要分享含私人内容的存档。

---

## English quick start

Extract the entire archive. Keep the desktop launcher's `_internal` folder next to the executable. Windows and Linux open a local browser window. The portable HTML edition contains its own Python interpreter. It needs a modern browser with WebAssembly and IndexedDB. A managed browser may block local pages.

Select **Begin**, then place a **Forester** near the base. Build a **Sentry** near the future beacon and a **Foundry** to refine alloy. Try a recipe in the materials lab. Build the beacon with 95 credits, 4 timber and 3 alloy. Keep the base and beacon alive through three waves. Choose the Ordiva menu for other saves and modes.

Select a machine to inspect its wallet, cargo, orders and card ports. Cards run from the first matching row. Port 0 is automatic, ports 1 and 2 are callable. Each installation costs 2 chips. In Frontier and Free build, choose a starter card yourself. Use the world map to send a ranger to a flag, or keep an order active across rooms with the arrow keys. Settle directly on the flag with a free neighboring tile. A stranded machine can draw credits from home or take a slow tow home. Frontier needs two bases, a home beacon and four cleared waves.

Drag to pan, use the wheel or pinch to zoom. Space toggles the clock, period steps, 1–7 build, M opens the world map, C opens cards and H shows help. The game saves locally. Offline progression is optional in Frontier, Free build and Rival colony. Model services are optional and never needed to play.

Register a recipe in **Materials lab**, choose a foundry, then **Automate**. Adjust the target stock, save and install the card in port 0. Each batch uses the same ingredients as manual production and shares the six-tick smelting cooldown.

**Local chips** come from a machine’s home base, even when it travels. Start with 14 chips at the capital and 4 at each new outpost. Select the chip counter or a base to pay 48 credits and 2 timber for 2 chips in 24 ticks. Each base makes one batch at a time and can stock up to 16. Installed cards consume no further chips. Optional automatic restocking aims for 4 and leaves at least 100 credits and 2 timber after payment. Turning it off lets paid batches finish.

**Beacons** let you deploy machines within 3 steps of the local beacon or base. Build structures in live friendly sight on a settled island. Use scouts or extend sight by placing a beacon with a 10-step radius. Teal highlights its reach. In Frontier and Free build, watch for purple harriers intercepting loaded haulers from wave two onward.

Zoom out to see up to four islands around the camera center. Select a tile across a seam or drag into the next room. **Rival colony** pits you against an economic AI. **Player duel** on desktop assigns the other seat to a human rival. Hold your capital and destroy theirs. Select a ranger and choose **Assault** on the map or in the inspector. The ranger can spend return funds to attack the specified tile. An active card resolving to hunt or defend also engages enemies along the route. The two sides share deposits but have separate stocks and sight.

Use **Worlds & saves** to export a backup before upgrading. The development build moves each side’s old shared chips to its surviving capital, preserving installations and excess stock. Existing outposts start with no loose chips. Beta 1 cannot read upgraded saves. Keep your original export.

Desktop hosts can invite a guest to any active non-tutorial world. **Player duel** needs an opponent. Other modes share one team. The host controls time and stores both players’ progress. Duel saves require desktop. The portable HTML edition runs solo.

- On a trusted private network choose **LAN co-op** or **LAN duel** and your private IPv4. Never publish this plain HTTP port.
- For **Internet**, enter a reachable domain or IPv4 with external port (default 443) and a local guest port. Direct HTTPS needs `ORDIVA_TLS_CERT` and `ORDIVA_TLS_KEY` pointing to a trusted PEM certificate chain and protected, unencrypted private key before launch. Alternatively, use a local HTTPS reverse proxy to the guest port on 127.0.0.1 and preserve Host and Origin. Never forward the owner port. Arrange routing and firewall access yourself.
- Share the address and one-time invitation privately. Visit the link in a browser or use **Join by address**. Verify the site before entering the code. A duel pauses after 20 seconds without guest activity. Reconnect in the same tab. Stop hosting to revoke access.
