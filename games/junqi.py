# -*- coding: utf-8 -*-
"""军棋（陆战棋）。

支持**明棋**和**暗棋**：明棋双方棋子都看得见；暗棋里看不到对方的子，
发生碰撞后才翻面。两种模式的规则都完整。

棋盘 5 列 × 12 行。x 0..4，y 0..11。
    红方（先手）在下半区 y=6..11
    黑方（后手）在上半区 y=0..5

棋子编码（带符号整数）：
    +n 红方  -n 黑方
    n: 1 司令 2 军长 3 师长 4 旅长 5 团长 6 营长
       7 连长 8 排长 9 工兵 10 地雷 11 炸弹 12 军旗

规则要点（按标准陆战棋，少数细节做了简化，见 README）：
- 地雷、军旗不能动；进了大本营的棋子不能再动。
- 行营（camp）里的棋子不能被吃。
- 铁路线上可以直行任意格（不能拐弯）；工兵在铁路上可以拐弯。
- 吃子判定：
    军旗被任何子碰到 → 对方胜
    炸弹碰到任何子 → 同归于尽
    地雷：只有工兵能吃；其他子（含炸弹）碰地雷同归于尽
    其余按军衔比大小，同级同归于尽
- 一方军旗被吃、或没有可动的棋子 → 该方负。
"""

from __future__ import annotations

import random
import time

from .base import Game, MoveError, TimedSearch

# 军衔：数字越小官越大
SILING, JUNZHANG, SHIZHANG, LVZHANG, TUANZHANG = 1, 2, 3, 4, 5
YINGZHANG, LIANZHANG, PAIZHANG, GONGBING = 6, 7, 8, 9
DILEI, ZHADAN, JUNQI = 10, 11, 12

NAME = {
    1: "司令", 2: "军长", 3: "师长", 4: "旅长", 5: "团长", 6: "营长",
    7: "连长", 8: "排长", 9: "工兵", 10: "地雷", 11: "炸弹", 12: "军旗",
}

# 每种棋子的数量（每方）
COUNT = {1: 1, 2: 1, 3: 2, 4: 2, 5: 2, 6: 2, 7: 3, 8: 3, 9: 3, 10: 3, 11: 2, 12: 1}

VALUE = {1: 100, 2: 70, 3: 50, 4: 30, 5: 20, 6: 15, 7: 10, 8: 8, 9: 6, 10: 4, 11: 12, 12: 1000}

RAIL_ROWS = {1, 5, 6, 10}
RAIL_COLS = {0, 4}

# 行营
CAMPS = {
    (1, 2), (3, 2), (2, 3), (1, 4), (3, 4),
    (1, 7), (3, 7), (2, 8), (1, 9), (3, 9),
}

# 大本营
HQ = {1: {(1, 11), (3, 11)}, 2: {(1, 0), (3, 0)}}

