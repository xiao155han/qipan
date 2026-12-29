# qipan_bridge — AstrBot 棋盘插件

把本机的 [qipan](../README.md) 棋盘服务接到 AstrBot 的 LLM 工具上：AI 可以开局、看盘、落子、停一手、认输，也可以调整思考时间与棋力档；玩家在浏览器里看同一盘棋。

- 注册名：`qipan_bridge`
- 依赖：AstrBot（`astrbot.api`）；本机运行着 qipan 服务（默认 `http://127.0.0.1:8770`）
- HTTP 客户端只用 Python 标准库，不需要额外安装 `aiohttp` 等包
- 许可：MIT（同仓库根目录的 `LICENSE`）

## 安装

1. 在仓库根目录启动棋盘服务：

   ```bash
   python server.py
   ```

2. 把本目录 `astrbot_plugin/` 放进 AstrBot 的插件目录，或按你所用 AstrBot 版本支持的方式上传插件后重载。目录名可改为 `qipan_bridge`。
3. 如果棋盘服务不在默认地址，修改 `config.json` 里的 `server`。
4. 在 AstrBot 中重载插件，日志里应看到 `qipan_bridge 已加载：...`。

## 配置 `config.json`

```json
{
  "server": "http://127.0.0.1:8770",
  "think_ms": 1500,
  "pace_ms": 7000,
  "style": "normal"
}
```

| 字段 | 说明 |
|---|---|
| `server` | 棋盘服务地址，默认 `http://127.0.0.1:8770` |
| `think_ms` | 每步思考时间上限（毫秒），默认 1500 |
| `pace_ms` | 想好后到落子前的停顿（毫秒），默认 7000；0 为关闭 |
| `style` | 默认棋力档：`normal`（标准）/ `casual`（休闲） |

`state.json` 是插件运行时自动生成的本地状态文件（记录当前对局 id），无需手工维护，已在 `.gitignore` 中忽略。

## LLM 工具

| 工具 | 参数 | 作用 |
|---|---|---|
| `chess_new` | `game`、`think_ms`、`hidden`、`vs`、`ephemeral` | 开一盘新棋。`game`：`gomoku` / `xiangqi` / `junqi` / `go`；`hidden` 仅军棋暗棋；`vs`：`human`（玩家自己对下，默认）或 `auto`（两个 AI 自己对下，玩家只看）；`ephemeral=true` 为测试局，不进「最近这盘」也不落盘 |
| `chess_board` | — | 看当前盘面（文本棋盘 + 轮到谁 / 胜负 / 提子统计） |
| `chess_move` | `x`、`y` 或 `from_x`、`from_y`、`to_x`、`to_y` | AI 自己落一手。五子棋 / 围棋用 `x`、`y`；象棋 / 军棋用四坐标 |
| `chess_pass` | — | 围棋停一手 |
| `chess_resign` | — | AI 认输 |
| `chess_think` | `seconds`（0.2–120） | 调 AI 每步最多想多久 |
| `chess_pace` | `seconds`（0–30） | 调 AI 想好后到落子前的停顿 |
| `chess_style` | `style`：`normal` / `casual` | 换棋力档（标准 / 休闲） |

手打命令：

- `/chess` — 看当前盘面
- `/chess gomoku|xiangqi|junqi|go` — 直接开一盘（玩家对 AI）

## 行为说明

- 插件看盘以 `GET /api/latest` 为准：玩家在浏览器里换了一盘，插件会自动跟到新局；`/api/latest` 不可用时退回自己记录的会话 id。
- 双 AI 对局（`vs=auto`）固定 `style1=normal`、`style2=casual`，由浏览器轮询 `/api/step` 推进；插件只负责看盘，`chess_move` 在这种局里会被拒绝。
- `chess_style` 修改的档位会写回 `config.json`，并同步到当前对局；对军棋目前没有实际差异。
- 军棋暗棋的 AI 仍会读取真实棋盘（信息不公平），详见根目录 README 的「公平性说明」。
- 棋盘服务没有鉴权，默认只监听本机 `127.0.0.1`；不要把 `server` 指向不可信的公网地址。
