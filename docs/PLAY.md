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
2. 点下方绿色伐木机，在高亮地块放置，给基地留出装卸通道。建造要等几刻。木材运到后再建炮塔、熔炉。
3. 在基地和未来信标附近放炮塔，留意它的 5 格射程。在空地建熔炉。预装冶炼卡会在基地有至少 100 晶币、2 木材且合金不足 5 时工作。
4. 备好 95 晶币、4 木材、3 合金，建造信标。建成 28 刻后首波敌人从世界外侧逼近。入口会提前三刻亮起警告。可用炮塔或墙体守住基地。友方攻击无效。
5. 受损实体可手动修复。每座基地同时修一个目标，花 12 晶币再加中继费，累计联网六刻后最多恢复 24 点耐久。
6. 三波结束且信标存活即获胜。选「下一课 · 拓荒群岛」可预选空槽和第二教程，也可继续建设。只有点新建并确认后才会覆盖旧槽。两套引导都能逐步跳过，跳过不发资源，也不替代胜利条件。

**墙后布防**　炮塔射程 5 格、视野 6 格，巡卫机射程 3 格，按横向加纵向的步数算。两者每两刻最多开火一次。把墙建在敌人和炮塔之间，建成后第一道墙会挡下沿途来火，己方仍可隔墙还击。击破墙的那一发不会伤到后方。敌人能从空隙和侧面进攻，单墙擦角也挡不住射击。给运输和返航留路。

遇到停运，先看「管理网络」图层及机器的「行动」、行动金和货舱。自动采运会预留返航、采集和卸货成本，遇临时占位会绕路或等候。联网时点「从 B2 补充行动金」一类按钮可从当前供给基地补至 48。行动金耗尽的返航机器每四刻最多拖回一格，不能穿过墙或其他单位。断联要先恢复网络，卸货格全被占用时要先清出通道。

## 让熔炉持续生产

在材料实验室注册「日光玻璃」，选中本岛熔炉，点材料旁的「自动生产」。草稿在基地不足 100 晶币时等待，库存低于 10 时生产一份。可调整门槛和配方。点「保存卡片」，再把它装到熔炉 0 号端口，替换先前的卡。若还要冶炼合金，可在默认等待行之前加一条低合金时冶炼的规则，或使用另一座熔炉。

每次生产成功扣一份原料，和冶炼共用六刻冷却。补足库存后停止，回收使库存下降后自动补货。原料不足时本次不扣费，补齐后再试。各基地用自己的库存。

## 用卡片组织协作

- 点击支持装卡的实体的 0 号端口。安装或换卡从**所属基地**扣 2 枚芯片，经中继时另计晶币损耗。卸载不返还，运行不重复扣芯片。卡库显示付款岛和库存。
- 主基地有 14 枚启动芯片，晨光岛的采晶机已用 2 枚。点顶部芯片或选基地，用 48 晶币和 2 木材预付一批，24 刻后得到 2 枚。每岛同时只能做一批，最多备货到 16 枚。已装的卡片不占库存。
- 可逐岛勾选「自动补到 4 枚」。存量可再补一整批且扣完后还剩至少 100 晶币、2 木材时开工。关掉自动补货后，已付费的批次继续完成。各岛可以并行生产。
- 每刻重新从 0 号卡的第一行开始，执行首个匹配动作。编辑副本只改变新卡，装载后才影响机器。可添加、排序条件，末行始终是默认动作。
- 例子是给基地 1 号端口装「均衡采运」，给多台采运机 0 号端口装「请示基地」。即使基地本身待命，机器也会依照基地提供的规则行动。检查器显示上次调用路径。1、2 号端口也可在同一台机器内组合。循环调用被拦截。
- 在卡库的「模型制卡」中选择机型。可复制提示词到外部模型并粘贴单张 JSON，或使用自有兼容接口、本地服务。主机方式需运营者另行配置。只有主机成功产出有效草稿扣游戏内额度，外部服务商可另行收费。外部模型需自行准备。
- 请勿把密钥写入目标、卡片或粘贴框。自有密钥在浏览器内存中短期使用，关闭制卡页面后清除。点击生成才会向所选服务发送请求。

