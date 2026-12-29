# -*- coding: utf-8 -*-
"""中国象棋。

坐标：x 0..8 列（左→右），y 0..9 行（上→下）。
红方（先手）在下面 y=7..9，黑方（后手）在上面 y=0..2。

棋子编码（带符号整数）：
    0 空
    +n 红方   -n 黑方
    n: 1 帅/将  2 仕/士  3 相/象  4 马  5 车  6 炮  7 兵/卒
"""

from __future__ import annotations

import time

from .base import Game, MoveError, TimedSearch

K, A, B, N, R, C, P = 1, 2, 3, 4, 5, 6, 7

VALUE = {K: 100000, A: 200, B: 200, N: 420, R: 900, C: 450, P: 100}

PALACE_X = {1: range(3, 6), 2: range(3, 6)}
PALACE_Y = {1: range(7, 10), 2: range(0, 3)}

ORTHO = ((1, 0), (-1, 0), (0, 1), (0, -1))
DIAG = ((1, 1), (1, -1), (-1, 1), (-1, -1))

# 马：目标偏移 -> 蹩马腿的那个格子
HORSE = {
    (1, 2): (0, 1), (-1, 2): (0, 1), (1, -2): (0, -1), (-1, -2): (0, -1),
    (2, 1): (1, 0), (2, -1): (1, 0), (-2, 1): (-1, 0), (-2, -1): (-1, 0),
}

# 象：目标偏移 -> 象眼
ELEPHANT = {
    (2, 2): (1, 1), (2, -2): (1, -1), (-2, 2): (-1, 1), (-2, -2): (-1, -1),
}

START = [
    [-R, -N, -B, -A, -K, -A, -B, -N, -R],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, -C, 0, 0, 0, 0, 0, -C, 0],
    [-P, 0, -P, 0, -P, 0, -P, 0, -P],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [P, 0, P, 0, P, 0, P, 0, P],
    [0, C, 0, 0, 0, 0, 0, C, 0],
    [0, 0, 0, 0, 0, 0, 0, 0, 0],
    [R, N, B, A, K, A, B, N, R],
]


