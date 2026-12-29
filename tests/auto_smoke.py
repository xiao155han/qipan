# -*- coding: utf-8 -*-
"""双 AI 对局测试：五子棋 / 象棋 / 围棋 各跑一段，确认先手＝标准、后手＝休闲轮着走。

跑： python tests/auto_smoke.py
"""

import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://127.0.0.1:8770"


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


for game in ("gomoku", "xiangqi", "go"):
    st = post("/api/new", {"game": game, "think_ms": 250, "pace_ms": 0,
                           "auto": True, "style1": "normal", "style2": "casual", "ephemeral": True})
    check(st.get("auto") is True and st.get("style1") == "normal" and st.get("style2") == "casual",
          f"{game}: 建了一盘双 AI 局")
    sides, styles = [], []
    for _ in range(6):
        r = post("/api/step", {"id": st["id"]})
        if r.get("winner") is not None:
            break
        sides.append(r.get("side"))
        styles.append(r.get("style_used"))
        st = r
    check(sides == [1, 2, 1, 2, 1, 2][:len(sides)], f"{game}: 红黑交替 {sides}")
    check(styles == (["normal", "casual"] * 3)[:len(styles)], f"{game}: 档位交替 {styles}")
    check(len(st.get("history", [])) == len(sides), f"{game}: 步数对得上")
    print()
