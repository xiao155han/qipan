# -*- coding: utf-8 -*-
"""围棋（默认 9 路，也支持 13/19）。

规则：中国规则（数子法），贴目默认 6.5。
实现：提子、禁着点（自杀）、打劫（简单劫）、停一手、双停终局结算。

AI：蒙特卡洛树搜索（UCT）+ 随机模拟。
不接外部引擎，纯 Python，离线可跑。9 路在几秒预算内能下出像样的棋；
19 路也能下，只是同一时间内搜得浅，棋力一般。
"""

from __future__ import annotations

import math
import random
import time

from .base import Game, MoveError, TimedSearch

PASS = "pass"


class Go(Game):
    title = "围棋"

    def __init__(self, size: int = 19, komi: float = 6.5, seed: int | None = None) -> None:
        size = int(size)
        if size not in (9, 13, 19):
            size = 9
        super().__init__(title=self.title, width=size, height=size, first_player=1)
        self.komi = float(komi)
        self.rng = random.Random(seed)
        self.ko_point: tuple[int, int] | None = None
        self.passes = 0
        self.captured = {1: 0, 2: 0}
        self.score: tuple[int, int] | None = None
        self._nb = self._build_neighbors(size)

    # ---------------- 邻居 ----------------
    @staticmethod
    def _build_neighbors(n: int):
        nb = {}
        for y in range(n):
            for x in range(n):
                out = []
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < n and 0 <= ny < n:
                        out.append((nx, ny))
                nb[(x, y)] = out
        return nb

    # ---------------- 气的计算 ----------------
    def _group(self, x: int, y: int):
        """返回 (同色棋子集合, 气的集合)。"""
        color = self.board[y][x]
        if color == 0:
            return set(), set()
        stones, libs = set(), set()
        stack = [(x, y)]
        stones.add((x, y))
        while stack:
            cx, cy = stack.pop()
            for nx, ny in self._nb[(cx, cy)]:
                v = self.board[ny][nx]
                if v == 0:
                    libs.add((nx, ny))
                elif v == color and (nx, ny) not in stones:
                    stones.add((nx, ny))
                    stack.append((nx, ny))
        return stones, libs

    def _is_legal(self, x: int, y: int, color: int, ko: tuple[int, int] | None = None) -> bool:
        if not self.inside(x, y) or self.board[y][x] != 0:
            return False
        if ko is not None and (x, y) == ko:
            return False
        self.board[y][x] = color
        stones, libs = self._group(x, y)
        if libs:
            ok = True
        else:
            # 自己没气：只有提掉对方子才算合法
            ok = False
            for nx, ny in self._nb[(x, y)]:
                v = self.board[ny][nx]
                if v == 3 - color:
                    opp, olibs = self._group(nx, ny)
                    if not olibs:
                        ok = True
                        break
        self.board[y][x] = 0
        return ok

    # ---------------- 落子 ----------------
    def legal_moves(self) -> list[tuple[int, int]]:
        out = []
        for y in range(self.height):
            for x in range(self.width):
                if self._is_legal(x, y, self.to_play, self.ko_point):
                    out.append((x, y))
        return out

    def is_legal(self, move) -> bool:
        if move == PASS:
            return self.winner is None
        if not isinstance(move, (tuple, list)) or len(move) != 2:
            return False
        return self._is_legal(int(move[0]), int(move[1]), self.to_play, self.ko_point)

    def _play(self, x: int, y: int, color: int) -> int:
        """落子并提子，返回提掉的数量。不做合法性检查。"""
        self.board[y][x] = color
        captured = 0
        for nx, ny in self._nb[(x, y)]:
            if self.board[ny][nx] == 3 - color:
                stones, libs = self._group(nx, ny)
                if not libs:
                    for sx, sy in stones:
                        self.board[sy][sx] = 0
                    captured += len(stones)
        return captured

    def apply(self, move) -> None:
        if self.winner is not None:
            raise MoveError("这盘已经结束了")
        color = self.to_play
        if move is None or move == PASS or move == "pass":
            move = PASS
        elif isinstance(move, (tuple, list)) and len(move) == 1 and str(move[0]).lower() == "pass":
            move = PASS

        if move == PASS:
            self.passes += 1
            self.history.append({"pass": True, "player": color})
            self.ko_point = None
            self.last_move = None
            if self.passes >= 2:
                self._finish_by_score()
                return
            self.to_play = 3 - color
            return

        x, y = int(move[0]), int(move[1])
        if not self.inside(x, y):
            raise MoveError("下到棋盘外面了")
        if self.board[y][x] != 0:
            raise MoveError("这个点已经有子了")
        if self.ko_point == (x, y):
            raise MoveError("打劫：这里现在不能马上提回")
        if not self._is_legal(x, y, color, self.ko_point):
            raise MoveError("自杀手，不能下")

        prev_ko = self.ko_point
        captured = self._play(x, y, color)
        self.captured[color] += captured

        # 简单劫：只提了一子、且自己这块也只有一子时，提子点成为劫
        self.ko_point = None
        if captured == 1:
            stones, libs = self._group(x, y)
            if len(stones) == 1 and len(libs) == 1:
                # 找到被提的那个点
                for nx, ny in self._nb[(x, y)]:
                    if self.board[ny][nx] == 0:
                        self.ko_point = (nx, ny)
                        break

        self.passes = 0
        self.history.append({"x": x, "y": y, "player": color, "captured": captured})
        self.last_move = (x, y)
        self.to_play = 3 - color

    # ---------------- 结算 ----------------
    def _area(self) -> tuple[int, int]:
        black = white = 0
        seen = [[False] * self.width for _ in range(self.height)]
        for y in range(self.height):
            for x in range(self.width):
                v = self.board[y][x]
                if v == 1:
                    black += 1
                elif v == 2:
                    white += 1
                elif not seen[y][x]:
                    # 空区域：看它碰到哪些颜色
                    region, border = [], set()
                    stack = [(x, y)]
                    seen[y][x] = True
                    while stack:
                        cx, cy = stack.pop()
                        region.append((cx, cy))
                        for nx, ny in self._nb[(cx, cy)]:
                            w = self.board[ny][nx]
                            if w == 0 and not seen[ny][nx]:
                                seen[ny][nx] = True
                                stack.append((nx, ny))
                            elif w != 0:
                                border.add(w)
                    if border == {1}:
                        black += len(region)
                    elif border == {2}:
                        white += len(region)
        return black, white

    def _finish_by_score(self) -> None:
        b, w = self._area()
        w += self.komi
        self.score = (b, w)
        if b > w:
            self.winner = 1
        elif w > b:
            self.winner = 2
        else:
            self.winner = 0
        self.history.append({"scored": True, "black": b, "white": w})

    def check_end(self) -> int | None:
        return self.winner

    def undo(self) -> bool:
        if not self.history:
            return False
        # 简单回退：用历史重放，稳一些
        moves = [h for h in self.history if "x" in h or h.get("pass")]
        if not moves:
            return False
        moves.pop()
        self.board = [[0] * self.width for _ in range(self.height)]
        self.captured = {1: 0, 2: 0}
        self.ko_point = None
        self.passes = 0
        self.winner = None
        self.history = []
        color = 1
        for m in moves:
            if m.get("pass"):
                self.history.append({"pass": True, "player": color})
                self.passes += 1
                self.to_play = 3 - color
                color = 3 - color
                continue
            c = self._play(m["x"], m["y"], color)
            self.captured[color] += c
            self.history.append({"x": m["x"], "y": m["y"], "player": color, "captured": c})
            self.last_move = (m["x"], m["y"])
            self.to_play = 3 - color
            color = 3 - color
        return True

    # ---------------- MCTS ----------------
    def _random_playout(self, color: int, limit: int) -> int:
        """从当前局面随机走到终局（或 limit 手），返回赢家。"""
        empty = [(x, y) for y in range(self.height) for x in range(self.width)
                 if self.board[y][x] == 0]
        passes = 0
        for _ in range(limit):
            if not empty:
                break
            played = False
            # 随机抽样若干点试合法性，比全盘扫一遍快得多
            for _try in range(30):
                i = self.rng.randrange(len(empty))
                x, y = empty[i]
                if self.board[y][x] != 0:
                    empty.pop(i)
                    continue
                if not self._is_legal(x, y, color, self.ko_point):
                    continue
                self._play(x, y, color)
                empty.pop(i)
                played = True
                break
            if not played:
                passes += 1
                color = 3 - color
                if passes >= 2:
                    break
                continue
            passes = 0
            color = 3 - color
        b, w = self._area()
        w += self.komi
        if b > w:
            return 1
        if w > b:
            return 2
        return 0

    def choose_move(self, think_ms: int = 1500, style: str = "normal"):
        if self.winner is not None:
            return None
        color = self.to_play
        root_moves = self.legal_moves()
        if not root_moves:
            return PASS
        if style == "casual":
            # 休闲档：同样时间内只搜三成，出手也更随意
            think_ms = max(80, int(think_ms * 0.3))
        timer = TimedSearch(think_ms)

        moves = list(root_moves)
        self.rng.shuffle(moves)
        visits = {m: 0 for m in moves}
        wins = {m: 0.0 for m in moves}
        total = 0

        # 平手时优先下在中间附近
        center = (self.width - 1) / 2
        while not timer.expired() and total < 4000:
            m = max(moves, key=lambda mv: self._uct(visits[mv], wins[mv], total))
            snapshot = ([row[:] for row in self.board], self.ko_point, self.passes, self.to_play)
            x, y = m
            self._play(x, y, color)
            self.ko_point = None
            self.to_play = 3 - color
            winner = self._random_playout(self.to_play, limit=120)
            self.board, self.ko_point, self.passes, self.to_play = snapshot
            visits[m] += 1
            wins[m] += 1.0 if winner == color else (0.5 if winner == 0 else 0.0)
            total += 1

        if total == 0:
            return root_moves[0]
        best = max(moves, key=lambda mv: (visits[mv], wins[mv] / max(1, visits[mv])))
        # 如果所有候选都明显不如下在中心，就按胜率挑
        best = max(moves, key=lambda mv: wins[mv] / max(1, visits[mv]))
        return best

    @staticmethod
    def _uct(v: int, w: float, total: int) -> float:
        if v == 0:
            return 1e9
        return w / v + 1.4 * math.sqrt(math.log(total + 1) / v)

    # ---------------- 序列化 ----------------
    def to_state(self, viewer: int | None = None) -> dict:
        st = super().to_state(viewer)
        st.update({
            "komi": self.komi,
            "captured": self.captured,
            "passes": self.passes,
            "ko": list(self.ko_point) if self.ko_point else None,
            "score": list(getattr(self, "score", ())) if getattr(self, "score", None) else None,
        })
        return st