class Xiangqi(Game):
    title = "象棋"

    def __init__(self) -> None:
        super().__init__(title=self.title, width=9, height=10, first_player=1)
        self.board = [row[:] for row in START]
        self.in_check = False
        self.move_count = 0

    # ---------------- 基础 ----------------
    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < 9 and 0 <= y < 10

    @staticmethod
    def side_of(v: int) -> int:
        return 1 if v > 0 else 2

    @staticmethod
    def type_of(v: int) -> int:
        return abs(v)

    @staticmethod
    def signed(t: int, side: int) -> int:
        """类型码 -> 带方的棋子值。"""
        return t if side == 1 else -t

    def _find_king(self, side: int) -> tuple[int, int] | None:
        target = self.signed(K, side)
        for y in range(10):
            for x in range(9):
                if self.board[y][x] == target:
                    return (x, y)
        return None

    # ---------------- 走法生成 ----------------
    def _pseudo(self, x: int, y: int) -> list[tuple[int, int]]:
        v = self.board[y][x]
        if v == 0:
            return []
        side = self.side_of(v)
        t = self.type_of(v)
        out: list[tuple[int, int]] = []

        def can_land(nx: int, ny: int) -> bool:
            if not self.inside(nx, ny):
                return False
            w = self.board[ny][nx]
            return w == 0 or self.side_of(w) != side

        if t == K:
            for dx, dy in ORTHO:
                nx, ny = x + dx, y + dy
                if nx in PALACE_X[side] and ny in PALACE_Y[side] and can_land(nx, ny):
                    out.append((nx, ny))
        elif t == A:
            for dx, dy in DIAG:
                nx, ny = x + dx, y + dy
                if nx in PALACE_X[side] and ny in PALACE_Y[side] and can_land(nx, ny):
                    out.append((nx, ny))
        elif t == B:
            for (dx, dy), (ex, ey) in ELEPHANT.items():
                nx, ny = x + dx, y + dy
                if not self.inside(nx, ny):
                    continue
                if self.board[y + ey][x + ex] != 0:
                    continue
                # 不能过河
                if side == 1 and ny < 5:
                    continue
                if side == 2 and ny > 4:
                    continue
                if can_land(nx, ny):
                    out.append((nx, ny))
        elif t == N:
            for (dx, dy), (lx, ly) in HORSE.items():
                if not self.inside(x + lx, y + ly):
                    continue
                if self.board[y + ly][x + lx] != 0:
                    continue
                nx, ny = x + dx, y + dy
                if can_land(nx, ny):
                    out.append((nx, ny))
        elif t == R:
            for dx, dy in ORTHO:
                nx, ny = x + dx, y + dy
                while self.inside(nx, ny):
                    w = self.board[ny][nx]
                    if w == 0:
                        out.append((nx, ny))
                    else:
                        if self.side_of(w) != side:
                            out.append((nx, ny))
                        break
                    nx += dx
                    ny += dy
        elif t == C:
            for dx, dy in ORTHO:
                nx, ny = x + dx, y + dy
                jumped = False
                while self.inside(nx, ny):
                    w = self.board[ny][nx]
                    if not jumped:
                        if w == 0:
                            out.append((nx, ny))
                        else:
                            jumped = True
                    else:
                        if w != 0:
                            if self.side_of(w) != side:
                                out.append((nx, ny))
                            break
                    nx += dx
                    ny += dy
        elif t == P:
            fy = -1 if side == 1 else 1
            ny = y + fy
            if self.inside(x, ny) and can_land(x, ny):
                out.append((x, ny))
            # 过河后才能横走
            crossed = (side == 1 and y <= 4) or (side == 2 and y >= 5)
            if crossed:
                for dx in (-1, 1):
                    nx = x + dx
                    if self.inside(nx, y) and can_land(nx, y):
                        out.append((nx, y))
        return out

    def _is_attacked(self, x: int, y: int, by_side: int) -> bool:
        """(x,y) 这个格子有没有被 by_side 攻打。"""
        board = self.board

        # 车 / 炮：四条射线
        for dx, dy in ORTHO:
            nx, ny = x + dx, y + dy
            first = None
            while self.inside(nx, ny):
                w = board[ny][nx]
                if w != 0:
                    if first is None:
                        first = w
                        if self.side_of(w) == by_side and self.type_of(w) == R:
                            return True
                        if self.side_of(w) == by_side and self.type_of(w) == K and abs(nx - x) + abs(ny - y) == 1:
                            return True
                    else:
                        if self.side_of(w) == by_side and self.type_of(w) == C:
                            return True
                        break
                nx += dx
                ny += dy

        # 马
        for (dx, dy), (lx, ly) in HORSE.items():
            hx, hy = x - dx, y - dy        # 反推马所在的位置
            if not self.inside(hx, hy):
                continue
            w = board[hy][hx]
            if w == 0 or self.side_of(w) != by_side or self.type_of(w) != N:
                continue
            if board[hy + ly][hx + lx] == 0:   # 蹩马腿的格子必须空
                return True

        # 兵/卒
        if by_side == 1:      # 红兵向上走
            if self.inside(x, y + 1) and board[y + 1][x] == P:
                return True
            for dx in (-1, 1):
                if self.inside(x + dx, y) and board[y][x + dx] == P and y <= 4:
                    return True
        else:                 # 黑卒向下走
            if self.inside(x, y - 1) and board[y - 1][x] == -P:
                return True
            for dx in (-1, 1):
                if self.inside(x + dx, y) and board[y][x + dx] == -P and y >= 5:
                    return True

        # 象/士 不会攻到将（走不到），跳过
        return False

    def _kings_face(self) -> bool:
        rk = self._find_king(1)
        bk = self._find_king(2)
        if not rk or not bk or rk[0] != bk[0]:
            return False
        x = rk[0]
        lo, hi = sorted((rk[1], bk[1]))
        return all(self.board[y][x] == 0 for y in range(lo + 1, hi))

    def _in_check(self, side: int) -> bool:
        kp = self._find_king(side)
        if not kp:
            return True
        if self._kings_face():
            return True
        return self._is_attacked(kp[0], kp[1], 3 - side)

    def _legal_for(self, x: int, y: int) -> list[tuple[int, int]]:
        side = self.side_of(self.board[y][x])
        out = []
        for nx, ny in self._pseudo(x, y):
            captured = self.board[ny][nx]
            self.board[ny][nx] = self.board[y][x]
            self.board[y][x] = 0
            ok = not self._in_check(side) and not self._kings_face()
            self.board[y][x] = self.board[ny][nx]
            self.board[ny][nx] = captured
            if ok:
                out.append((nx, ny))
        return out

    def legal_moves(self) -> list[tuple[int, int, int, int]]:
        side = self.to_play
        moves = []
        for y in range(10):
            for x in range(9):
                v = self.board[y][x]
                if v == 0 or self.side_of(v) != side:
                    continue
                for nx, ny in self._legal_for(x, y):
                    moves.append((x, y, nx, ny))
        return moves

    def is_legal(self, move) -> bool:
        if len(move) != 4:
            return False
        x, y, nx, ny = move
        return (nx, ny) in self._legal_for(x, y) if self.inside(x, y) else False

    def apply(self, move) -> None:
        if self.winner is not None:
            raise MoveError("这盘已经结束了")
        x, y, nx, ny = move
        if not self.inside(x, y) or not self.inside(nx, ny):
            raise MoveError("走出棋盘了")
        v = self.board[y][x]
        if v == 0:
            raise MoveError("那个位置没有棋子")
        if self.side_of(v) != self.to_play:
            raise MoveError("现在不是这方走")
        if (nx, ny) not in self._legal_for(x, y):
            raise MoveError("这一步不合规矩")
        captured = self.board[ny][nx]
        self.board[ny][nx] = v
        self.board[y][x] = 0
        self.history.append({"from": [x, y], "to": [nx, ny], "player": self.side_of(v),
                             "piece": self.type_of(v), "captured": abs(captured) if captured else 0})
        self.last_move = (nx, ny)
        self.move_count += 1
        self.to_play = 3 - self.to_play
        self.in_check = self._in_check(self.to_play)
        self.winner = self.check_end()

    def undo(self) -> bool:
        if not self.history:
            return False
        h = self.history.pop()
        x, y = h["from"]
        nx, ny = h["to"]
        side = h["player"]
        v = self.signed(h["piece"], side)
        self.board[y][x] = v
        self.board[ny][nx] = self.signed(h["captured"], 3 - side) if h["captured"] else 0
        self.to_play = side
        self.winner = None
        self.move_count -= 1
        if self.history:
            last_to = self.history[-1]["to"]
            self.last_move = (last_to[0], last_to[1])
        else:
            self.last_move = None
        self.in_check = self._in_check(side)
        return True

    def check_end(self) -> int | None:
        """吃掉将/帅就是赢；没有合法走法（将死或困毙）也算输。"""
        if not self._find_king(1):
            return 2
        if not self._find_king(2):
            return 1
        if not self.legal_moves():
            return 2 if self.to_play == 1 else 1
        return None

    # ---------------- 评估与搜索 ----------------
    def _evaluate(self, side: int) -> int:
        score = 0
        for y in range(10):
            for x in range(9):
                v = self.board[y][x]
                if v == 0:
                    continue
                s = self.side_of(v)
                t = self.type_of(v)
                val = VALUE[t]
                # 兵过河加分、马炮占中加分
                if t == P:
                    if (s == 1 and y <= 4) or (s == 2 and y >= 5):
                        val += 60
                    val += (4 - abs(x - 4)) * 6
                elif t in (N, C):
                    val += (4 - abs(x - 4)) * 8
                elif t == R:
                    val += (4 - abs(x - 4)) * 4
                score += val if s == side else -val
        return score

    def _ordered_moves(self):
        moves = self.legal_moves()
        scored = []
        for m in moves:
            cap = self.board[m[3]][m[2]]
            s = abs(cap) * 10 if cap else 0
            scored.append((s, m))
        scored.sort(reverse=True)
        return [m for _, m in scored]

    def _negamax(self, depth: int, alpha: int, beta: int, side: int, timer: TimedSearch):
        if timer.expired():
            return self._evaluate(side), None
        if depth == 0:
            return self._evaluate(side), None
        moves = self._ordered_moves()
        if not moves:
            return -10**9 + (10 - depth), None
        best, best_mv = -10**9, moves[0]
        for m in moves:
            if timer.expired():
                break
            x, y, nx, ny = m
            cap = self.board[ny][nx]
            self.board[ny][nx] = self.board[y][x]
            self.board[y][x] = 0
            if abs(cap) == K:
                self.board[y][x] = self.board[ny][nx]
                self.board[ny][nx] = cap
                return 10**9 - (10 - depth), m
            score, _ = self._negamax(depth - 1, -beta, -alpha, 3 - side, timer)
            score = -score
            self.board[y][x] = self.board[ny][nx]
            self.board[ny][nx] = cap
            if score > best:
                best, best_mv = score, m
            alpha = max(alpha, score)
            if alpha >= beta:
                break
        return best, best_mv

    def choose_move(self, think_ms: int = 1500, style: str = "normal"):
        if self.winner is not None:
            return None
        moves = self.legal_moves()
        if not moves:
            return None
        if style == "casual":
            return self._casual_move(moves)
        timer = TimedSearch(think_ms)
        side = self.to_play
        best = moves[0]
        for depth in (2, 3, 4):
            if timer.expired():
                break
            _, mv = self._negamax(depth, -10**9, 10**9, side, timer)
            if mv and not timer.expired():
                best = mv
        return best

    def _casual_move(self, moves):
        """休闲档：固定强度，不吃思考时间。

        只看一步得失，再留 15% 的概率随手下一手，所以给再多时间也不会变强。
        """
        import random

        scored = []
        for x, y, nx, ny in moves:
            cap = self.board[ny][nx]
            s = VALUE[abs(cap)] if cap else 0
            # 略微偏好压中路
            s += (4 - abs(nx - 4)) * 3
            scored.append((s, (x, y, nx, ny)))
        scored.sort(key=lambda z: -z[0])
        if random.random() < 0.15:
            return random.choice(moves)
        top = [m for _, m in scored[:3]]
        return random.choice(top)

    # ---------------- 序列化 ----------------
    def to_state(self, viewer: int | None = None) -> dict:
        st = super().to_state(viewer)
        st.update({
            "in_check": self.in_check,
            "move_count": self.move_count,
            "history": self.history,
        })
        return st
