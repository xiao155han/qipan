# -*- coding: utf-8 -*-
"""军棋冒烟测试。跑： python tests/junqi_smoke.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games import create  # noqa: E402
from games.base import MoveError  # noqa: E402
from games.junqi import (  # noqa: E402
    COUNT, DILEI, JUNQI, ZHADAN, GONGBING, HQ, RAIL_ROWS, Junqi,
)


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def blank():
    g = create("junqi")
    g.board = [[0] * 5 for _ in range(12)]
    g.flags = {1: (1, 11), 2: (1, 0)}
    g.board[11][1] = JUNQI
    g.board[0][1] = -JUNQI
    return g


def test_setup():
    for seed in range(5):
        g = Junqi(seed=seed)
        for side in (1, 2):
            pieces = [g.board[y][x] for y in range(12) for x in range(5)
                      if g.board[y][x] != 0 and g.side_of(g.board[y][x]) == side]
            check(len(pieces) == 25, f"seed{seed} 每方 25 子（实际 {len(pieces)}）")
            flag = [p for p in pieces if abs(p) == JUNQI]
            check(len(flag) == 1 and g.in_hq(*g.flags[side], side), "军旗在大本营")
            mines = [(x, y) for y in range(12) for x in range(5)
                     if g.board[y][x] == (DILEI if side == 1 else -DILEI)]
            back = range(6, 12) if side == 1 else range(0, 6)
            last_two = list(back)[-2:] if side == 1 else list(back)[:2]
            check(len(mines) == 3 and all(y in last_two for _, y in mines), "三个地雷，都在最后两排")
            bombs = [(x, y) for y in range(12) for x in range(5)
                     if g.board[y][x] == (ZHADAN if side == 1 else -ZHADAN)]
            front = 6 if side == 1 else 5
            check(len(bombs) == 2 and all(y != front for _, y in bombs), "两个炸弹，不在第一排")


def test_combat_table():
    cases = [
        (1, 3, "win"),    # 司令吃师长
        (3, 1, "lose"),   # 师长撞司令
        (3, 3, "both"),   # 同级同归于尽
        (11, 1, "both"),  # 炸弹
        (1, 11, "both"),
        (9, 10, "win"),   # 工兵挖雷
        (7, 10, "both"),  # 排长踩雷
        (11, 10, "both"), # 炸弹炸雷
        (9, 12, "flag"),  # 夺旗
    ]
    for a, d, want in cases:
        got, _, _ = Junqi.resolve(a, d)
        check(got == want, f"{a} 打 {d} -> {got}（应为 {want}）")


def test_cannot_move_mine_flag():
    g = blank()
    g.board[10][0] = DILEI
    g.to_play = 1
    check(g._moves_of(0, 10) == [], "地雷不能动")
    check(g._moves_of(1, 11) == [], "军旗不能动")


def test_rail_slide():
    g = blank()
    g.board[10][0] = 8   # 排长在铁路行 y=10
    g.to_play = 1
    dests = [(m[2], m[3]) for m in g._moves_of(0, 10)]
    check((4, 10) in dests, "铁路上可以滑到远端")
    g.board[10][2] = -7  # 中间挡个子
    dests = [(m[2], m[3]) for m in g._moves_of(0, 10)]
    check((2, 10) in dests and (1, 10) in dests, "能吃到挡路的子")
    check((3, 10) not in dests, "普通子不能越过挡路的子")


def test_gongbing_turn():
    g = blank()
    g.board[10][0] = 9     # 工兵在 (0,10)
    g.to_play = 1
    dests = [(m[2], m[3]) for m in g._moves_of(0, 10)]
    check((0, 8) in dests, "工兵在铁路上可以拐弯北上")
    g2 = blank()
    g2.board[10][0] = 5    # 团长在铁路角上
    g2.to_play = 1
    dests2 = [(m[2], m[3]) for m in g2._moves_of(0, 10)]
    check((0, 5) in dests2, "普通子能沿铁路直行")
    check((1, 5) not in dests2, "普通子不能在铁路拐角处拐弯")
    g3 = blank()
    g3.board[10][0] = 9    # 工兵同一个位置
    g3.to_play = 1
    dests3 = [(m[2], m[3]) for m in g3._moves_of(0, 10)]
    check((1, 5) in dests3, "工兵可以在拐角处拐弯")


def test_camp_protection():
    g = blank()
    g.board[9][1] = 1      # 司令
    g.board[9][3] = -8     # 行营里的排长
    g.to_play = 1
    dests = [(m[2], m[3]) for m in g._moves_of(1, 9)]
    check((3, 9) not in dests, "行营里的子不能被吃")


def test_capture_and_win():
    g = blank()
    g.board[1][1] = 1      # 司令贴在对方大本营下面
    g.to_play = 1
    g.apply((1, 1, 1, 0))  # 一步夺旗
    check(g.winner == 1, "夺旗判胜")


def test_undo():
    g = blank()
    g.board[10][1] = 1
    before = [row[:] for row in g.board]
    g.to_play = 1
    g.apply((1, 10, 1, 9))
    check(g.board[9][1] == 1 and g.board[10][1] == 0, "走子")
    g.undo()
    check(g.board == before and g.to_play == 1, "悔棋还原")


def test_ai():
    g = Junqi(seed=7)
    import time
    t0 = time.time()
    mv = g.choose_move(1200)
    ms = (time.time() - t0) * 1000
    check(mv in g.legal_moves(), f"AI 给出合法走法 {mv}")
    check(ms < 8000, f"1.2s 预算内收手（实际 {ms:.0f}ms）")


if __name__ == "__main__":
    print("布阵："); test_setup()
    print("吃子："); test_combat_table()
    print("不能动："); test_cannot_move_mine_flag()
    print("铁路："); test_rail_slide(); test_gongbing_turn()
    print("行营："); test_camp_protection()
    print("夺旗/悔棋："); test_capture_and_win(); test_undo()
    print("AI："); test_ai()
    print("\n全部通过。")
