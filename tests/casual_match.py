# -*- coding: utf-8 -*-
"""对手强度对照：标准档 vs 休闲档。

判据不用"谁将死谁"（两边都浅，长盘容易磨），用**固定 120 手后的子力差**：
同一时间内标准档应该明显占优，否则说明"休闲"这个档没做出差别。

跑： python tests/casual_match.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from games import create  # noqa: E402
from games.xiangqi import VALUE  # noqa: E402


def material(g, side: int) -> int:
    s = 0
    for y in range(10):
        for x in range(9):
            v = g.board[y][x]
            if v and abs(v) != 1:
                s += VALUE[abs(v)] if v > 0 else -VALUE[abs(v)]
    return s if side == 1 else -s


def play(normal_side: int, plies: int = 120, ms: int = 150):
    g = create("xiangqi")
    for _ in range(plies):
        if g.winner is not None:
            break
        style = "normal" if g.to_play == normal_side else "casual"
        mv = g.choose_move(ms, style)
        if mv is None:
            break
        g.apply(mv)
    return g


if __name__ == "__main__":
    diffs = []
    for i, side in enumerate([1, 2, 1]):
        g = play(normal_side=side)
        d = material(g, side)
        diffs.append(d)
        print(f"  第 {i + 1} 盘：标准方执{'红' if side == 1 else '黑'}，120 手后子力 {d:+d}")

    avg = sum(diffs) / len(diffs)
    print(f"  平均 {avg:+.0f}")
    ok = avg > 300
    print(("  ok   " if ok else "  FAIL ") + "标准档在同样时间内明显占优")
    if not ok:
        raise SystemExit(1)
    print("\n通过。")