## 第二教程 · 拓荒群岛

可从晨光岛结算页进入，也可直接在「世界与存档」新建。晨光岛固定 15×15。拓荒和其他九岛世界可选 15×15、31×31、63×63 或 127×127。想先走一趟短线，拓荒和自由建造可用 15 格、种子 3，对抗可用 15 格、种子 5。

拓荒使用正常的经济、时钟和敌袭。左上引导可收起、跳过或提前完成。「玩法指南」可重看五个目标。

1. 给采运机配卡，运回晶币和木材。首波敌人第 155 刻出发，记得留钱布防。
2. 炼合金，在主岛建信标，把网络接到另一面旗标。地形可能逼你绕路，多留几个可通行的格子。
3. 造殖民机、装货，派到旗标开辟分基地。给新岛也留出防守和补给预算，炮塔开火、机器沿途补充行动金都要用晶币。
4. 让兵营的决策卡下达一次巡卫机生产订单。
5. 让运输机的决策卡把一批货物卸入目标基地。完成后左上继续显示本局胜利目标。

实际获胜需要清除四波敌人、保住主基地和主岛信标，并拥有至少一座分基地。只靠炮塔防守或手动运货同样可以通关。自由建造没有这些引导或胜负目标，可以主动召来敌人。

### 生产与管理网络

打开地图图层中的「管理网络」。基地为起点，可以连续建多座信标。每段连接最多八步，横纵步数相加。信标能观察十步，看到目标后仍需联网才能指挥它。失去连接后下游会暂停，接上原线路或替代线路后恢复。可先铺设冗余信标，再拆掉旧节点。

| 生产者 | 产物和耗时（刻） |
| --- | --- |
| 基地 | 采运机 3、殖民机 6、墙体 2、炮塔 5、熔炉 5、信标 4、兵营 6 |
| 兵营 | 在设施三步内制造巡卫机 5 |
| 熔炉 | 在设施三步内制造运输机 4 |
| 殖民机 | 在邻岛旗标建立基地 8 |

通常要在己方已控制的房间内点选可见、联网的空地。**信标可以跨界**。选中信标后，用方向键、世界地图或缩放切到未占领甚至敌方的房间，选仍在己方视野和信号内的格子。放置预览会显示出资基地和中继费。建成后再接下一跳。它一直由原出资基地供给，不取得房间控制权。不要把信标盖在要开拓的旗标上。

开工即占格、预付材料和预装卡费用，完成前不能使用。每个兵营和熔炉同时只能组装一台机器。生产者被毁会损失它尚未交付的订单。已交付的机器不会随生产者消失。

每过一道信标，加收传输价值的 5%，一笔合计后向上取整，用晶币支付。例如经两跳给机器补 40 行动金，基地支出 44 晶币。炮塔直连每发 2 晶币，经两跳则每发 3 晶币。固定设施使用所属基地的线路，移动机器可由沿途的友方网络接管。实体运货靠自己的行动金移动，装卸不另收中继费。

### 用殖民机开拓

1. 在基地三步内备好殖民机，选择「装货」。每艘载重 384。预设按舱位分配，库存不足时先装能装的部分。按「⅓ 晶币 · 均衡」满载可带 128 晶币、12 木材、4 合金、4 芯片。换预设只会补货，要清空请在基地附近点「卸货」。
2. 串联信标跨过岛界，确认到旗标的路线和旗标本身都在信号内。选中殖民机，在世界地图选择邻岛，点「前往旗标」。也可先下令再用方向键切换房间，点选落脚格。
3. 到旗标两步内点「建立基地」。从货舱扣 45 晶币、6 木材、2 合金，还需至少留下 68 晶币用于造采运机。旗标上的友方移动单位会让到相邻空格，没空位要先清路。八刻后殖民机转为新基地，余额直接成为当地库存。按上面的均衡满载例子，开局有 83 晶币、6 木材、2 合金、4 芯片。没带芯片就没有芯片。
4. 后续补给用可反复装卸的运输机。两种机型都可以在己方基地三步内装卸，只有殖民机能建基地。新基地自成网络，可独立生产。世界地图可定位移动单位和查看各基地库存。

