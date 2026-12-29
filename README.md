# 棋盘（qipan）

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](LICENSE)

一个零第三方依赖的本地棋类对弈 Web 应用：**五子棋、中国象棋、军棋（明棋 / 暗棋）、围棋**。
打开浏览器就能和内置 AI 下棋，也可以让两个 AI 自己对局。纯 Python 标准库 + 原生 JavaScript / Canvas，没有构建步骤，数据只存在本机。

- 运行环境：Python 3.10+（在 Python 3.12 上测试）
- 核心服务：**零第三方 Python 依赖**
- 许可：[MITNC-1.0（MIT + NO CLAUDE）](LICENSE)（源码可用，非 OSI 开源）

![中国象棋](docs/screenshots/xiangqi.png)

## 功能一览

| 功能 | 说明 |
|---|---|
| 四种棋 | 五子棋、象棋、军棋（明棋 + 暗棋）、围棋（9 / 13 / 19 路） |
| 人机对弈 | 你执黑（象棋 / 军棋执红）先手，AI 执另一色 |
| 双 AI 对局 | 先手「标准档」、后手「休闲档」，可暂停 / 继续，你只看 |
| 棋力档 | `normal` 标准（给的时间越多越强）、`casual` 休闲（固定强度） |
| 操作 | 落子、悔棋、认输；围棋另有停一手、提子与劫、双停结算 |
| 自动续盘 | 刷新页面自动接上最近一盘；对局写入 `data/sessions.json`，重启不丢 |
| 跨端接入 | 自带 AstrBot 插件，把棋盘暴露成 8 个 LLM 工具和 `/chess` 命令 |
| AI 实现 | 全部在仓库内自行实现：alpha-beta / negamax / MCTS，不打包任何第三方引擎 |

### 界面截图

以下截图由本仓库当前版本直接生成。

| 五子棋 | 象棋 |
|---|---|
| ![五子棋](docs/screenshots/gomoku.png) | ![象棋](docs/screenshots/xiangqi.png) |
| **军棋 · 暗棋** | **围棋（19 路）** |
| ![军棋暗棋](docs/screenshots/junqi.png) | ![围棋](docs/screenshots/go.png) |

## 快速开始

只需要 Python 3.10 或更高版本，**不需要安装任何第三方包**。

```bash
# 在仓库根目录
python server.py
# 打开 http://127.0.0.1:8770/
```

Windows、macOS、Linux 的命令一致（Windows 上如命令为 `py`，把 `python` 换成 `py` 即可）。

常用参数：

```bash
python server.py --port 9000          # 换端口
python server.py --host 0.0.0.0       # 监听所有网卡（注意：接口没有鉴权）
```

环境变量 `QIPAN_DATA_DIR` 可以指定对局存盘目录，默认是 `server.py` 同级的 `data/`：

```bash
QIPAN_DATA_DIR=/tmp/qipan-data python server.py
```

> **安全提示**：服务没有登录鉴权，默认只监听 `127.0.0.1`。除非你清楚风险，否则不要把端口暴露到公网或不可信的局域网。

## 怎么玩

页面顶部是快捷入口：**五子棋 / 象棋 / 军棋 / 围棋 / 军棋·暗棋 / 双AI·五子棋 / 双AI·象棋 / 双AI·围棋**。
「再来一盘」用当前棋种和设置重开。

- **人机对弈**：你执黑（象棋、军棋执红）先手。在棋盘上落子后，浏览器会自动请 AI 应一手。
- **思考时间**：滑块范围 0.2–20 秒（API 支持 0.05–120 秒）。`normal` 档给的时间越多越强；`casual` 档不看时间。
- **落子前停顿**（`pace_ms`，默认 7000）：`normal` 档想完之后会再停一会儿才落子，避免瞬间落子的机器感；设为 0 即关闭。`casual` 档不额外停顿。
- **悔棋**：撤回你的上一手以及 AI 的应对（围棋按历史重放）。
- **认输 / 停一手**：停一手只在下围棋时出现；双方连续停一手后按中国规则数子结算。
- **双 AI 对局**：点顶部带「双AI」的入口。此时你只观战，可暂停 / 继续；先手固定为 `normal`，后手固定为 `casual`。这种局里点棋盘不会生效，避免插子。
- **接续对局**：页面打开时会读取 `/api/latest`，自动接上最近一盘；有对局时每 1.2 秒轮询一次状态，插件或另一个标签页落子也会同步显示。

### 棋力档

