"""
阿瓦隆游戏规则（依据 docs/rule.md）

- 阵营与胜利条件
- 角色夜晚可见信息
- 任务成功/失败判定
- 刺杀阶段规则
"""
from __future__ import annotations

from .models import Role

# ---------- 阵营 ----------
GOOD_ROLES = {Role.MERLIN, Role.PERCIVAL, Role.SERVANT}
EVIL_ROLES = {Role.ASSASSIN, Role.MORGANA, Role.MINION, Role.OBERON}

# 坏人中「互相可见」的角色（不含奥伯伦）
EVIL_VISIBLE_TO_EACH_OTHER = {Role.ASSASSIN, Role.MORGANA, Role.MINION}

# 梅林可见的坏人（含奥伯伦）
MERLIN_VISIBLE_EVIL = {Role.ASSASSIN, Role.MORGANA, Role.MINION, Role.OBERON}

# 派西维尔可见：梅林 + 莫甘娜（两人，无法区分）
PERCIVAL_VISIBLE_ROLES = {Role.MERLIN, Role.MORGANA}


def is_good(role: Role) -> bool:
    return role in GOOD_ROLES


def is_evil(role: Role) -> bool:
    return role in EVIL_ROLES


# 胜利条件（与 models.REQUIRED_* 一致，供后续任务判定使用）
REQUIRED_SUCCESS_COUNT = 3
REQUIRED_FAIL_COUNT = 3

# 可选：连续 5 次投票失败 → 坏人直接胜利（暂不实现）
MAX_VOTE_REJECT_COUNT = 5

# 每轮任务所需人数（依据阿瓦隆标准规则，5-10 人）
MISSION_SIZES: dict[int, list[int]] = {
    5: [2, 3, 2, 3, 3],
    6: [2, 3, 4, 3, 4],
    7: [2, 3, 3, 4, 4],
    8: [3, 4, 4, 5, 5],
    9: [3, 4, 4, 5, 5],
    10: [3, 4, 4, 5, 5],
}


def get_required_task_players(player_count: int, round_index: int) -> int:
    """获取第 round_index 轮（1-based）任务所需人数"""
    sizes = MISSION_SIZES.get(player_count, MISSION_SIZES.get(8, [3, 4, 4, 5, 5]))
    idx = min(round_index - 1, len(sizes) - 1)
    return sizes[idx]


def get_night_visible_roles(
    player_id: str,
    player_role: Role,
    room_players: list[tuple[str, Role]],
) -> list[dict]:
    """
    根据 docs/rule.md 返回玩家在夜晚阶段可见的信息。

    规则：
    1. 梅林：看到所有坏人（含奥伯伦）
    2. 坏人（刺客/莫甘娜/爪牙）：互相看到彼此（不含奥伯伦）
    3. 派西维尔：看到两名玩家是「梅林 / 莫甘娜」（无法区分）
    4. 奥伯伦：不看到任何人
    5. 忠臣：无任何夜晚信息
    """
    result: list[dict] = []

    if player_role == Role.MERLIN:
        # 梅林：看到所有坏人（含奥伯伦）
        for pid, role in room_players:
            if pid != player_id and role in MERLIN_VISIBLE_EVIL:
                result.append({"playerId": pid, "role": role.value, "hint": "坏人"})

    elif player_role == Role.PERCIVAL:
        # 派西维尔：看到梅林和莫甘娜（两人，无法区分真假）
        for pid, role in room_players:
            if role in PERCIVAL_VISIBLE_ROLES:
                result.append({"playerId": pid, "role": role.value, "hint": "梅林或莫甘娜"})

    elif player_role in EVIL_VISIBLE_TO_EACH_OTHER:
        # 刺客/莫甘娜/爪牙：互相看到彼此（不含奥伯伦）
        for pid, role in room_players:
            if pid == player_id:
                continue
            if role in EVIL_VISIBLE_TO_EACH_OTHER:
                result.append({"playerId": pid, "role": role.value, "hint": "队友"})

    # 奥伯伦、忠臣：无额外可见信息
    return result