### 兵营自动造兵

建造兵营时可预装「巡卫补员」，也可以选中已建成的兵营，点「配置自动造兵」或打开 0 号端口。预设会在所属基地没有巡卫机时开工，默认给新机装「巡逻追击」。已在生产的也计入目标。想多备几台，编辑副本，提高目标数量，保存后装到兵营。预装卡可选「巡逻追击」「定点守卫」或不装卡。

每台消耗 98 晶币、2 木材，另计中继费，生产需 5 刻。给新机预装卡另耗 2 枚芯片。兵营自己的卡只在装载时付费。材料不足、没有部署格或生产线忙时会等待，恢复条件后继续检查。手动排产和卡片共用生产线。

### 运输机自动物流

1. 有两座己方基地后，在已联网的熔炉三步内制造运输机。交付后即可远离熔炉。
2. 选运输机，点「配置自动物流」或 0 号端口，选「新建运输线路」。设来源、目标、物资、每趟上限、来源保留量，保存并装卡。晶币、木材、合金、芯片共用 384 载重，单一物资最多装 384、48、24、16。
3. 例如从 B2 运木材到 C2，每趟最多 3、来源保留 12。B2 有 14 时最多装 2，若 C2 只剩一个库位就只装 1。保留量只限制取货，行动金照常另付。
4. 机器到来源基地三步内装货，到目标基地三步内卸货，再空返。已有同类货物时先送货，其他货物留在船上。缺货、满库、断链、道路受阻时会保留货物并重试。改用手动移动后，到达会转待命，点「待命」恢复自动。生产和运输卡都无需持续连接模型。

### 野外敌人

敌人从整个世界外侧进入，或从视野和管理范围外的岩石巢穴出动。岛间接缝不出怪。第二波起每波有一台紫色劫掠者优先截击载货采运机。红色袭击者会扑向信标和基地。

## 操作和存档

拖动平移，滚轮或双指缩放，点准星回到当前房间中心。放大只看一岛，拉远围绕画面中心显示 1–4 岛。可直接点邻岛地块、建筑或旗标。空格运行或暂停，句号单步，右键或 Esc 取消。文本框拖选出窗再松手不会关闭对话框。

**快捷键**　点顶栏键盘图标或按 K。建造键和实体操作键选到已用的键时会相互对调。「还原本页默认值」只重置当前页。建造栏按运输、战斗、生产、特殊分组，改键不会挪动图标。

| 默认键 | 操作 |
| --- | --- |
| 晨光岛 1–6 | 采晶机、伐木机、炮塔、墙体、熔炉、信标 |
| 九岛世界 1–9 | 采运机、运输机、炮塔、墙体、巡卫机、熔炉、兵营、信标、殖民机 |
| G、R、X、F | 手动指令、召回、取消指令、对抗局出击 |
| E、A、V | 打开 0 号端口、自动与待命切换、多选 |
| C、M、H、K | 决策卡、世界地图、玩法指南、快捷键 |

晨光岛与九岛的建造键分别保存。快捷键使用当前浏览器的本地存储。桌面版默认尝试复用上次的本机端口。换浏览器、改端口、上次端口被占用或移动网页文件时，可能看不到原来的按键配置。回到原地址可再次使用仍保留的绑定。

**批量装卡**　按住 Shift 逐个点选，或用「多选」按钮。选择卡片后可选中相同机型的全部实体，再「为选中实体装卡」。系统按顺序处理兼容的 0 号端口，逐个收费，列出跳过的原因。「快捷键 → 装卡快捷键」可给卡片分配 Shift 加数字键，选好实体再按键。绑定只保存在当前浏览器，导入存档后请核对本地卡库。

