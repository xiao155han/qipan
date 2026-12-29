# -*- coding: utf-8 -*-
"""棋盘 HTTP 服务：零第三方依赖（只用 Python 标准库）。

跑起来：
    python server.py                  # 默认 http://127.0.0.1:8770
    python server.py --port 9000
    python server.py --host 0.0.0.0 --port 8770

接口（JSON）：
    GET  /api/catalog                     有哪些棋可以下
    POST /api/new      {"game":"gomoku","think_ms":1500}
    GET  /api/state?id=<id>
    POST /api/move     {"id":..,"x":..,"y":..}
    POST /api/ai       {"id":..}          让 AI 走一步，返回这一步和用时
    POST /api/config   {"id":..,"think_ms":..}
    POST /api/resign   {"id":..}
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from games import catalog, create
from games.base import MoveError

ROOT = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(ROOT, "web")

_sessions: dict[str, dict] = {}
_last_id: str | None = None
_lock = threading.Lock()


# 棋力档：normal＝标准（越给时间越强），casual＝休闲（固定强度）
STYLES = ("normal", "casual")


def _new_session(body: dict) -> dict:
    game_key = body.get("game", "gomoku")
    opts = {k: v for k, v in body.items()
            if k not in ("game", "think_ms", "autoplay", "style", "style1", "style2",
                         "auto", "pace_ms", "ephemeral")}
    g = create(game_key, **opts)
    sid = uuid.uuid4().hex[:10]

    def pick(v, fallback="normal"):
        v = str(v or fallback).lower()
        return v if v in STYLES else fallback

    style = pick(body.get("style"))
    style1 = pick(body.get("style1"), style)    # 先手方的棋力档（也可能是 AI 在下）
    style2 = pick(body.get("style2"), style)    # 后手方的棋力档
    sess = {
        "id": sid,
        "game": game_key,
        "inst": g,
        "think_ms": int(body.get("think_ms", 1500)),
        "pace_ms": max(0, min(30000, int(body.get("pace_ms", 7000)))),  # 想完再等多久才落子
        "autoplay": bool(body.get("autoplay", True)),
        "auto": bool(body.get("auto", False)),   # 两个 AI 自己下，玩家只看
        "style": style,
        "style1": style1,
        "style2": style2,
        "created": time.time(),
        "ai_ms": 0.0,
        "ai_moves": 0,
        "ephemeral": bool(body.get("ephemeral", False)),   # 测试局：不进“最近这盘”，也不落盘
    }
    with _lock:
        _sessions[sid] = sess
        global _last_id
        if not sess["ephemeral"]:
            _last_id = sid
    if not sess["ephemeral"]:
        _dump()
    return sess


def _state(sess: dict) -> dict:
    st = sess["inst"].to_state(viewer=1)   # 浏览器永远是先手方（玩家）的视角
    st.update(
        {
            "id": sess["id"],
            "game": sess["game"],
            "think_ms": sess["think_ms"],
            "autoplay": sess["autoplay"],
            "auto": sess.get("auto", False),
            "style": sess.get("style", "normal"),
            "style1": sess.get("style1", "normal"),
            "style2": sess.get("style2", "normal"),
            "pace_ms": sess.get("pace_ms", 7000),
            "ai_avg_ms": round(sess["ai_ms"] / sess["ai_moves"], 1) if sess["ai_moves"] else 0,
        }
    )
    return st


# ---------------- 落盘：重启也别把棋局弄丢 ----------------
DATA_DIR = os.environ.get("QIPAN_DATA_DIR") or os.path.join(ROOT, "data")
STORE = os.path.join(DATA_DIR, "sessions.json")


def _opts_of(sess: dict) -> dict:
    inst = sess["inst"]
    if sess["game"] == "junqi":
        return {"hidden": getattr(inst, "hidden", False), "seed": getattr(inst, "seed", None)}
    if sess["game"] == "go":
        return {"size": inst.width, "komi": getattr(inst, "komi", 6.5)}
    if sess["game"] == "gomoku":
        return {"size": inst.width}
    return {}


def _moves_of(inst) -> list:
    out = []
    for h in inst.history:
        if h.get("scored"):
            continue
        if h.get("pass"):
            out.append("pass")
        elif "from" in h:
            out.append([h["from"][0], h["from"][1], h["to"][0], h["to"][1]])
        elif "x" in h:
            out.append([h["x"], h["y"]])
    return out


def _dump() -> None:
    try:
        with _lock:
            items = []
            for s in _sessions.values():
                if s.get("ephemeral"):
                    continue
                items.append({
                    "id": s["id"],
                    "game": s["game"],
                    "opts": _opts_of(s),
                    "moves": _moves_of(s["inst"]),
                    "think_ms": s["think_ms"],
                    "pace_ms": s.get("pace_ms", 7000),
                    "auto": s.get("auto", False),
                    "autoplay": s.get("autoplay", True),
                    "style": s.get("style", "normal"),
                    "style1": s.get("style1", "normal"),
                    "style2": s.get("style2", "normal"),
                    "created": s.get("created", 0),
                    "ai_ms": s.get("ai_ms", 0.0),
                    "ai_moves": s.get("ai_moves", 0),
                })
            payload = {"last": _last_id, "sessions": items}
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = STORE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp, STORE)
    except Exception as e:  # noqa: BLE001
        print("存盘失败:", e)


def _load() -> None:
    global _last_id
    try:
        with open(STORE, encoding="utf-8") as f:
            payload = json.load(f)
    except Exception:
        return
    restored = 0
    for e in payload.get("sessions", []):
        try:
            inst = create(e["game"], **e.get("opts", {}))
            for m in e.get("moves", []):
                inst.apply("pass") if m == "pass" else inst.apply(tuple(m))
        except Exception:
            continue
        sess = {
            "id": e["id"],
            "game": e["game"],
            "inst": inst,
            "think_ms": int(e.get("think_ms", 1500)),
            "pace_ms": int(e.get("pace_ms", 7000)),
            "autoplay": bool(e.get("autoplay", True)),
            "auto": bool(e.get("auto", False)),
            "style": e.get("style", "normal"),
            "style1": e.get("style1", "normal"),
            "style2": e.get("style2", "normal"),
            "created": e.get("created", time.time()),
            "ai_ms": float(e.get("ai_ms", 0.0)),
            "ai_moves": int(e.get("ai_moves", 0)),
        }
        with _lock:
            _sessions[sess["id"]] = sess
        restored += 1
    with _lock:
        _last_id = payload.get("last")
    print(f"恢复了 {restored} 盘棋")


class Handler(BaseHTTPRequestHandler):
    server_version = "Qipan/0.1"

    # ---------- 基础 ----------
    def _send(self, code: int, payload: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, code: int, obj) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def log_message(self, fmt: str, *args) -> None:  # 安静一点
        pass

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        raw = self.rfile.read(n)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _sess(self, sid: str) -> dict | None:
        with _lock:
            return _sessions.get(sid)

    # ---------- 静态页 ----------
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/api/"):
            return self._api_get(path)
        if path in ("/", "/index.html"):
            return self._file("index.html")
        return self._file(path.lstrip("/"))

    def _file(self, rel: str) -> None:
        full = os.path.normpath(os.path.join(WEB, rel))
        if not full.startswith(WEB) or not os.path.isfile(full):
            return self._send(404, b"not found", "text/plain; charset=utf-8")
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)

    def _api_get(self, path: str) -> None:
        q = parse_qs(urlparse(self.path).query)
        if path == "/api/catalog":
            return self._json(200, {"games": catalog()})
        if path == "/api/state":
            sess = self._sess(q.get("id", [""])[0])
            if not sess:
                return self._json(404, {"error": "没有这盘棋"})
            return self._json(200, _state(sess))
        if path == "/api/legal":
            sess = self._sess(q.get("id", [""])[0])
            if not sess:
                return self._json(404, {"error": "没有这盘棋"})
            inst = sess["inst"]
            try:
                moves = [list(m) for m in inst.legal_moves()]
            except Exception:
                moves = []
            return self._json(200, {"to_play": inst.to_play, "moves": moves})
        if path == "/api/latest":
            # 页面打开时先接上最近这盘（插件开的局不能因为刷新就丢了）
            with _lock:
                sid = _last_id
            sess = self._sess(sid) if sid else None
            if not sess:
                return self._json(404, {"error": "还没有开过局"})
            return self._json(200, _state(sess))
        if path == "/api/sessions":
            with _lock:
                return self._json(200, {"sessions": [
                    {"id": s["id"], "game": s["game"], "over": s["inst"].winner is not None,
                     "moves": len(s["inst"].history)} for s in _sessions.values()
                ]})
        return self._json(404, {"error": "没有这个接口"})

    # ---------- 写操作 ----------
    def do_POST(self) -> None:
        path = urlparse(self.path).path
        body = self._body()
        try:
            if path == "/api/new":
                sess = _new_session(body)
                if sess["inst"].to_play == 2:  # 先手方是 AI 时直接让它走一步
                    self._ai_once(sess)
                return self._json(200, _state(sess))

            if path == "/api/move":
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                inst = sess["inst"]
                if body.get("pass"):
                    inst.apply("pass")
                elif "move" in body:
                    inst.apply(tuple(int(v) for v in body["move"]))
                else:
                    inst.apply((int(body["x"]), int(body["y"])))
                return self._json(200, _state(sess))

            if path == "/api/step":
                # 谁该走就让谁走：两个 AI 自己下的模式用这个
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                inst = sess["inst"]
                if inst.winner is not None:
                    return self._json(200, _state(sess))
                side = inst.to_play
                style = sess["style1"] if side == 1 else sess["style2"]
                t0 = time.time()
                mv = inst.choose_move(sess["think_ms"], style)
                ms = (time.time() - t0) * 1000
                if mv is not None:
                    # 标准档：想好了再停一会儿才落子，别太快
                    if style == "normal" and sess.get("pace_ms", 0) > 0:
                        time.sleep(sess["pace_ms"] / 1000)
                    inst.apply(mv)
                sess["ai_ms"] += ms
                sess["ai_moves"] += 1
                out = _state(sess)
                out.update({
                    "move": list(mv) if mv else None,
                    "side": side,
                    "style_used": style,
                    "elapsed_ms": round(ms, 1),
                })
                return self._json(200, out)

            if path == "/api/ai":
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                inst = sess["inst"]
                if inst.winner is None and inst.to_play != 2:
                    return self._json(400, {"error": "现在轮到你走，不是 AI"})
                move, ms = self._ai_once(sess)
                out = _state(sess)
                out.update({"move": list(move) if move else None, "elapsed_ms": round(ms, 1)})
                return self._json(200, out)

            if path == "/api/config":
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                if "think_ms" in body:
                    sess["think_ms"] = max(50, min(120_000, int(body["think_ms"])))
                if "autoplay" in body:
                    sess["autoplay"] = bool(body["autoplay"])
                if "auto" in body:
                    sess["auto"] = bool(body["auto"])
                if "pace_ms" in body:
                    sess["pace_ms"] = max(0, min(30000, int(body["pace_ms"])))
                for key in ("style", "style1", "style2"):
                    if key in body:
                        s = str(body[key]).lower()
                        if s in STYLES:
                            sess[key] = s
                return self._json(200, _state(sess))

            if path == "/api/undo":
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                inst = sess["inst"]
                n = int(body.get("steps", 2))
                for _ in range(max(1, n)):
                    if not inst.undo():
                        break
                return self._json(200, _state(sess))

            if path == "/api/resign":
                sess = self._sess(body.get("id", ""))
                if not sess:
                    return self._json(404, {"error": "没有这盘棋"})
                inst = sess["inst"]
                who = int(body.get("player", 1))
                inst.winner = 2 if who == 1 else 1
                return self._json(200, _state(sess))

            return self._json(404, {"error": "没有这个接口"})
        except MoveError as e:
            return self._json(400, {"error": str(e)})
        except KeyError as e:
            return self._json(400, {"error": f"缺参数 {e}"})
        except Exception as e:  # noqa: BLE001
            return self._json(500, {"error": f"{type(e).__name__}: {e}"})

    # ---------- 内部 ----------
    def _ai_once(self, sess: dict):
        inst = sess["inst"]
        if inst.winner is not None:
            return None, 0.0
        style = sess.get("style", "normal")
        t0 = time.time()
        mv = inst.choose_move(sess["think_ms"], style)
        ms = (time.time() - t0) * 1000
        if mv is not None:
            if style == "normal" and sess.get("pace_ms", 0) > 0:
                time.sleep(sess["pace_ms"] / 1000)
            inst.apply(mv)
        sess["ai_ms"] += ms
        sess["ai_moves"] += 1
        return mv, ms


def _flusher() -> None:
    """每 3 秒把非测试局写一次盘，重启也不丢。"""
    while True:
        time.sleep(3)
        try:
            if any(not s.get("ephemeral") for s in list(_sessions.values())):
                _dump()
        except Exception:
            pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8770)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    _load()
    import atexit
    atexit.register(_dump)
    threading.Thread(target=_flusher, daemon=True).start()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"棋盘服务已启动： http://{args.host}:{args.port}/")
    print("Ctrl+C 停止")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n bye")


if __name__ == "__main__":
    main()
