# -*- coding: utf-8 -*-
"""所有棋种共用的接口。

约定：
- 棋子用整数表示：0 空、1 先手（黑）、2 后手（白）。
- 坐标一律用 (x, y)，x 是列（左→右），y 是行（上→下），从 0 开始。
- apply() 只负责"这一步合不合法 + 落子"，不做胜负之外的任何 UI 逻辑。
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


class MoveError(Exception):
    """非法走法。"""


@dataclass
class Game:
    title: str = "棋"
    # 谁先手：1 = 先手方，2 = 后手方
    first_player: int = 1
    # 棋盘尺寸（围棋/象棋会覆盖）
    width: int = 0
    height: int = 0

    def __post_init__(self) -> None:
        self.board: list[list[int]] = [[0] * self.width for _ in range(self.height)]
        self.to_play: int = self.first_player
        self.winner: int | None = None
        self.history: list[dict] = []
        self.last_move: tuple[int, int] | None = None
        self.started_at: float = time.time()

    # ---------- 规则接口（子类实现） ----------
    def legal_moves(self) -> list[tuple[int, int]]:
        raise NotImplementedError

    def is_legal(self, move: tuple[int, int]) -> bool:
        return move in self.legal_moves()

    def apply(self, move: tuple[int, int]) -> None:
        """落子并切换手番；不合法就抛 MoveError。"""
        raise NotImplementedError

    def check_end(self) -> int | None:
        """返回赢家（1/2），和棋返回 0，未结束返回 None。"""
        raise NotImplementedError

    def undo(self) -> bool:
        """撤销最后一步。返回是否真的撤了。"""
        if not self.history:
            return False
        last = self.history.pop()
        self.board[last["y"]][last["x"]] = 0
        self.to_play = last["player"]
        self.winner = None
        self.last_move = (self.history[-1]["x"], self.history[-1]["y"]) if self.history else None
        return True

    # ---------- AI 接口 ----------
    def choose_move(self, think_ms: int = 1500, style: str = "normal") -> tuple[int, int] | None:
        raise NotImplementedError

    # ---------- 对外序列化 ----------
    def to_state(self, viewer: int | None = None) -> dict[str, Any]:
        return {
            "title": self.title,
            "width": self.width,
            "height": self.height,
            "board": self.board,
            "to_play": self.to_play,
            "winner": self.winner,
            "last_move": list(self.last_move) if self.last_move else None,
            "history": self.history,
            "over": self.winner is not None,
        }

    # ---------- 小工具 ----------
    def inside(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def _push(self, x: int, y: int, player: int, note: str = "") -> None:
        self.board[y][x] = player
        self.last_move = (x, y)
        self.history.append({"x": x, "y": y, "player": player, "note": note})
        self.to_play = 3 - player


@dataclass
class TimedSearch:
    """给 AI 用的"想到这个时间就停"的计时器。"""

    budget_ms: int
    started: float = field(default_factory=time.time)

    def expired(self) -> bool:
        return (time.time() - self.started) * 1000 >= self.budget_ms