每次成功操作自动保存。四个槽位共享自建卡库，库存和进度分开。桌面默认保存到 Windows 的 `%LOCALAPPDATA%\Ordiva\world.sqlite` 或 Linux 的 `$XDG_DATA_HOME/ordiva/world.sqlite`（默认 `~/.local/share/ordiva/world.sqlite`）。Web 版保存在当前浏览器和来源，移动 HTML 文件、切换浏览器或清除站点数据可能使进度不可用。要迁移时点左上「世界与存档」，在源槽点向下箭头导出 JSON，在目标槽点向上箭头选取备份并导入。已有世界须确认覆盖。备份包含这个世界和共享自定义卡库，不含模型配置、额度和联机凭据。导入合并卡库，保留其他槽。请保管好备份，只导入可信来源的文件。本格式不读取历史分支存档。

**升级前先导出备份。** 本开发版可读取同分支的 v1–v4 备份。已建成的旧实体无需重新支付，既有基地库存保留，原来共享的芯片一次性转入各自存活的主基地。旧教程的材料步骤会转到信标。v4 订单、配卡和实载货舱原样保留。v5 还保存拓荒的自动下单和卸货记录，旧版无法读回。

拓荒、自由建造和对抗 AI 在设置中可选「离线推进」。再次读取时，按上次操作后经过的秒数每秒补算一刻，最多 300 刻，敌人也会行动。默认关闭。

## 与另一座基地对抗

新建「对抗 AI 势力」可在桌面或独立 HTML 中游玩。桌面另有「双人对抗」，新建后点「邀请对手」开房。房主从 A2、对手从 C2 起步。双方各有 395 晶币和 14 枚芯片。双方可以采同一处矿、争夺中岛 B2，主基地先被摧毁的一方落败。

- 选巡卫机，在世界地图点「进攻」加敌岛名，或在检查器点「出击」后选择目标格。巡卫机会攻击该格并驻守，目标移动后不会被隔空跟踪。自动模式下卡片命中追击或守卫时，还会沿途接敌。出击可动用返程行动金。可主动补给或召回。出击途中行动金不足时先尝试从覆盖基地付费补给，仍不足再返航。
- 敌方基地位置以红色标识。双方主岛位置公开，其他敌军及前哨依赖当前视野。攻下非主基地会清空该岛库存、移除所属设施，幸存机器会退回所属阵营的主岛。旗标可重新争夺。
- 简单、标准、困难用相同的资金、工期、视野和网络规则。简单扩张和出兵较慢，标准会派兵支援与改选侧翼，困难会保留近期侦察记录，经营多座基地、调运物资和撤回伤兵。封锁交通和切断信标对双方都有效。

## 邀请另一名玩家

桌面房主进入晨光岛以外的进行中世界，在「世界与存档」选择连接方式。每次允许一位受邀玩家。双人对抗使用独立阵营，其他模式为协作。连接方式不改变阵营。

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

Select **Begin**, then place a **Forester** near the base. Wait for timber, build a **Sentry** and a **Foundry**, and refine three alloy. Build the beacon with 95 credits, 4 timber and 3 alloy. Keep the base and beacon alive through three waves. Use the Ordiva menu for other saves and modes.

Select a machine to inspect its credits, cargo and orders. A card runs the first matching rule. Port 0 is automatic, ports 1 and 2 are callable. Shift-click units or use **Multi-select** to install a card on compatible port 0s. Open **Shortcuts** (K) to configure build, unit and Shift+digit card keys. First light has six construction keys. Frontier and the other nine-island modes share a separate nine-key palette. Incompatible, disconnected and unchanged units are skipped.

Drag to pan, use the wheel or pinch to zoom. Space toggles the clock, period steps, digits select construction, M opens the world map, C opens cards and H shows help. The game saves locally. Offline progression is optional in Frontier, Free build and Rival colony. Model services are optional.

Register a recipe in **Materials lab**, choose a foundry, then **Automate**. Adjust the target stock, save and install the card in port 0. Each batch uses the same ingredients as manual production and shares the six-tick smelting cooldown.

**Local chips** come from a machine’s home base. Each installation costs 2 chips. Start with 14 chips at the capital. Each new outpost only has the chips it received by ship. Select the chip counter or a base to pay 48 credits and 2 timber for 2 chips in 24 ticks. Each base makes one batch at a time and can stock up to 16. Installed cards consume no further chips. Optional restocking aims for 4 and leaves at least 100 credits and 2 timber after payment.

