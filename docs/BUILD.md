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

在同机打开 `http://127.0.0.1:3717/`。如需界面热更新，可另开终端运行 `npm --prefix web run dev`，使用 Vite 输出的本机地址。视觉开发和自动化应通过 `--data` 指定临时存档目录，以免改动玩家数据。

## 构建与测试

```sh
python -m unittest discover -s tests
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

默认从锁文件执行 npm ci，复用已安装依赖时可加 `--skip-install`。桌面包在目标平台本机构建，保留 `_internal`。Web 构建同时输出可被静态服务器提供的 `web/dist-web/` 目录。独立 HTML 把字体、图片、解释器、标准库与代码装到一个文件中，不依赖 CDN。不同 URL 的浏览器存储可能独立。

```sh
python scripts/smoke.py out/Ordiva-linux-x86_64.tar.gz --browser full
python scripts/smoke.py out/Ordiva-windows-x86_64.zip --browser full
python scripts/smoke.py out/Ordiva-web.zip --browser full
```

选择与机器匹配的一行。脚本验证解压包，桌面版启动临时服务器，检查存档重启再以独立目录开局。Web 用文件 URL 测试。受管浏览器若禁用文件 URL，可在本地仅提供解压后的网页目录，使用 `python scripts/browser_test.py --url http://127.0.0.1:端口/Ordiva.html`，明确记录该测试未覆盖文件入口。每次测试需空存档或新的浏览器上下文。脚本优先使用 `CHROMIUM` 指定的可执行文件、系统 Chromium 或 Playwright 安装的浏览器。原始输出存放在被忽略的 `out/`。

完整流程还会运行 [feedback_test.py](../scripts/feedback_test.py)，通过空槽建造、装卡、跨岛开拓、下载并重新导入备份。桌面测试用两个独立浏览器上下文及两个回环端口验证协作，全程不绑定实际网卡。测试文件仅留在 `out/`，不要提交或随发行包发布。独立 Web 测试不要求联机。

## 可选局域网协作

桌面房主入口始终只监听 `127.0.0.1`。房主主动开启后，另一个临时端口只绑定选定的本机私网 IPv4，访客访问该端口即可加载同套界面。手动填写的地址也必须属于本机。若主机名只返回回环地址，请手动选择本机实际私网地址。协作只适用于可信局域网，使用明文 HTTP。不要对公网转发、开放房主管理接口，或把地址、邀请码和会话凭据写入日志或测试报告。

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

普通工作不打标签。发布必须符合[任务书 2.5](specification.md#25-交付--v200--codex)和用户授权。核对 `ordiva/__init__.py`、`web/package.json` 和锁文件的产品号。对已通过分支检查的提交创建新轻量标签 `llm/gpt-py-react-vX.Y.Z-alpha.N`，仅推送该标签。发布任务不检出项目代码，仅读取同次工作流的三份压缩包，校验分支及标签指向，再生成 SHA-256 清单。使用预发行标记且不设为最新。出现冲突或重名时停下，禁止覆盖或重打已有标签。
