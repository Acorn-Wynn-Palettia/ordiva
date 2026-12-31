# 构建和发布

## 本机开发

使用 Python 3.12、Node.js 24 和 npm。程序核心无第三方 Python 依赖。构建桌面版需 PyInstaller，浏览器验收另需 Playwright。推荐在独立虚拟环境中运行。

```sh
python -m venv .venv
# POSIX
. .venv/bin/activate
# Windows PowerShell
# .venv\Scripts\Activate.ps1

npm --prefix web ci --ignore-scripts
npm --prefix web run build
python launcher.py --no-browser --port 3717
```

在同机打开 `http://127.0.0.1:3717/`。省略 `--port` 时，启动器在存档目录的 `world.sqlite.port` 记住回环端口，以便同浏览器下次读取同一来源的快捷键。端口被占用时临时换端口，保留原记录。显式 `--port 0` 每次随机。如需界面热更新，可另开终端运行 `npm --prefix web run dev`，使用 Vite 输出的本机地址。视觉开发和自动化应通过 `--data` 指定临时存档目录，以免改动玩家数据。

## 构建与测试

```sh
python -m unittest discover -s tests
python -m scripts.size_probe
python -m scripts.relay_probe --duels 500
npm --prefix web run check
python -m pip install -r requirements-build.txt
python -m pip install -r requirements-test.txt
python -m playwright install chromium --only-shell
```

| 在哪台机器 | 构建命令 | 交付内容 |
| --- | --- | --- |
| Linux x86-64 | `python scripts/build.py linux` | `out/Ordiva-linux-x86_64.tar.gz` |
| Windows x86-64 | `python scripts/build.py windows` | `out/Ordiva-windows-x86_64.zip` |
| 任一上述环境 | `python scripts/build.py web` | `out/Ordiva-web.zip`，包含可独立打开的 HTML |

可选性能检查 `python -m scripts.size_probe` 只用标准库，在内存中对四档拓荒地图各跑一局。它按实际价格造机、守四波，分别统计每刻模拟、四刻批量请求含 JSON 序列化的中位数、P95 和峰值，并恢复备份。结果受机器负载影响，不设固定时间门槛。它不含磁盘、网络或浏览器绘制，不能代替成品测试。

另可运行 [relay_probe.py](../scripts/relay_probe.py) 做跨界实测。`python -m scripts.relay_probe` 从四档自由建造的实际开局铺信标、运货开拓并自动送木材。可选 `--duels 500` 会再分别从双方出发，在 500 个紧凑地图种子上攻击静止对手。它使用正常付费订单，单独运行，不作为每次构建的检查门槛。

默认从锁文件执行 npm ci，复用已安装依赖时可加 `--skip-install`。桌面包在目标平台本机构建，保留 `_internal`。Web 构建同时输出可被静态服务器提供的 `web/dist-web/` 目录。独立 HTML 把字体、图片、解释器、标准库与代码装到一个文件中，不依赖 CDN。不同 URL 的浏览器存储可能独立。

```sh
python scripts/smoke.py out/Ordiva-linux-x86_64.tar.gz --browser full
python scripts/smoke.py out/Ordiva-windows-x86_64.zip --browser full
python scripts/smoke.py out/Ordiva-web.zip --browser full
```

选择与机器匹配的一行。脚本验证解压包，桌面版启动临时服务器，检查存档重启再以独立目录开局。Web 用文件 URL 测试。受管浏览器若禁用文件 URL，可在本地仅提供解压后的网页目录，使用 `python scripts/browser_test.py --url http://127.0.0.1:端口/Ordiva.html`，明确记录该测试未覆盖文件入口。每次测试需空存档或新的浏览器上下文。脚本优先使用 `CHROMIUM` 指定的可执行文件、系统 Chromium 或 Playwright 安装的浏览器。原始输出存放在被忽略的 `out/`。

完整流程从真实入口检查弹窗拖动与关闭、七步教学、127 格视窗、多选换卡及重载后的快捷键。[frontier_test.py](../scripts/frontier_test.py) 另从第二教程实测跳过、开拓、兵营卡、运输机载货重载交付和跨界放置信标。还运行 [feedback_test.py](../scripts/feedback_test.py) 和 [battle_test.py](../scripts/battle_test.py)。前者检查计时生产、信标扩展、殖民机按预设装货与开拓、补货、导入导出以及桌面协作，后者用独立空存档检查 1–4 岛、边界、邻岛点选、AI 攻城和中文读档。桌面版另有房主与对手的双浏览器实战。自动化不开放实际网卡。安装了 OpenSSL 命令行工具时，接口测试和解压后的桌面程序测试都会创建临时回环证书，并让校验证书的 TLS 客户端实际加入访客席位。缺少该工具时该项明确跳过。若 Python 运行时自带 TLS 禁信列表，打包时保留该项运行时依赖。构建不读取玩家的证书或私钥。

