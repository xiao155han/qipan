# -*- coding: utf-8 -*-
"""五子棋（无禁手，15×15）。

规则：任意一方在横/竖/斜任一方向连成 5 子即胜；棋盘下满为和棋。

AI 用 negamax + alpha-beta，候选点只取已有棋子周围 2 格内的空位，
按"进攻分 + 0.8×防守分"排序，然后在时间预算内做迭代加深。
"""

from __future__ import annotations

import time

from .base import Game, MoveError, TimedSearch

# 五连窗口打分：只数"自己的子 + 空位"
_WINDOW = {
    0: 0,
    5: 1_000_000,
    4: 20_000,
    3: 1_200,
    2: 60,
    1: 4,
}

DIRS = ((1, 0), (0, 1), (1, 1), (1, -1))


class Gomoku(Game):
    title = "五子棋"

    def __init__(self, size: int = 15) -> None:
        size = max(9, min(19, int(size)))
        super().__init__(title=self.title, width=size, height=size, first_player=1)
        self._full = size * size

    # ---------------- 规则 ----------------
    def legal_moves(self) -> list[tuple[int, int]]:
        return [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if self.board[y][x] == 0
        ]

    def is_legal(self, move: tuple[int, int]) -> bool:
        x, y = move
        return self.inside(x, y) and self.board[y][x] == 0 and self.winner is None

    def apply(self, move: tuple[int, int]) -> None:
        if self.winner is not None:
            raise MoveError("这盘已经结束了")
        x, y = move
        if not self.inside(x, y):
            raise MoveError("下到棋盘外面去了")
        if self.board[y][x] != 0:
            raise MoveError("这个点已经有子了")
        self._push(x, y, self.to_play)
        self.winner = self.check_end()

    def _line_len(self, x: int, y: int, dx: int, dy: int, player: int) -> int:
        n = 1
        for sign in (1, -1):
            cx, cy = x + dx * sign, y + dy * sign
            while self.inside(cx, cy) and self.board[cy][cx] == player:
                n += 1
                cx += dx * sign
                cy += dy * sign
        return n

    def check_end(self) -> int | None:
        if not self.last_move:
            return None
        x, y = self.last_move
        player = self.board[y][x]
        if player == 0:
            return None
        for dx, dy in DIRS:
            if self._line_len(x, y, dx, dy, player) >= 5:
                return player
        if len(self.history) >= self._full:
            return 0
        return None

    # ---------------- 评估 ----------------
    def _windows_for(self, player: int) -> int:
        """整盘按 5 格窗口累加分数（只看自己子和空位）。"""
        board = self.board
        w, h = self.width, self.height
        me = str(player)
        opp = str(3 - player)
        total = 0
        # 横向
        for y in range(h):
            row = "".join(str(v) for v in board[y])
            for i in range(w - 4):
                seg = row[i : i + 5]
                if opp in seg:
                    continue
                cnt = seg.count(me)
                total += _WINDOW[cnt]
        # 纵向
        for x in range(w):
            col = "".join(str(board[y][x]) for y in range(h))
            for i in range(h - 4):
                seg = col[i : i + 5]
                if opp in seg:
                    continue
                total += _WINDOW[seg.count(me)]
        # 两条斜线
        for y in range(h - 4):
            for x in range(w - 4):
                diag = "".join(str(board[y + k][x + k]) for k in range(5))
                if opp in diag:
                    continue
                total += _WINDOW[diag.count(me)]
        for y in range(h - 4):
            for x in range(4, w):
                anti = "".join(str(board[y + k][x - k]) for k in range(5))
                if opp in anti:
                    continue
                total += _WINDOW[anti.count(me)]
        return total

    def _evaluate(self, player: int) -> int:
        return self._windows_for(player) - int(self._windows_for(3 - player) * 1.1)

    def _point_score(self, x: int, y: int, player: int) -> int:
        """把子临时放上去，看这一点的价值（四方向连子 + 活端）。"""
        if self.board[y][x] != 0:
            return 0
        self.board[y][x] = player
        total = 0
        for dx, dy in DIRS:
            n = self._line_len(x, y, dx, dy, player)
            # 两端是否被堵
            open_ends = 0
            for sign in (1, -1):
                cx, cy = x + dx * sign, y + dy * sign
                while self.inside(cx, cy) and self.board[cy][cx] == player:
                    cx += dx * sign
                    cy += dy * sign
                if self.inside(cx, cy) and self.board[cy][cx] == 0:
                    open_ends += 1
            weight = {1: 1, 2: 30, 3: 900, 4: 30_000, 5: 1_000_000}.get(n, 1_000_000)
            total += weight * (1 + open_ends)
        self.board[y][x] = 0
        return total

    def _candidates(self, limit: int = 14) -> list[tuple[int, int]]:
        board, w, h = self.board, self.width, self.height
        cells: set[tuple[int, int]] = set()
        for y in range(h):
            for x in range(w):
                if board[y][x] == 0:
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        nx, ny = x + dx, y + dy
                        if self.inside(nx, ny) and board[ny][nx] == 0:
                            cells.add((nx, ny))
        if not cells:
            return [(w // 2, h // 2)]
        me, opp = self.to_play, 3 - self.to_play
        scored = []
        for x, y in cells:
            s = self._point_score(x, y, me) + int(self._point_score(x, y, opp) * 0.85)
            scored.append((s, x, y))
        scored.sort(reverse=True)
        return [(x, y) for _, x, y in scored[:limit]]

    def _negamax(self, depth: int, alpha: int, beta: int, player: int, timer: TimedSearch):
        if depth == 0 or timer.expired():
            return self._evaluate(player), None
        moves = self._candidates(8 if depth <= 1 else 12)
        best_move = moves[0] if moves else None
        best = -10**9
        for x, y in moves:
            if timer.expired():
                break
            self.board[y][x] = player
            win = self._line_len(x, y, 1, 0, player) >= 5 or any(
                self._line_len(x, y, dx, dy, player) >= 5 for dx, dy in DIRS
            )
            if win:
                self.board[y][x] = 0
                return 10**8 - (10 - depth), (x, y)
            score, _ = self._negamax(depth - 1, -beta, -alpha, 3 - player, timer)
            score = -score
            self.board[y][x] = 0
            if score > best:
                best, best_move = score, (x, y)
            alpha = max(alpha, score)
            if alpha >= beta:
                break
        return best, best_move

    def choose_move(self, think_ms: int = 1500, style: str = "normal") -> tuple[int, int] | None:
        if self.winner is not None:
            return None
        moves = self._candidates(14)
        if not moves:
            return None
        # 一眼能赢就先赢（两边都会，不然太傻）
        me = self.to_play
        for x, y in moves:
            self.board[y][x] = me
            win = any(self._line_len(x, y, dx, dy, me) >= 5 for dx, dy in DIRS)
            self.board[y][x] = 0
            if win:
                return (x, y)
        if style == "casual":
            return self._casual_move(moves)
        timer = TimedSearch(think_ms)
        best_move = moves[0]
        for depth in (2, 4, 6):
            if timer.expired():
                break
            _, mv = self._negamax(depth, -10**9, 10**9, me, timer)
            if mv and not timer.expired():
                best_move = mv
            if timer.expired():
                break
        return best_move

    def _casual_move(self, moves):
        """休闲档：只看眼前得失，前三里挑一个，还会走神。"""
        import random

        me, opp = self.to_play, 3 - self.to_play
        scored = []
        for x, y in moves:
            s = self._point_score(x, y, me) + int(self._point_score(x, y, opp) * 0.7)
            scored.append((s, (x, y)))
        scored.sort(key=lambda z: -z[0])
        if random.random() < 0.15:
            return random.choice(moves)
        top = [m for _, m in scored[:3]]
        return random.choice(top)