ORTHO = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Junqi(Game):
    title = "军棋"

    def __init__(self, hidden: bool = False, seed: int | None = None) -> None:
        super().__init__(title=self.title, width=5, height=12, first_player=1)
        self.hidden = bool(hidden)
        self.seed = seed if seed is not None else random.randrange(1_000_000)
        self.rng = random.Random(self.seed)
        self.flags = {1: None, 2: None}
        self.setup()

    # ---------------- 布阵 ----------------
    def setup(self) -> None:
        self.board = [[0] * 5 for _ in range(12)]
        self.history = []
        self.winner = None
        self.to_play = 1
        self.last_move = None
        self.flags = {1: None, 2: None}
        self.known = {1: set(), 2: set()}   # 某一方"已经看破"的敌方棋子位置
        for side in (1, 2):
            self._place_side(side)

    def _cells_of(self, side: int) -> list[tuple[int, int]]:
        rows = range(6, 12) if side == 1 else range(0, 6)
        return [(x, y) for y in rows for x in range(5)]

    def _place_side(self, side: int) -> None:
        rng = self.rng
        rows = list(range(6, 12)) if side == 1 else list(range(0, 6))
        back_rows = rows[-2:] if side == 1 else rows[:2]
        front_row = rows[0] if side == 1 else rows[-1]

        pool: list[int] = []
        for t, n in COUNT.items():
            pool.extend([t] * n)

        cells = self._cells_of(side)
        rng.shuffle(cells)

        # 大本营只放军旗
        hq = list(HQ[side])
        flag_cell = rng.choice(hq)
        self.board[flag_cell[1]][flag_cell[0]] = self.signed(JUNQI, side)
        self.flags[side] = flag_cell
        pool.remove(JUNQI)

        def take(cell):
            cells.remove(cell)

        take(flag_cell)
        # 另一个大本营不放子（进去就动不了了，留给残局）
        for h in hq:
            if h != flag_cell and h in cells:
                cells.remove(h)

        # 地雷：只能放在最后两排
        mine_slots = [c for c in cells if c[1] in back_rows]
        rng.shuffle(mine_slots)
        for i in range(COUNT[DILEI]):
            c = mine_slots[i]
            self.board[c[1]][c[0]] = self.signed(DILEI, side)
            cells.remove(c)
        pool = [t for t in pool if t != DILEI]

        # 炸弹：不能放第一排（最前面那排）
        bomb_slots = [c for c in cells if c[1] != front_row]
        rng.shuffle(bomb_slots)
        for i in range(COUNT[ZHADAN]):
            c = bomb_slots[i]
            self.board[c[1]][c[0]] = self.signed(ZHADAN, side)
            cells.remove(c)
        pool = [t for t in pool if t != ZHADAN]

        rng.shuffle(pool)
        for t, c in zip(pool, cells):
            self.board[c[1]][c[0]] = self.signed(t, side)

    # ---------------- 规则 ----------------
    @staticmethod
    def side_of(v: int) -> int:
        return 1 if v > 0 else 2

    @staticmethod
    def type_of(v: int) -> int:
        return abs(v)

    @staticmethod
    def signed(t: int, side: int) -> int:
        return t if side == 1 else -t

    def in_hq(self, x: int, y: int, side: int | None = None) -> bool:
        if side is None:
            return (x, y) in HQ[1] or (x, y) in HQ[2]
        return (x, y) in HQ[side]

    def in_camp(self, x: int, y: int) -> bool:
        return (x, y) in CAMPS

    def on_rail(self, x: int, y: int) -> bool:
        return y in RAIL_ROWS or x in RAIL_COLS

    def _can_move(self, x: int, y: int) -> bool:
        v = self.board[y][x]
        if v == 0:
            return False
        t = self.type_of(v)
        if t in (DILEI, JUNQI):
            return False
        # 进了大本营就不能再动
        side = self.side_of(v)
        if self.in_hq(x, y):
            return False
        return True

    def _rail_reach(self, x: int, y: int, side: int) -> list[tuple[int, int]]:
        """铁路线上能走到的格子（不含起点）。"""
        out: list[tuple[int, int]] = []
        t = self.type_of(self.board[y][x])
        # 直线：所在铁路行 / 铁路列
        dirs = []
        if y in RAIL_ROWS:
            dirs += [(1, 0), (-1, 0)]
        if x in RAIL_COLS:
            dirs += [(0, 1), (0, -1)]
        for dx, dy in dirs:
            nx, ny = x + dx, y + dy
            while 0 <= nx < 5 and 0 <= ny < 12:
                w = self.board[ny][nx]
                if w == 0:
                    out.append((nx, ny))
                else:
                    if self.side_of(w) != side and not self.in_camp(nx, ny):
                        out.append((nx, ny))
                    break
                nx += dx
                ny += dy

        if t == GONGBING:
            # 工兵能拐弯：在铁路格之间 BFS
            seen = {(x, y)}
            stack = [(x, y)]
            while stack:
                cx, cy = stack.pop()
                for dx, dy in ORTHO:
                    nx, ny = cx + dx, cy + dy
                    if not (0 <= nx < 5 and 0 <= ny < 12):
                        continue
                    if (nx, ny) in seen or not self.on_rail(nx, ny):
                        continue
                    seen.add((nx, ny))
                    w = self.board[ny][nx]
                    if w == 0:
                        out.append((nx, ny))
                        stack.append((nx, ny))
                    else:
                        if self.side_of(w) != side and not self.in_camp(nx, ny):
                            out.append((nx, ny))
        return list(dict.fromkeys(out))

    def _moves_of(self, x: int, y: int) -> list[tuple[int, int, int, int]]:
        v = self.board[y][x]
        if v == 0 or not self._can_move(x, y):
            return []
        side = self.side_of(v)
        out: list[tuple[int, int, int, int]] = []

        # 一步
        for dx, dy in ORTHO:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < 5 and 0 <= ny < 12):
                continue
            w = self.board[ny][nx]
            if w == 0:
                # 不能挪进自己的大本营（进去就废了）
                if self.in_hq(nx, ny, side):
                    continue
                out.append((x, y, nx, ny))
            elif self.side_of(w) != side:
                if self.in_camp(nx, ny):
                    continue
                out.append((x, y, nx, ny))

        # 铁路
        if self.on_rail(x, y):
            for nx, ny in self._rail_reach(x, y, side):
                if (nx, ny) == (x, y):
                    continue
                w = self.board[ny][nx]
                if w != 0 and self.side_of(w) == side:
                    continue
                if w != 0 and self.in_camp(nx, ny):
                    continue
                out.append((x, y, nx, ny))
        return out

    def legal_moves(self) -> list[tuple[int, int, int, int]]:
        side = self.to_play
        moves = []
        for y in range(12):
            for x in range(5):
                v = self.board[y][x]
                if v != 0 and self.side_of(v) == side:
                    moves.extend(self._moves_of(x, y))
        return moves

    # ---------------- 吃子判定 ----------------
    @staticmethod
    def resolve(attacker: int, defender: int) -> tuple[str, bool, bool]:
        """返回 (结果, 攻方是否存活, 守方是否存活)。

        结果：'win' 攻方胜 / 'lose' 攻方死 / 'both' 同归于尽 / 'flag' 夺旗。
        """
        at, dt = abs(attacker), abs(defender)
        if dt == JUNQI:
            return "flag", True, False
        if at == ZHADAN or dt == ZHADAN:
            return "both", False, False
        if dt == DILEI:
            if at == GONGBING:
                return "win", True, False
            return "both", False, False
        if at == dt:
            return "both", False, False
        return ("win", True, False) if at < dt else ("lose", False, True)

    # ---------------- 落子 ----------------
    def apply(self, move) -> None:
        if self.winner is not None:
            raise MoveError("这盘已经结束了")
        x, y, nx, ny = move
        if not (0 <= x < 5 and 0 <= y < 12 and 0 <= nx < 5 and 0 <= ny < 12):
            raise MoveError("走出棋盘了")
        v = self.board[y][x]
        if v == 0:
            raise MoveError("那个位置没有棋子")
        if self.side_of(v) != self.to_play:
            raise MoveError("现在不是这方走")
        if (x, y, nx, ny) not in self._moves_of(x, y):
            raise MoveError("这一步不合规矩")

        defender = self.board[ny][nx]
        side = self.side_of(v)
        rec = {"from": [x, y], "to": [nx, ny], "player": side, "piece": abs(v), "captured": 0,
               "result": "move"}
        # 暗棋：已知信息要跟着棋子走
        if self.hidden:
            for s in (1, 2):
                if (x, y) in self.known[s]:
                    self.known[s].discard((x, y))
                    self.known[s].add((nx, ny))
                else:
                    self.known[s].discard((nx, ny))
        if defender == 0:
            self.board[ny][nx] = v
            self.board[y][x] = 0
        else:
            res, alive_a, alive_d = self.resolve(v, defender)
            rec.update(result=res, captured=abs(defender))
            if res == "flag":
                self.board[ny][nx] = v
                self.board[y][x] = 0
                self.winner = side
                rec["note"] = "夺旗"
            elif res == "win":
                self.board[ny][nx] = v
                self.board[y][x] = 0
            elif res == "lose":
                self.board[y][x] = 0
            else:  # both
                self.board[y][x] = 0
                self.board[ny][nx] = 0
            # 打过了，双方都看清了对面是什么
            if self.hidden:
                for s in (1, 2):
                    self.known[s].add((nx, ny))
                    self.known[s].discard((x, y))
            rec["revealed"] = [abs(v), abs(defender)]
        self.history.append(rec)
        self.last_move = (nx, ny)
        if self.winner is None:
            self.to_play = 3 - side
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
        cap = h["captured"]
        res = h["result"]
        if res == "move":
            self.board[ny][nx] = 0
        elif res == "win":
            self.board[ny][nx] = self.signed(cap, 3 - side)
        elif res == "lose":
            self.board[ny][nx] = self.signed(cap, 3 - side)
        elif res == "both":
            self.board[ny][nx] = 0
        elif res == "flag":
            self.board[ny][nx] = self.signed(cap, 3 - side)
        self.to_play = side
        self.winner = None
        self.last_move = (x, y)
        return True

    def check_end(self) -> int | None:
        for side in (1, 2):
            if self.flags[side] and self.board[self.flags[side][1]][self.flags[side][0]] != self.signed(JUNQI, side):
                return 3 - side
        if not self.legal_moves():
            return 3 - self.to_play
        return None

    # ---------------- 评估 ----------------
    def _evaluate(self, side: int) -> int:
        score = 0
        for y in range(12):
            for x in range(5):
                v = self.board[y][x]
                if v == 0:
                    continue
                s = self.side_of(v)
                t = self.type_of(v)
                val = VALUE[t]
                # 往前压一点
                if t not in (DILEI, JUNQI):
                    advance = (11 - y) if s == 1 else y
                    val += advance * 1.5
                score += val if s == side else -val
        return score

    def _ordered(self):
        moves = self.legal_moves()
        scored = []
        for m in moves:
            cap = self.board[m[3]][m[2]]
            s = VALUE[abs(cap)] * 8 if cap else 0
            scored.append((s, m))
        scored.sort(key=lambda z: -z[0])
        return [m for _, m in scored]

    def _negamax(self, depth: int, alpha: int, beta: int, side: int, timer: TimedSearch):
        if timer.expired():
            return self._evaluate(side), None
        if depth == 0:
            return self._evaluate(side), None
        moves = self._ordered()
        if not moves:
            return -10**9 + (10 - depth), None
        best, best_mv = -10**9, moves[0]
        for m in moves:
            if timer.expired():
                break
            snapshot = self._snapshot()
            try:
                self.apply(m)
            except MoveError:
                self._restore(snapshot)
                continue
            if self.winner is not None:
                sc = 10**9 - (10 - depth) if self.winner == side else -10**9 + (10 - depth)
                self._restore(snapshot)
                if sc > best:
                    best, best_mv = sc, m
                continue
            sc, _ = self._negamax(depth - 1, -beta, -alpha, 3 - side, timer)
            sc = -sc
            self._restore(snapshot)
            if sc > best:
                best, best_mv = sc, m
            alpha = max(alpha, sc)
            if alpha >= beta:
                break
        return best, best_mv

    def _snapshot(self):
        return ([row[:] for row in self.board], self.to_play, self.winner,
                list(self.history), self.last_move)

    def _restore(self, snap) -> None:
        board, to_play, winner, hist, last = snap
        self.board = [row[:] for row in board]
        self.to_play = to_play
        self.winner = winner
        self.history = list(hist)
        self.last_move = last

    def choose_move(self, think_ms: int = 1500, style: str = "normal"):
        if self.winner is not None:
            return None
        moves = self.legal_moves()
        if not moves:
            return None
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

    # ---------------- 序列化 ----------------
    UNKNOWN = 88   # 暗棋里"还没看破的敌方棋子"的占位值

    def to_state(self, viewer: int | None = None) -> dict:
        st = super().to_state(viewer)
        if self.hidden and viewer in (1, 2):
            view = []
            for y in range(12):
                row = []
                for x in range(5):
                    v = self.board[y][x]
                    if v != 0 and self.side_of(v) != viewer and (x, y) not in self.known[viewer]:
                        row.append(self.UNKNOWN if self.side_of(v) == 1 else -self.UNKNOWN)
                    else:
                        row.append(v)
                view.append(row)
            st["board"] = view
        st.update({
            "hidden": self.hidden,
            "in_check": False,
            "move_count": len(self.history),
            "history": self.history,
        })
        return st