`normal` 与 `casual` 在 `style` / `style1` / `style2` 字段中使用；界面在五子棋、象棋、围棋的人机对局中显示档位选择（双 AI 局档位固定，不显示选择器）。

| 值 | 名称 | 五子棋 | 象棋 | 围棋 | 军棋 |
|---|---|---|---|---|---|
| `normal` | 标准 | 迭代加深 negamax + alpha-beta，时间越多越强 | 迭代加深 alpha-beta，时间越多越强 | MCTS 用满时间预算 | 限时 alpha-beta 搜索 |
| `casual` | 休闲 | 只看一步得失，前三里挑一个，15% 随机 | 只看一步得失，前三里挑一个，15% 随机，不吃思考时间 | 只用 30% 时间预算，随机性更大 | 目前未区分，与标准档相同 |

「双 AI」对局固定为 `style1=normal`、`style2=casual`。人机对弈时 AI（后手）使用 `style` 字段。

## 各棋种规则说明

### 五子棋

- 15×15 默认棋盘，可通过 `size` 参数设为 9–19 路；无禁手。
- 横 / 竖 / 斜任意方向连成 5 子即胜；下满为和棋。
- AI：候选点取已有棋子周围 2 格内的空位，按进攻分 + 防守分排序，在时间预算内做迭代加深 negamax + alpha-beta。

### 中国象棋

- 9 列 × 10 行；红方在下（y = 7..9）先手，黑方在上（y = 0..2）。
- 完整走法生成：马腿、象眼、炮架、过河兵、九宫、将帅照面；支持将军 / 将死 / 困毙判定与悔棋。
- AI：alpha-beta 迭代加深，标准档在时间预算内逐层加深。

### 军棋（陆战棋）

- 5 列 × 12 行；红方在下方（y = 6..11）先手，黑方在上方（y = 0..5）。
- 包含：铁路直行、工兵拐弯、行营内不可被吃、大本营内棋子不可移动、地雷只可被工兵挖、炸弹同归于尽、夺旗判胜、无子可动判负。
- 布阵：军旗只能放在大本营，地雷只能放在最后两排，炸弹不能放在第一排。
- **明棋**：双方棋子都可见。**暗棋**：`hidden=true` 或界面勾选「军棋暗棋」；对方的子盖着（`？`），发生碰撞时双方看清那一格，已经看破的棋子在移动后仍被记住。
- 两处规则简化：前沿（第 5、6 行之间）五列都能通行，没有「只走三口」的限制；没有「司令阵亡亮军旗」这类规则。

> **公平性说明**：军棋暗棋模式下，AI 的引擎仍然会读取**真实棋盘**来决定走法（相当于能看到盖着的棋子）。目前没有实现基于概率的信念追踪，所以暗棋不是信息公平的对局；想公平对弈请玩明棋。

### 围棋

- 默认 19 路，也支持 13 / 9 路；中国规则（数子法），贴目默认 6.5。
- 实现提子、禁入点（自杀）、简单劫、停一手、双停终局结算；棋盘按标准画星位和 A–T（跳过 I）坐标。
- AI：纯 Python 的蒙特卡洛树搜索（UCT + 随机模拟），不依赖任何外部引擎。
- 9 路在几秒预算内能下出像样的棋；19 路也能下，但同一时间搜得浅、棋力一般。想要更强的 19 路棋力需要接入外部引擎，本项目没有这样做。
- 「停一手」只在下围棋时出现；双方都停一手即按数子结账。

## HTTP API

服务同时提供静态页面与 JSON API，全部使用 `application/json` 返回；错误格式为 `{"error": "..."}`（400 / 404 / 500）。

```bash
# 开一盘象棋（你执红先手）
curl -s -X POST http://127.0.0.1:8770/api/new \
  -H "Content-Type: application/json" \
  -d '{"game":"xiangqi","think_ms":1500}'

# 你走「炮二平五」，然后让 AI 应一手
curl -s -X POST http://127.0.0.1:8770/api/move \
  -H "Content-Type: application/json" -d '{"id":"<id>","move":[1,7,4,7]}'
curl -s -X POST http://127.0.0.1:8770/api/ai \
  -H "Content-Type: application/json" -d '{"id":"<id>"}'
```

