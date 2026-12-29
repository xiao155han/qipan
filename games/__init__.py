# -*- coding: utf-8 -*-
"""棋类规则与 AI 的注册表。

每个模块暴露一个 Game 类，统一接口见 base.Game。
"""

from .base import Game, MoveError
from .go import Go
from .gomoku import Gomoku
from .junqi import Junqi
from .xiangqi import Xiangqi

REGISTRY: dict[str, type[Game]] = {
    "gomoku": Gomoku,
    "xiangqi": Xiangqi,
    "junqi": Junqi,
    "go": Go,
}


def create(name: str, **opts) -> Game:
    if name not in REGISTRY:
        raise MoveError(f"不认识的棋种：{name}")
    return REGISTRY[name](**opts)


def catalog() -> list[dict]:
    out = []
    for key, cls in REGISTRY.items():
        out.append({"key": key, "title": cls.title, "ready": True})
    return out