## 桌面联机

房主服务始终只监听 `127.0.0.1`。访客通过独立端口加载同一套界面。不开房就没有访客监听。只在可信私网使用局域网 HTTP，选择本机 RFC 1918 IPv4 地址。主机名枚举可能只返回回环地址，可手填本机真实网卡地址。无需广播，加入方式为访问邀请地址。

公网在「世界与存档 → 公网联机」中启用。对外地址填 `play.example.org:8443` 一类的域名或 IPv4 与端口，不写协议、路径、密钥或邀请码。外部端口默认为 443。本机访客端口单独指定。以下两种方式任选一种。

- **直连**。由房主进程从 `ORDIVA_TLS_CERT` 与 `ORDIVA_TLS_KEY` 指定的本机文件读取 PEM 证书链与无口令私钥。限制私钥文件权限，证书应与访客地址匹配。填写本机实际监听 IPv4。由玩家在防火墙或路由器上将外部 TCP 端口指向访客监听地址和端口。最低 TLS 1.2，缺少证书不会回退到明文。更新证书后重新开房。
- **同机反向代理**。选择代理模式后，游戏只在 `127.0.0.1` 上接收后端 HTTP。为访客使用独立域名根路径，HTTPS 在代理处终止。保留客户端的 Host（含非默认端口）、Origin 与游戏请求头。不缓存游戏接口，勿记录请求正文和席位头。以下是 Caddy 示例，对外地址为 `play.example.org`，本机访客端口为 8443。替换域名并自行安排证书、解析和公网路由。

```caddyfile
play.example.org {
    reverse_proxy 127.0.0.1:8443
}
```

请勿将房主端口、开发服务器或私网协作端口暴露到公网。只邀请可信玩家。公网提供单席邀请和同步，未包含穿透、中继、抗大流量攻击或第三方托管。可在代理处另设连接限制。详细加入与断线处理见 [PLAY.md](PLAY.md)。

## 可选模型服务

主机额度由本地运营者配置。只在可信的单人机器上通过进程环境设置。不要把凭据写到源码、命令历史、配置样本、日志或网页中。

| 配置名 | 用途 |
| --- | --- |
| `ORDIVA_HOST_URL` | 完整聊天补全 URL，远程 HTTPS，本地允许回环 HTTP |
| `ORDIVA_HOST_MODEL` | 模型名 |
| `ORDIVA_HOST_KEY` | 仅服务端持有的可选提供商密钥 |
| `ORDIVA_HOST_QUOTA` | 本机存档库总额度，默认 0，扣除历史成功调用的消耗 |

主机服务默认关闭，需同时有 URL、模型名和正额度。玩家自有 API、本机服务由浏览器直连，服务端须允许该来源跨域请求。应限制为可信来源。外部生成使用提示词复制和粘贴，游戏只接收决策卡。不要将本地启动器开放给公网或其他不受信任的用户。

## GitHub Actions

[ci.yml](../.github/workflows/ci.yml) 在工作分支推送、目标为工作分支的 PR 和匹配标签推送时构建，另声明手动入口。GitHub 的手动入口受默认分支工作流可见性限制。Windows、Linux、Web 各自运行规则测试、打包和解压入口测试。构建只读仓库，不持久化 checkout 凭据，外部 Actions 使用完整提交 SHA。开发制品以平台和提交命名，保留 30 天。

普通工作不打标签。发布必须符合[任务书 2.5](specification.md#25-交付--v251--codex)和用户授权。核对 `ordiva/__init__.py`、`web/package.json` 和锁文件的产品号。对已通过分支检查的提交创建新轻量标签 `llm/gpt-py-react-vX.Y.Z-alpha.N` 或 `llm/gpt-py-react-vX.Y.Z-beta.N`，仅推送该标签。发布任务不检出项目代码，仅读取同次工作流的三份压缩包，校验分支及标签指向，再生成 SHA-256 清单。使用预发行标记且不设为最新。出现冲突或重名时停下，禁止覆盖或重打已有标签。
