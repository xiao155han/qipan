# -*- coding: utf-8 -*-
"""冒烟测试：规则、胜负、悔棋、AI 用时与棋力下限。

跑： python tests/smoke.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games import create  # noqa: E402
from games.base import MoveError  # noqa: E402


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def test_rules():
    g = create("gomoku")
    check((g.width, g.height) == (15, 15), "15×15 棋盘")
    g.apply((7, 7))
    check(g.board[7][7] == 1 and g.to_play == 2, "落子并换手")
    try:
        g.apply((7, 7))
        check(False, "同点重复落子应当被拒")
    except MoveError:
        check(True, "同点重复落子被拒")
    try:
        g.apply((99, 99))
        check(False, "越界应当被拒")
    except MoveError:
        check(True, "越界被拒")


def test_win():
    g = create("gomoku")
    for i in range(5):
        g.apply((i, 0))        # 黑
        if i < 4:
            g.apply((i, 5))    # 白
    check(g.winner == 1, "黑横向五连判胜")


def test_undo():
    g = create("gomoku")
    g.apply((7, 7)); g.apply((8, 8))
    check(len(g.history) == 2, "两步记录")
    g.undo()
    check(len(g.history) == 1 and g.board[8][8] == 0 and g.to_play == 2, "撤销恢复棋盘与手番")
    g.undo(); g.undo()
    check(len(g.history) == 0 and g.to_play == 1, "撤到底回到空盘")


def test_ai_blocks_four():
    """黑棋有四连且轮到白棋，白棋必须去堵。"""
    g = create("gomoku")
    for x in range(3, 7):
        g.apply((x, 7))          # 黑四连
        if x < 6:
            g.apply((x, 3))      # 白陪走
    check(g.to_play == 2, "轮到白棋")
    mv = g.choose_move(800)
    check(mv in [(2, 7), (7, 7)], f"AI 堵四连（走了 {mv}）")


def test_ai_takes_win():
    """白棋自己有四连，必须直接成五而不是去堵。"""
    g = create("gomoku")
    g.apply((0, 0)); g.apply((3, 7))
    g.apply((1, 0)); g.apply((4, 7))
    g.apply((2, 0)); g.apply((5, 7))
    g.apply((3, 0)); g.apply((6, 7))
    g.to_play = 2
    mv = g.choose_move(800)
    check(mv in [(2, 7), (7, 7)], f"AI 直接成五（走了 {mv}）")


def test_time_budget():
    g = create("gomoku")
    g.apply((7, 7))
    t0 = time.time()
    g.choose_move(600)
    ms = (time.time() - t0) * 1000
    check(ms < 3000, f"600ms 预算内收手（实际 {ms:.0f}ms）")


if __name__ == "__main__":
    print("规则："); test_rules()
    print("胜负："); test_win()
    print("悔棋："); test_undo()
    print("AI："); test_ai_blocks_four(); test_ai_takes_win(); test_time_budget()
    print("\n全部通过。")