### 接口列表

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/catalog` | 可用棋种：`{"games":[{"key","title","ready"}]}` |
| GET | `/api/latest` | 最近一盘的状态（页面打开时接续用） |
| GET | `/api/state?id=<id>` | 指定对局的状态 |
| GET | `/api/legal?id=<id>` | 当前这方的全部合法走法：`{"to_play":1,"moves":[...]}` |
| GET | `/api/sessions` | 内存中的对局摘要列表 |
| POST | `/api/new` | 新开一盘；返回状态（含 `id`） |
| POST | `/api/move` | 落子：`{"id","x","y"}`（五子棋 / 围棋）、`{"id","move":[fx,fy,tx,ty]}`（象棋 / 军棋）、`{"id","pass":true}`（围棋）。**不会自动让 AI 应手**，由调用方接着调 `/api/ai`（浏览器与插件都是这么做的） |
| POST | `/api/ai` | 让 AI 走一步；仅在 `to_play == 2` 时可用，返回状态 + `move` + `elapsed_ms` |
| POST | `/api/step` | 双 AI 模式走一步：谁该走谁走（1→`style1`，2→`style2`），返回状态 + `move` / `side` / `style_used` / `elapsed_ms` |
| POST | `/api/config` | 调整对局设置：`think_ms`、`autoplay`、`auto`、`pace_ms`、`style` / `style1` / `style2` |
| POST | `/api/undo` | 悔棋：`{"id","steps":2}`（默认 2 步）；围棋按历史重放 |
| POST | `/api/resign` | 认输：`{"id","player":1}` 或 `2`；对手获胜 |

### `POST /api/new` 请求字段

| 字段 | 默认 | 说明 |
|---|---|---|
| `game` | `gomoku` | `gomoku` / `xiangqi` / `junqi` / `go` |
| `think_ms` | `1500` | AI 每步思考上限（毫秒） |
| `pace_ms` | `7000` | `normal` 档想完后额外停顿（0–30000，毫秒） |
| `autoplay` | `true` | 为 `false` 时浏览器落子后不会自动叫 AI（插件自己控制 AI 落子时用） |
| `auto` | `false` | 双 AI 对局开关 |
| `style` | `normal` | AI 棋力档：`normal` / `casual` |
| `style1` / `style2` | 同 `style` | 先手 / 后手的棋力档（双 AI 模式用） |
| `ephemeral` | `false` | 为 `true` 时不进「最近这盘」、不落盘（测试用） |
| `hidden` | `false` | 仅军棋：是否暗棋 |
| `seed` | 随机 | 仅军棋：布阵随机种子 |
| `size` | 按棋种 | 五子棋 9–19；围棋 9 / 13 / 19 |
| `komi` | `6.5` | 仅围棋：贴目 |

`/api/config` 中 `think_ms` 限制在 50–120000，`pace_ms` 限制在 0–30000；未知的 `style` 值会被忽略。

### 状态与坐标

状态 JSON 的通用字段：`id`、`game`、`title`、`width`、`height`、`board`、`to_play`、`winner`（`1` / `2` / `0` 和棋 / `null` 未结束）、`last_move`、`history`、`over`、`think_ms`、`autoplay`、`auto`、`style`、`style1`、`style2`、`pace_ms`、`ai_avg_ms`；各棋种另有 `in_check`、`hidden`、`komi`、`captured`、`ko`、`score` 等字段。

- 坐标：`x` 为列（左→右），`y` 为行（上→下），都从 0 开始。
- 五子棋 / 围棋：走法与 `board[y][x]` 用 `[x, y]`；`1` 黑、`2` 白、`0` 空。
- 象棋：走法 `[from_x, from_y, to_x, to_y]`；`board[y][x]` 为带符号整数，`+1..+7` 红方（帅仕相马车炮兵），`-1..-7` 黑方（将士象马车炮卒）。
- 军棋：走法 `[from_x, from_y, to_x, to_y]`；`board[y][x]` 为 `±1..±12`（司令…军旗）；暗棋视角下未知的敌方棋子为 `±88`，`GET /api/state` 返回先手方（玩家）视角。
- 围棋：`history` 里可能有 `{"pass": true, ...}` 与终局结算记录；`ko` 为当前劫点。

> 说明：`/api/move`、`/api/state` 均**没有鉴权**。这是为本地单机使用设计的；如需多人或公网部署，请自行加反向代理与认证。

## AstrBot 插件

`astrbot_plugin/` 是一个 AstrBot Star 插件（注册名 `qipan_bridge`），把本机棋盘服务接到 AstrBot 的 LLM 工具上：AI 可以开局、看盘、落子、停一手、认输，也可以调整思考时间与棋力档。插件本身只用 Python 标准库做 HTTP，不需要额外安装包（AstrBot 本身除外）。详细说明见 [astrbot_plugin/README.md](astrbot_plugin/README.md)。

### 安装

1. 先启动棋盘服务：`python server.py`。
2. 把 `astrbot_plugin/` 目录放到 AstrBot 的插件目录（可按 AstrBot 版本要求改名为 `qipan_bridge`），或按你所用 AstrBot 版本支持的方式上传插件 zip 后重载。
3. 如需改服务地址或默认参数，编辑 `astrbot_plugin/config.json`。

```json
{
  "server": "http://127.0.0.1:8770",
  "think_ms": 1500,
  "pace_ms": 7000,
  "style": "normal"
}
```

`state.json` 是插件运行时自动生成的本地状态文件，已在 `.gitignore` 中忽略。

### LLM 工具

| 工具 | 作用 |
|---|---|
| `chess_new` | 开一盘：`game`（gomoku / xiangqi / junqi / go）、`think_ms`、`hidden`（军棋暗棋）、`vs`（`human` 玩家自己对下，默认；`auto` 两个 AI 对下）、`ephemeral`（测试局不落盘） |
| `chess_board` | 看当前盘面（文本棋盘 + 轮到谁 / 胜负 / 提子等） |
| `chess_move` | AI 自己落一手：五子棋 / 围棋用 `x`、`y`；象棋 / 军棋用 `from_x`、`from_y`、`to_x`、`to_y` |
| `chess_pass` | 围棋停一手 |
| `chess_resign` | AI 认输 |
| `chess_think` | 调 AI 每步最多想多久（0.2–120 秒） |
| `chess_pace` | 调 AI 想好后到落子前的停顿（0–30 秒） |
| `chess_style` | 换棋力档：`normal`（标准）/ `casual`（休闲） |

手打命令：`/chess` 看当前盘面；`/chess gomoku|xiangqi|junqi|go` 直接开一盘（玩家对 AI）。

插件看盘以 `/api/latest` 为准：玩家在浏览器里换了一盘，插件会自动跟到新局。

## 测试

测试是普通 Python 脚本（不需要 pytest），从仓库根目录运行。

| 脚本 | 内容 | 需要先起服务 |
|---|---|---|
| `python tests/smoke.py` | 五子棋规则、胜负、悔棋、AI 堵四 / 成五、用时 | 否 |
| `python tests/xiangqi_smoke.py` | 象棋走法、炮 / 马 / 象、照面、吃将、悔棋、AI | 否 |
| `python tests/junqi_smoke.py` | 军棋布阵、吃子表、铁路、行营、夺旗、悔棋、AI | 否 |
| `python tests/hidden_smoke.py` | 军棋暗棋：盖子、碰撞翻面、记忆跟随、AI | 否 |
| `python tests/go_smoke.py` | 围棋提子、自杀、劫、数子、双停、AI、整盘 | 否 |
| `python tests/auto_smoke.py` | 双 AI 对局：三种棋轮换、档位交替 | 是（默认 8770） |
| `python tests/acceptance.py` | 端到端：四种棋 + 暗棋、轮次保护、切档与思考时间 | 是（默认 8770） |
| `python tests/plugin_smoke.py` | 用假 AstrBot 模块拉起插件，真连本机服务 | 是（默认 8770） |
| `python tests/plugin_latest_smoke.py` | 换盘回归：插件跟随 `/api/latest` | 否（自起 8771 临时服务与临时数据目录） |
| `python tests/casual_match.py` | 强度对照：标准档 vs 休闲档（120 手，约需 1–2 分钟） | 否 |

起服务再跑集成测试：

```bash
python server.py                                  # 终端 A
python tests/auto_smoke.py                        # 终端 B
python tests/acceptance.py
python tests/plugin_smoke.py
```

`auto_smoke.py` / `acceptance.py` / `plugin_latest_smoke.py` 使用 `ephemeral` 对局或临时数据目录，不会污染正式存档。`casual_match.py` 是带随机性的强度对照脚本，偶尔可能因随机波动而达不到阈值；它不属于必跑的冒烟测试。

当前版本在 Python 3.12 上已通过以下脚本：`smoke`、`xiangqi_smoke`、`junqi_smoke`、`hidden_smoke`、`go_smoke`、`auto_smoke`、`acceptance`、`plugin_smoke`、`plugin_latest_smoke`、`casual_match`。

## 项目结构

```
qipan/
├─ server.py                  HTTP 服务 + 会话管理 + 存盘（标准库）
├─ games/
│  ├─ __init__.py             棋种注册表
│  ├─ base.py                 通用接口：棋盘、手番、悔棋、序列化、计时器
│  ├─ gomoku.py               五子棋（negamax + alpha-beta）
│  ├─ xiangqi.py              象棋（alpha-beta；normal / casual 档）
│  ├─ junqi.py                军棋（明棋 / 暗棋，alpha-beta）
│  └─ go.py                   围棋（MCTS / UCT）
├─ web/
│  ├─ index.html              页面骨架
│  ├─ app.js                  Canvas 绘制 + 交互 + 轮询（无框架）
│  └─ style.css               样式
├─ astrbot_plugin/
│  ├─ main.py                 AstrBot Star 插件
│  ├─ metadata.yaml           插件元数据
│  ├─ config.json             插件配置
│  └─ README.md               插件说明
├─ tests/                     冒烟 / 集成 / 插件 / 强度测试
├─ docs/screenshots/          README 截图（由当前版本生成）
├─ README.md
├─ LICENSE
└─ .gitignore
```

## 设计约定

- 棋子：`0` 空、`1` 先手 / 黑（象棋、军棋为红）、`2` 后手 / 白（象棋、军棋为黑）。
- AI 的 `think_ms` 是**上限**：迭代加深 / MCTS 超时就交最后完成的层或当前结果。
- 规则判定全在服务端，前端只负责画和响应点击。
- 核心服务不使用任何第三方 Python 包；前端没有构建工具，也不需要联网加载资源。
- 只有非 `ephemeral` 的对局会写入 `data/sessions.json`（默认每 3 秒 + 进程退出时刷盘）；`data/` 不进版本库。

## 隐私与数据

- 没有遥测、统计、外部请求或账号体系；所有对局数据只保存在本机 `data/sessions.json`（或 `QIPAN_DATA_DIR`）。
- `.gitignore` 已忽略 `data/`、`astrbot_plugin/state.json` 等运行数据；向仓库提交时请勿带上本机对局记录、环境变量文件或日志。
- 服务默认只监听 `127.0.0.1`，且没有鉴权；不要直接暴露到公网。

## 已知限制

- 军棋暗棋的 AI 会读取真实棋盘（见上文「公平性说明」）。
- 围棋 19 路使用纯 Python MCTS，搜索深度有限；9 路体验更好。
- 军棋规则做了两处简化（见上文）；暗棋目前只做了「看破后记住位置」的简单信息集，没有信念推理。
- 军棋的 `casual` 档尚未单独实现，效果与 `normal` 相同。
- 无登录、无多房间、无观战权限控制；适合本机或可信内网使用。

## 许可与第三方代码

本项目以 **MITNC-1.0（MIT + NO CLAUDE）** 发布，全文见 [LICENSE](LICENSE)。许可正文来自 [the-shop/mitnc](https://github.com/the-shop/mitnc) 的 MITNC-1.0（Copyright 已改为本项目权利人）。

对普通个人、团队和公司，它保留 MIT 式的使用、修改、分发与商用自由；**Anthropic 及其关联方、Claude / Claude Code / ClaudeBot 等排除方不获得任何授权**，也不得抓取、训练、评测或使用本项目。因此它属于 source-available 许可，不是 OSI 认证的开源许可证。

- 所有棋类规则与 AI 都在本仓库内用 Python 标准库自行实现。
- **不包含、也不依赖任何第三方棋类引擎**；没有打包任何第三方二进制或 GPL 代码。
- 界面字体使用操作系统自带字体（如 Microsoft YaHei、KaiTi），不随仓库分发字体文件。

## English (short)

**qipan** is a local, browser-based board-game app: Gomoku, Xiangqi (Chinese chess),
Junqi (Land Battle Chess, visible and hidden modes) and Go (9/13/19, MCTS).
Play against the built-in AI or watch two AIs play; every engine is implemented in this
repository with the Python standard library only. The frontend is vanilla JavaScript and
Canvas with no build step. Run `python server.py` and open <http://127.0.0.1:8770/>.
An AstrBot plugin in `astrbot_plugin/` exposes the board as LLM tools, and plain-script
tests live under `tests/`.

Note: in Junqi hidden mode the AI still reads the true board, so the mode is not
information-fair. No third-party chess engine is bundled. Source-available under
MITNC-1.0 (MIT + NO CLAUDE); not OSI open source.
