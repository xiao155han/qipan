# -*- coding: utf-8 -*-
"""结项验证：四种棋各跑一小段，确认服务端 + AI + 档位/时间开关都活着。"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8770"


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode())


def human_move_for(game, sid, given):
    """玩家走一步：给了就用，没给就取第一个合法步。"""
    if given is not None:
        return post("/api/move", {"id": sid, **given})
    legal = get(f"/api/legal?id={sid}")["moves"]
    assert legal, f"{game} 开局没有合法步"
    mv = legal[0]
    body = {"move": mv} if len(mv) == 4 else {"x": mv[0], "y": mv[1]}
    return post("/api/move", {"id": sid, **body})


ok = True
for game, mv in [
    ("gomoku", {"x": 7, "y": 7}),
    ("xiangqi", {"move": [1, 7, 4, 7]}),
    ("junqi", None),
    ("go", {"x": 4, "y": 4}),
]:
    st = post("/api/new", {"game": game, "think_ms": 400, "pace_ms": 0, "ephemeral": True})
    sid = st["id"]
    st = human_move_for(game, sid, mv)
    st = post("/api/ai", {"id": sid})
    back_to_you = st.get("to_play") == 1 or st.get("winner") is not None
    print(f"{game:8s} id={sid} 到 AI→回到玩家={back_to_you} AI 的步={st.get('move')}")
    ok = ok and back_to_you

# 暗棋
st = post("/api/new", {"game": "junqi", "think_ms": 400, "hidden": True, "pace_ms": 0, "ephemeral": True})
sid = st["id"]
unknown = sum(1 for row in st["board"] for v in row if abs(v) == 88)
st = human_move_for("junqi", sid, None)
st = post("/api/ai", {"id": sid})
print(f"junqi暗棋 id={sid} 开局盖着={unknown} AI 走完回到玩家={st.get('to_play') == 1}")
ok = ok and unknown == 25 and st.get("to_play") == 1

# AI 不在该它走的时候抢走
try:
    st2 = post("/api/new", {"game": "gomoku", "think_ms": 300, "pace_ms": 0, "ephemeral": True})
    post("/api/ai", {"id": st2["id"]})
    print("轮次保护 ok=False（AI 抢走了）")
    ok = False
except urllib.error.HTTPError as e:
    print(f"轮次保护 ok=True（{e.code}）")

# 棋力档 + 思考时间
st = post("/api/config", {"id": sid, "style": "casual", "think_ms": 1200})
print(f"切档 style={st.get('style')} 思考={st.get('think_ms')}")
ok = ok and st.get("style") == "casual" and st.get("think_ms") == 1200

print("RESULT:", "PASS" if ok else "FAIL")
