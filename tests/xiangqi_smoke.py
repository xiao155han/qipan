# -*- coding: utf-8 -*-
"""象棋冒烟测试。跑： python tests/xiangqi_smoke.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games import create  # noqa: E402
from games.base import MoveError  # noqa: E402
from games.xiangqi import START, K, A, B, N, R, C, P  # noqa: E402


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def empty_board():
    g = create("xiangqi")
    g.board = [[0] * 9 for _ in range(10)]
    return g


def test_initial_moves():
    g = create("xiangqi")
    moves = g.legal_moves()
    check(len(moves) == 44, f"开局 44 种走法（实际 {len(moves)}）")
    check(g.to_play == 1, "红先")


def test_cannon():
    g = empty_board()
    g.board[9][4] = K
    g.board[0][3] = -K
    g.board[7][1] = C          # 红炮在 (1,7)
    g.board[7][4] = P          # 炮架
    g.board[7][6] = -R         # 目标：同一行的黑车
    moves = g._pseudo(1, 7)
    check((6, 7) in moves, "炮隔一子吃车")
    check((5, 7) not in moves, "炮不能落在炮架与目标之间")
    check((3, 7) in moves, "炮架前面可以平移")
    check((5, 8) not in moves, "炮不能斜走")


def test_horse_leg():
    g = empty_board()
    g.board[9][4] = K
    g.board[0][3] = -K
    g.board[5][4] = N          # 红马
    g.board[4][4] = P          # 蹩马腿
    moves = g._pseudo(4, 5)
    check((5, 3) not in moves and (3, 3) not in moves, "马腿被蹩，跳不上去")
    check((6, 4) in moves, "马腿没被蹩的方向还能走")


def test_elephant_river():
    g = empty_board()
    g.board[9][4] = K
    g.board[0][4] = -K
    g.board[9][2] = B
    moves = g._pseudo(2, 9)
    check((0, 7) in moves, "象能在自己半场走田")
    check(all(ny >= 5 for _, ny in moves), "象不能过河")


def test_flying_general():
    g = empty_board()
    g.board[9][4] = K
    g.board[0][4] = -K
    g.board[5][4] = P          # 挡住双将的兵
    g.to_play = 1
    check(not g.is_legal((4, 5, 3, 5)), "移开挡子会让双将照面，判非法")
    check(g.is_legal((4, 5, 4, 4)), "兵向前走仍然合法")


def test_apply_and_undo():
    g = create("xiangqi")
    before = [row[:] for row in g.board]
    g.apply((1, 7, 4, 7))      # 炮二平五
    check(g.board[7][4] == C and g.board[7][1] == 0, "炮移到了中路")
    check(g.to_play == 2, "换黑走")
    g.undo()
    check(g.board == before and g.to_play == 1, "悔棋完整还原")


def test_capture_king_wins():
    g = empty_board()
    g.board[0][4] = -K
    g.board[1][4] = R          # 红车直接能吃将
    g.board[9][4] = K
    g.to_play = 1
    g.apply((4, 1, 4, 0))
    check(g.winner == 1, "吃将判胜")


def test_ai():
    g = create("xiangqi")
    import time
    t0 = time.time()
    mv = g.choose_move(1200)
    ms = (time.time() - t0) * 1000
    check(mv in g.legal_moves(), f"AI 给出合法走法 {mv}")
    check(ms < 6000, f"1.2s 预算内收手（实际 {ms:.0f}ms）")


if __name__ == "__main__":
    print("开局："); test_initial_moves()
    print("炮："); test_cannon()
    print("马："); test_horse_leg()
    print("象："); test_elephant_river()
    print("将帅照面："); test_flying_general()
    print("落子/悔棋："); test_apply_and_undo()
    print("吃将："); test_capture_king_wins()
    print("AI："); test_ai()
    print("\n全部通过。")
