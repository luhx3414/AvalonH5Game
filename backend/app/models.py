from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class Phase(str, Enum):
    """游戏阶段，贯穿整个房间生命周期。"""

    LOBBY = "lobby"  # 等待玩家加入 / 房主配置角色
    NIGHT_INFO = "night_info"  # 夜晚信息确认阶段
    TEAM_BUILD = "team_build"  # 队长组队
    VOTE = "vote"  # 全员投票
    MISSION = "mission"  # 任务执行（提交成功/失败）
    MISSION_RESULT = "mission_result"  # 单次任务结果公布
    ASSASSINATION = "assassination"  # 刺杀阶段
    GAME_OVER = "game_over"  # 游戏结束


class Role(str, Enum):
    """
    阿瓦隆角色枚举（依据 docs/rule.md）
    - 好人：梅林、派西维尔、忠臣
    - 坏人：刺客、莫甘娜、爪牙、奥伯伦
    """

    MERLIN = "merlin"       # 梅林：夜晚看到所有坏人（含奥伯伦）
    PERCIVAL = "perceval"   # 派西维尔：夜晚看到梅林/莫甘娜（无法区分）
    SERVANT = "servant"     # 忠臣：无夜晚信息
    ASSASSIN = "assassin"   # 刺客：知道其他坏人（不含奥伯伦），刺杀阶段可操作
    MORGANA = "morgana"     # 莫甘娜：被派西维尔看到，知道其他坏人（不含奥伯伦）
    MINION = "minion"       # 爪牙：知道其他坏人（不含奥伯伦）
    OBERON = "oberon"       # 奥伯伦：不知道其他坏人，其他坏人也不知道他


# 胜利条件（依据 docs/rule.md）
REQUIRED_SUCCESS_COUNT = 3  # 好人需 3 次任务成功
REQUIRED_FAIL_COUNT = 3     # 坏人需 3 次任务失败


@dataclass
class MissionHistoryItem:
    """
    单次任务结果，用于任务历史统计。
    判定规则：≥1 张失败 → 任务失败，否则 → 任务成功
    """

    round_index: int  # 第几次任务（1-based）
    success_count: int
    fail_count: int
    approved_team: bool  # 当轮队伍是否表决通过


@dataclass
class RoomState:
    """
    房间整体状态，满足 PRD & T2.1 需求：
    - roomId
    - currentPhase
    - taskHistory
    - currentLeader
    - playerCount
    - 角色人数配置（由房主自定义，用于后续角色分配）
    """

    room_id: str
    created_at: datetime
    owner_id: str

    current_phase: Phase = Phase.LOBBY
    current_leader_index: int = 0  # 在 players_order 列表中的索引
    current_round_index: int = 1  # 第几轮任务（1-based）

    # 当前轮队伍（队长提交后）
    current_team: List[str] = field(default_factory=list)

    # 当前轮投票/提交（按 playerId 记录）
    current_votes: Dict[str, bool] = field(default_factory=dict)
    current_submissions: Dict[str, bool] = field(default_factory=dict)

    # 玩家顺序 & 计数（玩家详细状态在 PlayerState 中定义，见 T2.2）
    players_order: List[str] = field(default_factory=list)

    # 任务历史
    task_history: List[MissionHistoryItem] = field(default_factory=list)

    # 房主配置的角色人数：如 {"merlin": 1, "perceval": 1, ...}
    role_counts: Dict[Role, int] = field(default_factory=dict)

    # 游戏控制标记
    started: bool = False
    finished: bool = False
    winner: Optional[str] = None  # "good" / "evil" / None

    # 刺杀结果（仅当游戏因刺杀阶段结束时有效）
    assassination_hit_merlin: Optional[bool] = None  # True=刺中梅林, False=刺错, None=非刺杀结束

    @property
    def player_count(self) -> int:
        return len(self.players_order)


@dataclass
class PlayerState:
    """
    玩家状态，满足 PRD & T2.2 需求：
    - playerId
    - role
    - voteStatus
    - taskSubmitStatus
    - isLeader
    - isAlive
    """

    player_id: str
    room_id: str
    name: str

    role: Optional[Role] = None
    is_leader: bool = False
    is_alive: bool = True

    # 最近一轮的投票与任务提交状态
    vote_status: Optional[bool] = None  # True=赞成, False=反对, None=未投
    task_submit_status: Optional[bool] = None  # True=成功, False=失败, None=未提交

    # 是否已在夜晚信息阶段“确认已知”
    night_info_confirmed: bool = False


@dataclass
class PhaseState:
    """
    阶段状态（T2.3）：
    - currentPhase
    - phaseStartTime
    - requiredTaskPlayers
    - votes
    - submissions
    """

    room_id: str
    current_phase: Phase
    phase_start_time: datetime

    required_task_players: int = 0

    # 每轮投票 / 提交结果（按 playerId 记录）
    votes: Dict[str, bool] = field(default_factory=dict)
    submissions: Dict[str, bool] = field(default_factory=dict)


