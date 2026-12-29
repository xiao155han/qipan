# -*- coding: utf-8 -*-
"""围棋冒烟测试。跑： python tests/go_smoke.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games import create  # noqa: E402
from games.base import MoveError  # noqa: E402
from games.go import Go, PASS  # noqa: E402


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def test_capture():
    g = Go(9)
    g.board[4][4] = 2          # 白一子 (4,4)
    g.board[3][4] = 1          # 黑 (4,3)
    g.board[4][3] = 1          # 黑 (3,4)
    g.board[4][5] = 1          # 黑 (5,4)
    g.to_play = 1
    before = sum(r.count(2) for r in g.board)
    g.apply((4, 5))            # 黑下 (4,5) 补最后一口气
    after = sum(r.count(2) for r in g.board)
    check(before == 1 and after == 0, "四面包围吃掉一子")
    check(g.captured[1] == 1, "提子计数正确")


def test_suicide():
    g = Go(9)
    g.board[0][1] = 2
    g.board[1][0] = 2
    g.to_play = 1
    check(not g._is_legal(0, 0, 1), "被围死的点是自杀手，不能下")


def test_suicide_that_captures():
    g = Go(9)
    # 黑下 (0,0) 会提掉白 (0,1)（白 (0,1) 只剩一口气是 (0,0)）
    g.board[0][1] = 2
    g.board[1][1] = 1
    g.board[0][2] = 1
    g.board[1][0] = 1
    check(g._is_legal(0, 0, 1), "能提子的“自杀”其实是好手，合法")


def test_ko():
    g = Go(9)
    #   0 1 2 3
    # 0 . B W .
    # 1 B W . W
    # 2 . B W .
    g.board[0][1] = 1   # (1,0) 黑
    g.board[0][2] = 2   # (2,0) 白
    g.board[1][0] = 1   # (0,1) 黑
    g.board[1][1] = 2   # (1,1) 白，只剩一口气 (2,1)
    g.board[1][3] = 2   # (3,1) 白
    g.board[2][1] = 1   # (1,2) 黑
    g.board[2][2] = 2   # (2,2) 白
    g.to_play = 1
    g.apply((2, 1))            # 黑提白 (1,1)
    check(g.captured[1] == 1, "黑提一子")
    check(g.ko_point == (1, 1), f"形成劫（劫点 {g.ko_point}）")
    check(not g._is_legal(1, 1, 2, g.ko_point), "白不能立刻提回")


def test_scoring():
    g = Go(9, komi=0)
    # 左边全黑，右边全白
    for y in range(9):
        for x in range(9):
            g.board[y][x] = 1 if x < 4 else (2 if x >= 5 else 0)
    b, w = g._area()
    check(b == 36 and w == 36, f"数子：黑 {b} 白 {w}")
    check(g._is_legal(4, 0, 1), "中路空点还能下")


def test_two_passes_end():
    g = Go(9)
    g.apply(("pass",))
    check(g.winner is None, "单停不终局")
    g.apply(("pass",))
    check(g.winner is not None, "双停终局并结算")
    check(g.score is not None, "有结算分数")


def test_ai():
    g = Go(9)
    import time
    t0 = time.time()
    mv = g.choose_move(1200)
    ms = (time.time() - t0) * 1000
    check(mv == PASS or g.is_legal(mv), f"AI 给出合法走法 {mv}")
    check(ms < 6000, f"1.2s 预算内收手（实际 {ms:.0f}ms）")


def test_full_game():
    """两个 AI 快棋对下一整盘，确认不会卡死。"""
    g = Go(9, komi=6.5, seed=3)
    for _ in range(120):
        if g.winner is not None:
            break
        mv = g.choose_move(80)
        if mv is None:
            break
        g.apply(mv)
    check(g.winner is not None or len(g.history) > 20, "能一路下到接近终局")


if __name__ == "__main__":
    print("提子："); test_capture()
    print("自杀："); test_suicide(); test_suicide_that_captures()
    print("劫："); test_ko()
    print("数子："); test_scoring()
    print("终局："); test_two_passes_end()
    print("AI："); test_ai()
    print("整盘："); test_full_game()
    print("\n全部通过。")
