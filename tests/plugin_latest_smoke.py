# -*- coding: utf-8 -*-
"""回归：玩家换了一盘，插件必须跟着换。

之前插件手里攥着旧会话 id，旧盘还在服务里活着，于是一直看着旧的那盘。
现在以 /api/latest 为准。

为了不碰真实数据，这个测试自己起一个 8771 的服务、自己的数据目录。

跑： python tests/plugin_latest_smoke.py
"""

import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGIN_SRC = os.path.join(ROOT, "astrbot_plugin")
PORT = 8771
BASE = f"http://127.0.0.1:{PORT}"


def post(path, body):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def wait_up(timeout=15):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", PORT), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def main():
    workdir = tempfile.mkdtemp(prefix="qipan_latest_")
    datadir = os.path.join(workdir, "data")
    os.makedirs(datadir, exist_ok=True)

    env = dict(os.environ)
    env["QIPAN_DATA_DIR"] = datadir
    env["PYTHONIOENCODING"] = "utf-8"
    srv = subprocess.Popen(
        [sys.executable, os.path.join(ROOT, "server.py"), "--port", str(PORT)],
        env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        check(wait_up(), "临时服务起来了（8771）")

        # 插件副本，指向临时服务
        pdir = os.path.join(workdir, "qipan_bridge")
        os.makedirs(pdir, exist_ok=True)
        for name in ("main.py", "metadata.yaml"):
            shutil.copy2(os.path.join(PLUGIN_SRC, name), os.path.join(pdir, name))
        with open(os.path.join(pdir, "config.json"), "w", encoding="utf-8") as f:
            json.dump({"server": BASE, "think_ms": 500, "pace_ms": 0, "style": "normal"}, f)

        sys.path.insert(0, os.path.join(ROOT, "tests"))
        sys.path.insert(0, pdir)
        import plugin_smoke as ps
        ps.PLUGIN = pdir
        mod = ps.load_plugin()
        p = mod.QipanBridge(None)

        # 第一盘：玩家对 AI
        a = post("/api/new", {"game": "xiangqi", "think_ms": 300, "pace_ms": 0})
        out = asyncio.run(p.chess_board(object()))
        check("象棋" in out, "第一盘看得到")
        check(p.state.get("id") == a["id"], "认的就是第一盘")

        # 认输，然后开第二盘：AI 甲对 AI 乙
        post("/api/resign", {"id": a["id"], "player": 1})
        b = post("/api/new", {"game": "xiangqi", "think_ms": 300, "pace_ms": 0,
                              "auto": True, "style1": "normal", "style2": "casual"})

        out = asyncio.run(p.chess_board(object()))
        check(p.state.get("id") == b["id"], f"换盘之后跟到新局（{b['id']}）")
        check("第 0 手" in out or "轮到" in out, "看到的是新局的盘面")
        print(f"    插件现在的盘：{out.splitlines()[-1]}")
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except Exception:
            srv.kill()
        shutil.rmtree(workdir, ignore_errors=True)

    print("\n全部通过。")


if __name__ == "__main__":
    main()
