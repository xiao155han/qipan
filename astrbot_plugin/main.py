# -*- coding: utf-8 -*-
"""棋桌桥：把本机上的棋盘服务接到 AstrBot 的 LLM 工具上。

玩家在浏览器里看盘、落子，也可以让 AstrBot 里的 AI 通过工具落子；
棋子由棋盘服务落在盘上，不发截图。

依赖：本机跑着 qipan 服务（默认 http://127.0.0.1:8770）。只用标准库做 HTTP，
不需要额外的 Python 包（AstrBot 本身除外）。
"""

import asyncio
import json
import os
import urllib.error
import urllib.request

from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, register

PLUGIN_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(PLUGIN_DIR, "config.json")
STATE_FILE = os.path.join(PLUGIN_DIR, "state.json")

GAMES = {"gomoku": "五子棋", "xiangqi": "象棋", "junqi": "军棋", "go": "围棋"}
STYLES = {"normal": "标准", "casual": "休闲"}

XQ = {
    1: {1: "帅", 2: "仕", 3: "相", 4: "马", 5: "车", 6: "炮", 7: "兵"},
    2: {1: "将", 2: "士", 3: "象", 4: "马", 5: "车", 6: "炮", 7: "卒"},
}
JQ = {
    1: "司令", 2: "军长", 3: "师长", 4: "旅长", 5: "团长", 6: "营长",
    7: "连长", 8: "排长", 9: "工兵", 10: "地雷", 11: "炸弹", 12: "军旗",
}


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _save(path, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
    except Exception as e:  # noqa: BLE001
        logger.warning("qipan: 写 %s 失败: %s", path, e)


def _sym(v: int, game: str) -> str:
    if game == "gomoku":
        return "●" if v == 1 else "○"
    if game == "go":
        return "X" if v == 1 else "O"
    return "?"


@register("qipan_bridge", "qipan contributors", "本地棋盘：开局、落子、思考时间与棋力档", "1.1.0")
class QipanBridge(Star):
    def __init__(self, context: Context):
        super().__init__(context)
        cfg = _load(CONFIG_FILE, {})
        self.server = str(cfg.get("server", "http://127.0.0.1:8770")).rstrip("/")
        self.think_ms = int(cfg.get("think_ms", 1500))
        self.pace_ms = int(cfg.get("pace_ms", 7000))
        self.style = str(cfg.get("style", "normal"))
        self.state = _load(STATE_FILE, {})
        logger.info("qipan_bridge 已加载：%s，思考 %dms，想完再停 %dms，档位 %s",
                    self.server, self.think_ms, self.pace_ms, self.style)

    # ---------------- HTTP ----------------
    async def _api(self, path: str, body=None):
        return await asyncio.to_thread(self._api_sync, path, body)

    def _api_sync(self, path: str, body=None):
        url = self.server + path
        try:
            if body is None:
                req = urllib.request.Request(url, method="GET")
            else:
                req = urllib.request.Request(
                    url, data=json.dumps(body).encode("utf-8"), method="POST")
                req.add_header("Content-Type", "application/json")
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            # 服务端故意返回的 4xx/5xx 里通常带着 JSON 错误信息
            try:
                return json.loads(e.read().decode("utf-8"))
            except Exception:
                return {"error": f"棋盘服务返回 {e.code}：{e.reason}"}
        except Exception as e:  # noqa: BLE001
            return {"error": f"连不上棋盘服务（{self.server}）：{e}"}

    async def _state(self):
        # 以"桌上正在下那盘"为准：玩家那边一开新局，这里立刻跟着换
        latest = await self._api("/api/latest")
        if isinstance(latest, dict) and not latest.get("error") and latest.get("id"):
            self.state = {"id": latest["id"], "game": latest.get("game", "")}
            _save(STATE_FILE, self.state)
            return latest
        # 服务上没有"最近这盘"时，退回自己手里那个 id
        sid = self.state.get("id")
        if sid:
            st = await self._api(f"/api/state?id={sid}")
            if not (isinstance(st, dict) and st.get("error")):
                return st
            self.state.pop("id", None)
            _save(STATE_FILE, self.state)
        return {"error": "现在没有开着的棋局。说一声「开一盘象棋」就行。"}

    # ---------------- 文本棋盘 ----------------
    def _render(self, st: dict) -> str:
        game = st.get("game", "")
        board = st.get("board") or []
        if not board:
            return "（空盘）"
        lines = []
        if game in ("gomoku", "go"):
            n = st.get("width", 15)
            head = "   " + " ".join(chr(ord("A") + i) for i in range(n))
            lines.append(head)
            for i, row in enumerate(board):
                cells = " ".join(_sym(v, game) if v else "·" for v in row)
                lines.append(f"{i + 1:2d} {cells}")
        elif game == "xiangqi":
            for row in board:
                cells = [XQ[1 if v > 0 else 2][abs(v)] if v else "・" for v in row]
                lines.append(" ".join(cells))
        elif game == "junqi":
            for row in board:
                cells = []
                for v in row:
                    if v == 0:
                        cells.append("　　　")
                    elif abs(v) == 88:
                        cells.append("黑？？？" if v < 0 else "红？？？")
                    else:
                        cells.append(("红" if v > 0 else "黑") + JQ[abs(v)])
                lines.append("".join(cells))
        return "\n".join(lines)

    def _summary(self, st: dict) -> str:
        game = st.get("game", "")
        title = GAMES.get(game, "棋")
        auto = bool(st.get("auto"))
        n1, n2 = ("AI 甲", "AI 乙") if auto else ("玩家", "AI")
        if st.get("winner") is not None:
            w = st.get("winner")
            who = f"{n1}赢了" if w == 1 else (f"{n2}赢了" if w == 2 else "和棋")
            return f"{title}：{who}" + ("（两个 AI 自动下的那盘）" if auto else "")
        turn = st.get("to_play")
        who = n1 if turn == 1 else n2
        extra = ""
        if game == "xiangqi" and st.get("in_check"):
            extra = "（将军）"
        if game == "go":
            cap = st.get("captured") or {}
            extra = f"（提子 {n1}{cap.get(1, 0)} {n2}{cap.get(2, 0)}）"
        style = STYLES.get(st.get("style", "normal"), "")
        tail = f" · {style}" if game == "xiangqi" and not auto else ""
        return f"{title}：轮到{who}{extra}{tail}"

    # ---------------- 工具 ----------------
    @filter.llm_tool(name="chess_new")
    async def chess_new(self, event: AstrMessageEvent, game: str = "gomoku", think_ms: int = 0,
                        hidden: bool = False, vs: str = "human", ephemeral: bool = False):
        """开一盘新棋。玩家说要下棋时用这个，盘会开在浏览器里。

        Args:
            game(string): 棋种，可选 gomoku（五子棋）/ xiangqi（象棋）/ junqi（军棋）/ go（围棋）
            think_ms(number): 这一盘 AI 每步最多想多久（毫秒）。不填就用默认值
            hidden(boolean): 军棋是否暗棋（看不见对方的子，碰一次才翻面）。别的棋种忽略
            vs(string): 对手是谁。human＝玩家自己下（默认）；auto＝两个 AI 自己对下（玩家只看）
            ephemeral(boolean): 只是试一下、不算正式对局时填 true（不进“最近这盘”，也不存盘）
        """
        g = (game or "gomoku").strip().lower()
        if g not in GAMES:
            return f"没有「{game}」这种棋，能下的是：五子棋、象棋、军棋、围棋。"
        ms = int(think_ms) if think_ms else self.think_ms
        auto = (vs or "").strip().lower() in ("auto", "ai", "two-ai")
        body = {"game": g, "think_ms": ms, "autoplay": not auto, "style": self.style,
                "pace_ms": self.pace_ms, "ephemeral": bool(ephemeral)}
        if auto:
            body.update({"auto": True, "style1": "normal", "style2": "casual"})
        if g == "junqi":
            body["hidden"] = bool(hidden)
        st = await self._api("/api/new", body)
        if st.get("error"):
            return st["error"]
        self.state = {"id": st.get("id"), "game": g}
        _save(STATE_FILE, self.state)
        if auto:
            return ("开了盘" + GAMES[g] + "，AI 甲先手、AI 乙后手，两个 AI 自己走。"
                    "玩家在浏览器里打开棋盘就能看，能暂停。")
        mode = "暗棋" if (g == "junqi" and hidden) else ""
        return f"开了盘{GAMES[g]}{mode}，玩家执黑先手。\n{self._render(st)}\n{self._summary(st)}"

    @filter.llm_tool(name="chess_board")
    async def chess_board(self, event: AstrMessageEvent):
        """看现在这盘棋的盘面。想知道下到哪儿了、轮到谁时用。"""
        st = await self._state()
        if st.get("error"):
            return st["error"]
        return f"{self._render(st)}\n{self._summary(st)}"

    @filter.llm_tool(name="chess_move")
    async def chess_move(self, event: AstrMessageEvent, x: int = -1, y: int = -1,
                         from_x: int = -1, from_y: int = -1, to_x: int = -1, to_y: int = -1):
        """AI 自己落一手。五子棋/围棋只填 x、y；象棋/军棋填 from_x、from_y、to_x、to_y。

        Args:
            x(number): 五子棋/围棋的列，从 0 开始
            y(number): 五子棋/围棋的行，从 0 开始
            from_x(number): 象棋/军棋起点列
            from_y(number): 象棋/军棋起点行
            to_x(number): 象棋/军棋终点列
            to_y(number): 象棋/军棋终点行
        """
        st = await self._state()
        if st.get("error"):
            return st["error"]
        if st.get("auto"):
            return "这盘是两个 AI 自动下的，不用手动落子——浏览器开着它就会自己走。"
        if st.get("to_play") != 2:
            return "现在不是 AI 这一手。"
        if st.get("game") in ("gomoku", "go"):
            if x < 0 or y < 0:
                return "缺坐标：要给 x 和 y。"
            body = {"id": st["id"], "x": int(x), "y": int(y)}
        else:
            if min(from_x, from_y, to_x, to_y) < 0:
                return "缺坐标：要给 from_x/from_y/to_x/to_y。"
            body = {"id": st["id"], "move": [int(from_x), int(from_y), int(to_x), int(to_y)]}
        out = await self._api("/api/move", body)
        if out.get("error"):
            return f"这一步走不了：{out['error']}"
        if out.get("to_play") == 2 and out.get("winner") is None and out.get("autoplay") is False:
            out = await self._api("/api/ai", {"id": st["id"]}) or out
        return f"落子完成。\n{self._render(out)}\n{self._summary(out)}"

    @filter.llm_tool(name="chess_pass")
    async def chess_pass(self, event: AstrMessageEvent):
        """围棋停一手。别在还能下的时候随便停。"""
        st = await self._state()
        if st.get("error"):
            return st["error"]
        if st.get("game") != "go":
            return "只有围棋能停一手。"
        out = await self._api("/api/move", {"id": st["id"], "pass": True})
        if out.get("error"):
            return out["error"]
        return f"AI 停了一手。\n{self._summary(out)}"

    @filter.llm_tool(name="chess_resign")
    async def chess_resign(self, event: AstrMessageEvent):
        """AI 认输。"""
        st = await self._state()
        if st.get("error"):
            return st["error"]
        out = await self._api("/api/resign", {"id": st["id"], "player": 2})
        if out.get("error"):
            return out["error"]
        return f"AI 认输了。{self._summary(out)}"

    @filter.llm_tool(name="chess_think")
    async def chess_think(self, event: AstrMessageEvent, seconds: float = 1.5):
        """调 AI 下一步棋最多想多久。玩家觉得下得太快/太慢时用。

        Args:
            seconds(number): 最多想几秒，0.2 到 120 之间
        """
        ms = max(200, min(120000, int(float(seconds) * 1000)))
        self.think_ms = ms
        cfg = _load(CONFIG_FILE, {})
        cfg["think_ms"] = ms
        _save(CONFIG_FILE, cfg)
        st = await self._state()
        if not st.get("error"):
            await self._api("/api/config", {"id": st["id"], "think_ms": ms})
        return f"好，以后每步最多想 {ms / 1000:.1f} 秒。"

    @filter.llm_tool(name="chess_pace")
    async def chess_pace(self, event: AstrMessageEvent, seconds: float = 7):
        """调 AI「想好之后、落子之前」要停多久。玩家觉得下得太快/太慢时用。

        Args:
            seconds(number): 停几秒，0 到 30 之间。0 就是想到就落
        """
        ms = max(0, min(30000, int(float(seconds) * 1000)))
        self.pace_ms = ms
        cfg = _load(CONFIG_FILE, {})
        cfg["pace_ms"] = ms
        _save(CONFIG_FILE, cfg)
        st = await self._state()
        if not st.get("error"):
            await self._api("/api/config", {"id": st["id"], "pace_ms": ms})
        if ms == 0:
            return "好，想到就落，不再拖。"
        return f"好，以后想好了再停 {ms / 1000:.1f} 秒才落子。"

    @filter.llm_tool(name="chess_style")
    async def chess_style(self, event: AstrMessageEvent, style: str = "normal"):
        """换棋力档位。玩家想要休闲一点或标准强度时用。

        Args:
            style(string): normal 标准（给的时间越多越强）/ casual 休闲（固定强度，偶尔随手）
        """
        s = (style or "normal").strip().lower()
        if s not in STYLES:
            return "只有两档：normal（标准）、casual（休闲）。"
        self.style = s
        cfg = _load(CONFIG_FILE, {})
        cfg["style"] = s
        _save(CONFIG_FILE, cfg)
        st = await self._state()
        if not st.get("error"):
            await self._api("/api/config", {"id": st["id"], "style": s})
        note = {
            "casual": "休闲档固定强度、不看思考时间，还会偶尔随手下一手。",
        }.get(s, "")
        return f"换成{STYLES[s]}了。{note}"

    # ---------------- 手打命令 ----------------
    @filter.command("chess")
    async def chess_cmd(self, event: AstrMessageEvent, arg: str = ""):
        """手打：/chess gomoku|xiangqi|junqi|go，或 /chess（看盘）"""
        a = (arg or "").strip().lower()
        if not a:
            st = await self._state()
            if st.get("error"):
                yield event.plain_result(st["error"])
                return
            yield event.plain_result(f"{self._render(st)}\n{self._summary(st)}")
            return
        if a not in GAMES:
            yield event.plain_result("能下的是：gomoku / xiangqi / junqi / go")
            return
        st = await self._api("/api/new", {
            "game": a, "think_ms": self.think_ms, "autoplay": True, "style": self.style,
        })
        if st.get("error"):
            yield event.plain_result(st["error"])
            return
        self.state = {"id": st.get("id"), "game": a}
        _save(STATE_FILE, self.state)
        yield event.plain_result(f"开了盘{GAMES[a]}。\n{self._render(st)}")
