# -*- coding: utf-8 -*-
"""插件冒烟测试：用假 astrbot 模块把 qipan_bridge 拉起来，真连本机服务。

跑之前先起服务：python server.py --port 8770
然后： python tests/plugin_smoke.py
"""

import asyncio
import os
import sys
import types

PLUGIN = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "astrbot_plugin")


def make_stubs():
    astrbot = types.ModuleType("astrbot")
    api = types.ModuleType("astrbot.api")

    class _Logger:
        def info(self, *a, **k):
            pass

        def warning(self, *a, **k):
            print("WARN", *a)

        def error(self, *a, **k):
            print("ERR", *a)

    api.logger = _Logger()
    astrbot.api = api

    event_mod = types.ModuleType("astrbot.api.event")

    class AstrMessageEvent:
        pass

    class _Filter:
        @staticmethod
        def llm_tool(name=None, **kw):
            def deco(fn):
                fn._tool_name = name
                return fn
            return deco

        @staticmethod
        def command(name=None, **kw):
            def deco(fn):
                fn._cmd = name
                return fn
            return deco

        @staticmethod
        def on_waiting_llm_request(**kw):
            def deco(fn):
                return fn
            return deco

    event_mod.AstrMessageEvent = AstrMessageEvent
    event_mod.filter = _Filter()
    astrbot.event = event_mod

    star_mod = types.ModuleType("astrbot.api.star")

    class Star:
        def __init__(self, context=None):
            self.context = context

    class Context:
        pass

    def register(name, author, desc, version):
        def deco(cls):
            return cls
        return deco

    star_mod.Star = Star
    star_mod.Context = Context
    star_mod.register = register
    astrbot.star = star_mod

    sys.modules["astrbot"] = astrbot
    sys.modules["astrbot.api"] = api
    sys.modules["astrbot.api.event"] = event_mod
    sys.modules["astrbot.api.star"] = star_mod


def load_plugin():
    """复制一份到临时目录再加载，免得测试改坏源码里的 config/state。"""
    import shutil
    import tempfile

    make_stubs()
    tmp = tempfile.mkdtemp(prefix="qipan_plugin_")
    for name in ("main.py", "metadata.yaml", "config.json"):
        src = os.path.join(PLUGIN, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(tmp, name))
    sys.path.insert(0, tmp)
    import importlib.util
    spec = importlib.util.spec_from_file_location("qipan_bridge_main", os.path.join(tmp, "main.py"))
    mod = importlib.util.module_from_spec(spec)
    mod.PLUGIN_DIR = tmp
    spec.loader.exec_module(mod)
    return mod


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


async def main():
    mod = load_plugin()
    p = mod.QipanBridge(None)
    ev = object()

    print("开局：")
    out = await p.chess_new(ev, "gomoku", 500, ephemeral=True)
    check("五子棋" in out, "能开五子棋")
    check("●" in out or "·" in out, "盘面有内容")

    print("象棋：")
    out = await p.chess_new(ev, "xiangqi", 500, ephemeral=True)
    check("象棋" in out and "帅" in out, "能开象棋并画出棋子")

    print("旧会话掉了不会崩：")
    p.state = {"id": "deadbeef00", "game": "xiangqi"}   # 假装手里是个死 id
    out = await p.chess_board(ev)
    # 要么接上"最近这盘"，要么给一句人话；反正不能抛异常、不能含糊说"看不到"
    ok = any(k in out for k in ("象棋", "五子棋", "军棋", "围棋")) or "没有开着的棋局" in out
    check(ok, "死 id 时能自愈或说人话")

    print("军棋：")
    out = await p.chess_new(ev, "junqi", 500, ephemeral=True)
    check("军棋" in out and "司令" in out, "能开军棋并画出棋子")

    print("围棋：")
    out = await p.chess_new(ev, "go", 500, ephemeral=True)
    check("围棋" in out, "能开围棋")

    print("看盘 / 调时间：")
    out = await p.chess_board(ev)
    # 现在以"桌上正在下那盘"为准（可能是玩家正在看的那盘，不一定是刚开的测试局）
    check(any(k in out for k in ("轮到", "赢了", "和棋")), "能看盘")
    out = await p.chess_think(ev, 3)
    check("3.0 秒" in out, "能调思考时间")

    print("非法参数：")
    out = await p.chess_new(ev, "飞行棋", 500, ephemeral=True)
    check("没有" in out, "不认识的棋种会被挡")

    print("停一手：")
    out = await p.chess_pass(ev)
    check("停" in out, "围棋能停一手")

    print("棋力档：")
    out = await p.chess_style(ev, "casual")
    check("休闲" in out, "能切到休闲档")
    out = await p.chess_new(ev, "xiangqi", 500, ephemeral=True)
    check("休闲" in out, "开局带上档位说明")
    out = await p.chess_style(ev, "normal")
    check("标准" in out, "能切回标准档")

    print("双 AI 自动局：")
    out = await p.chess_new(ev, "xiangqi", 300, vs="auto", ephemeral=True)
    check("AI" in out and "自己走" in out, "能开两个 AI 对下的自动局")

    print("认输：")
    out = await p.chess_resign(ev)
    check("认输" in out, "能认输")

    print("\n全部通过。")


if __name__ == "__main__":
    asyncio.run(main())