**Management network**. Chain beacons up to eight steps apart. Only beacons can be built on visible, linked ground in neutral or hostile rooms. The supplying base pays and retains the relay. It does not claim the room. Sight reaches ten steps from a beacon. Orders, cards, credit transfers, construction and repairs require a live link. Each relay costs an extra 5% of the value sent, rounded up once in credits. Broken links pause work. Orders take time and charge up front. Build rangers within three steps of a completed barracks and freighters within three steps of a completed foundry. Each base can repair one target at a time for up to 24 health every six ticks.

**Crossing**. Choose 15×15 with seed 3 for Frontier or Free build, or seed 5 for combat. Larger rooms require more relays and higher fees. Leave flags clear. To expand, load a colonizer at a base. Use the balanced preset, extend a live route to a flag, and select **Move to flag**. Within two steps, select **Settle island**. This consumes the ship and 45 credits, 6 timber and 2 alloy from the hold. Leave at least 68 more credits for a hauler. After eight ticks the remaining cargo becomes the local stock. Use freighters for subsequent deliveries.

**Frontier** is the second tutorial. Its five tips can be skipped or tackled out of order. Keep some credits at the outpost to pay for sentry shots and refueling. Victory requires two bases, a beacon on the starting island and four cleared waves.

- Open a barracks and install **Ranger reserve**. The default trains one ranger with Patrol when none belong to the base. Edit a copy to adjust the target and starter card. Jobs already underway count. Each ranger needs 98 credits, 2 timber, 5 ticks and any relay fees. A starter card costs 2 more chips.
- Build a freighter at a foundry and open **Set up automatic freight → New freight route**. Set both friendly bases, material, pickup limit and stock to leave. Save and install. The freighter moves independently, docks within three steps, delivers, returns and retries if blocked. It uses real cargo and fuel. Only a colonizer can found a base.

**Wall cover**　Sentries see 6 tiles and fire up to 5. Rangers fire up to 3. Count horizontal plus vertical steps. Both can shoot once every two ticks. A completed wall between an enemy and your sentry intercepts the shot, even if it breaks. Your side can fire back through its own wall. Watch the flanks and leave access to the docks.

Watch the outer world boundary and unseen dens. Purple harriers hunt loaded haulers from the second wave onward.

Zoom out to see up to four islands around the camera center. Select a tile across a seam or drag into the next room. **Rival colony** pits you against an economic AI. **Player duel** on desktop assigns the other seat to a human rival. Hold your capital and destroy theirs. Select a ranger and choose **Assault** on the map or in the inspector. The ranger can spend return funds to attack the specified tile. An active card resolving to hunt or defend also engages enemies along the route. The two sides share deposits but have separate stocks and sight.

Use **Worlds & saves** to export a backup before upgrading. This development build reads same-branch v1–v4 backups and writes v5. Local chip stocks, production orders, installed cards and cargo from v4 are preserved. When upgrading an older world that used shared chips, its loose chips move to that side’s surviving capital. Older builds cannot read v5. Keep your original export.

Desktop hosts can invite a guest to any active world except First light. **Player duel** needs an opponent. Other modes share one team. The host controls time and stores both players’ progress. Duel saves require desktop. The portable HTML edition runs solo.

- On a trusted private network choose **LAN co-op** or **LAN duel** and your private IPv4. Never publish this plain HTTP port.
- For **Internet**, enter a reachable domain or IPv4 with external port (default 443) and a local guest port. Direct HTTPS needs `ORDIVA_TLS_CERT` and `ORDIVA_TLS_KEY` pointing to a trusted PEM certificate chain and protected, unencrypted private key before launch. Alternatively, use a local HTTPS reverse proxy to the guest port on 127.0.0.1 and preserve Host and Origin. Never forward the owner port. Arrange routing and firewall access yourself.
- Share the address and one-time invitation privately. Visit the link in a browser or use **Join by address**. Verify the site before entering the code. A duel pauses after 20 seconds without guest activity. Reconnect in the same tab. Stop hosting to revoke access.
