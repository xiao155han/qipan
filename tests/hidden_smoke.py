# -*- coding: utf-8 -*-
"""军棋暗棋测试。跑： python tests/hidden_smoke.py"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games.junqi import GONGBING, JUNQI, Junqi  # noqa: E402


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        raise SystemExit(1)


def count_unknown(board):
    return sum(1 for row in board for v in row if abs(v) == Junqi.UNKNOWN)


def test_hide_all():
    g = Junqi(seed=3, hidden=True)
    st = g.to_state(viewer=1)
    check(count_unknown(st["board"]) == 25, f"开局敌方 25 子全盖着（实际 {count_unknown(st['board'])}）")
    reds = sum(1 for row in st["board"] for v in row if v > 0)
    check(reds == 25, "自己的子看得见")
    bl = g.to_state(viewer=2)
    check(count_unknown(bl["board"]) == 25, "AI 也看不见我的子")


def test_reveal_after_combat():
    g = Junqi(seed=5, hidden=True)
    g.board = [[0] * 5 for _ in range(12)]
    g.known = {1: set(), 2: set()}
    g.flags = {1: (1, 11), 2: (1, 0)}
    g.board[11][1] = JUNQI
    g.board[0][1] = -JUNQI
    g.board[9][1] = 1          # 红司令
    g.board[8][1] = -9         # 黑工兵
    g.to_play = 1
    before = count_unknown(g.to_state(viewer=1)["board"])
    check(before == 2, f"开打前两颗黑子都盖着（{before}）")
    g.apply((1, 9, 1, 8))      # 司令吃工兵
    st = g.to_state(viewer=1)
    check(count_unknown(st["board"]) == 1, "打过的那颗翻面了，军旗还盖着")
    check(st["board"][8][1] == 1, "红司令站在那格")


def test_knowledge_follows_move():
    g = Junqi(seed=7, hidden=True)
    g.board = [[0] * 5 for _ in range(12)]
    g.known = {1: set(), 2: set()}
    g.flags = {1: (1, 11), 2: (1, 0)}
    g.board[11][1] = JUNQI
    g.board[0][1] = -JUNQI
    g.board[9][1] = 1        # 红司令
    g.board[3][3] = -8       # 黑排长（保证两边都有子可动）
    g.known[2].add((1, 9))   # AI 已经看破这颗红子
    g.to_play = 1
    g.apply((1, 9, 1, 8))
    st = g.to_state(viewer=1)
    check(st["board"][8][1] == 1, "自己挪哪儿都看得见自己的子")
    check((1, 8) in g.known[2] and (1, 9) not in g.known[2], "AI 记得这颗子挪到哪了")


def test_ai_plays_hidden():
    g = Junqi(seed=11, hidden=True)
    mv = g.choose_move(300)
    check(mv in g.legal_moves(), f"暗棋下 AI 也能出合法步 {mv}")


if __name__ == "__main__":
    print("盖子："); test_hide_all()
    print("翻面："); test_reveal_after_combat()
    print("记忆："); test_knowledge_follows_move()
    print("AI："); test_ai_plays_hidden()
    print("\n全部通过。")
