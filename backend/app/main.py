from __future__ import annotations

from pathlib import Path
from uuid import uuid4
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .models import RoomState, PlayerState, Role, Phase, MissionHistoryItem
from . import storage
import random

app = FastAPI(title="Avalon H5 Judge")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StartGameBody(BaseModel):
    """房主提交开始游戏时的角色人数配置 (T3.3a / T3.3b)"""
    player_id: str
    role_counts: dict[str, int] = {}  # e.g. {"merlin": 1, "servant": 3, ...}

APP_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = APP_ROOT / "frontend"

@app.on_event("startup")
async def _startup() -> None:
    # 初始化内存存储 + JSON 快照目录（backend/data）
    storage.init_store(APP_ROOT / "backend")


@app.get("/ping")
def ping() -> dict:
    return {"message": "pong"}


@app.get("/rules")
def get_rules() -> dict:
    """
    返回游戏规则摘要（依据 docs/rule.md），供前端展示
    """
    from .models import REQUIRED_SUCCESS_COUNT, REQUIRED_FAIL_COUNT

    return {
        "victory": {
            "good": f"好人需 {REQUIRED_SUCCESS_COUNT} 次任务成功，且刺客未刺中梅林",
            "evil": f"坏人需 {REQUIRED_FAIL_COUNT} 次任务失败，或好人完成 {REQUIRED_SUCCESS_COUNT} 次任务后刺客刺中梅林",
        },
        "nightInfo": {
            "merlin": "看到所有坏人（含奥伯伦）",
            "perceval": "看到两名玩家是「梅林 / 莫甘娜」（无法区分）",
            "servant": "无夜晚信息",
            "assassin": "知道其他坏人（不含奥伯伦）",
            "morgana": "知道其他坏人（不含奥伯伦），会被派西维尔看到",
            "minion": "知道其他坏人（不含奥伯伦）",
            "oberon": "不知道其他坏人，其他坏人也不知道他",
        },
        "missionRule": "≥1 张失败 → 任务失败，否则 → 任务成功",
    }


@app.post("/rooms")
def create_room() -> JSONResponse:
    """
    房间创建接口 (T3.1)
    - 生成 roomId
    - 初始化 RoomState
    - 返回房间链接信息（前端可用 roomId 生成分享链接）
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    # 简单生成不重复的短 roomId
    for _ in range(5):
        room_id = uuid4().hex[:6]
        if room_id not in store.rooms:
            break
    else:
        raise HTTPException(status_code=500, detail="Failed to generate room id")

    room = RoomState(room_id=room_id, created_at=datetime.utcnow(), owner_id="")
    store.rooms[room_id] = room
    store.save()

    # 只返回 roomId，链接由前端根据实际 host 组合，避免服务器硬编码域名
    return JSONResponse({"roomId": room_id})


@app.get("/rooms/{room_id}")
def get_room(room_id: str, player_id: str | None = Query(None)) -> JSONResponse:
    """
    查看房间状态（用于调试）
    - 若提供 player_id，则额外返回当前玩家的昵称和角色（便于大厅/恢复时展示「您是谁」）
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    players_with_names = [
        {"playerId": pid, "name": store.players[pid].name if pid in store.players else "?"}
        for pid in room.players_order
    ]

    from .game_rules import get_required_task_players

    payload = {
        "roomId": room.room_id,
        "playerCount": room.player_count,
        "ownerId": room.owner_id,
        "started": room.started,
        "currentPhase": room.current_phase.value,
        "players": room.players_order,
        "playersWithNames": players_with_names,
        "currentRoundIndex": room.current_round_index,
        "currentTeam": room.current_team,
        "requiredTaskPlayers": get_required_task_players(room.player_count, room.current_round_index),
        "currentLeaderIndex": room.current_leader_index,
        "currentLeaderId": (
            room.players_order[room.current_leader_index]
            if room.players_order and 0 <= room.current_leader_index < len(room.players_order)
            else None
        ),
        "votedCount": len(room.current_votes),
        "submittedCount": len(room.current_submissions),
        "taskHistory": [
            {"round": h.round_index, "success": h.success_count, "fail": h.fail_count, "approved": h.approved_team}
            for h in room.task_history
        ],
        "winner": room.winner,
        "assassinationHitMerlin": room.assassination_hit_merlin,
    }

    if player_id and player_id in store.players and store.players[player_id].room_id == room_id:
        p = store.players[player_id]
        payload["currentPlayer"] = {
            "playerId": p.player_id,
            "playerName": p.name,
            "role": p.role.value if p.role else None,
            "isOwner": room.owner_id == player_id,
            "hasVoted": player_id in room.current_votes,
            "hasSubmitted": player_id in room.current_submissions,
            "isInTeam": player_id in room.current_team,
        }

    return JSONResponse(payload)


@app.post("/rooms/{room_id}/join")
def join_room(room_id: str, name: str = Query(...)) -> JSONResponse:
    """
    玩家加入房间接口 (T3.2)
    - 前端提供昵称 name
    - 后端生成 playerId
    - 将玩家加入 roomState 和全局 players 列表
    - 第一个玩家自动成为房主
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    if room.started:
        raise HTTPException(status_code=400, detail="Game already started")

    # 生成 playerId
    player_id = uuid4().hex[:8]
    # 避免撞 id（极小概率）
    while player_id in store.players:
        player_id = uuid4().hex[:8]

    player = PlayerState(player_id=player_id, room_id=room_id, name=name)
    store.players[player_id] = player

    room.players_order.append(player_id)
    # 第一个加入的玩家视为房主
    if not room.owner_id:
        room.owner_id = player_id

    store.save()

    return JSONResponse(
        {
            "roomId": room_id,
            "playerId": player_id,
            "playerName": name,
            "isOwner": room.owner_id == player_id,
            "playerCount": room.player_count,
        }
    )


@app.post("/rooms/{room_id}/start")
def start_game(room_id: str, body: StartGameBody) -> JSONResponse:
    """
    房主提交角色人数配置并开始游戏 (T3.3a / T3.3b)
    - 仅房主可调用
    - 校验 角色总人数 = 玩家总数，不符则 400 禁止开始
    - 通过则保存 role_counts，供 T4.1a 随机分配角色
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")
    if room.owner_id != body.player_id:
        raise HTTPException(status_code=403, detail="Only room owner can start game")
    if room.started:
        raise HTTPException(status_code=400, detail="Game already started")

    # 只接受已知角色名，忽略其它 key
    role_name_to_enum = {r.value: r for r in Role}
    counts: dict[Role, int] = {}
    for name, cnt in body.role_counts.items():
        if name in role_name_to_enum and isinstance(cnt, int) and cnt >= 0:
            counts[role_name_to_enum[name]] = cnt

    total = sum(counts.values())
    if total != room.player_count:
        raise HTTPException(
            status_code=400,
            detail=f"角色总人数({total})与玩家总数({room.player_count})不符，无法开始游戏",
        )

    room.role_counts = counts

    # T4.1a: 根据配置随机分配角色
    assign_roles(room, store, counts)

    room.started = True
    room.current_phase = Phase.NIGHT_INFO
    store.save()

    return JSONResponse({"ok": True, "roleCounts": {k.value: v for k, v in counts.items()}})


def assign_roles(room: RoomState, store, role_counts: dict[Role, int]) -> None:
    """
    T4.1a: 根据房主配置的角色人数，随机分配具体玩家角色
    - 标记好人/坏人/刺客信息
    """
    # 构建角色列表：如 [MERLIN, MERLIN, SERVANT, SERVANT, ...]
    role_pool: list[Role] = []
    for role, count in role_counts.items():
        role_pool.extend([role] * count)

    # 打乱顺序
    random.shuffle(role_pool)

    # 分配给玩家
    for idx, player_id in enumerate(room.players_order):
        if player_id in store.players and idx < len(role_pool):
            store.players[player_id].role = role_pool[idx]


@app.get("/rooms/{room_id}/players/{player_id}")
def get_player_state(room_id: str, player_id: str) -> JSONResponse:
    """
    T3.4: 刷新/断线恢复接口
    - 通过 playerId + roomId 请求当前状态
    - 返回房间状态和玩家身份，用于恢复界面
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    player = store.players.get(player_id)
    if player is None or player.room_id != room_id:
        raise HTTPException(status_code=404, detail="Player not found in this room")

    # 返回房间状态 + 玩家身份（仅该玩家可见的信息）
    players_with_names = [
        {"playerId": pid, "name": store.players[pid].name if pid in store.players else "?"}
        for pid in room.players_order
    ]

    return JSONResponse({
        "roomId": room.room_id,
        "playerId": player_id,
        "playerName": player.name,
        "isOwner": room.owner_id == player_id,
        "currentPhase": room.current_phase.value,
        "playerCount": room.player_count,
        "started": room.started,
        "role": player.role.value if player.role else None,
        "playersWithNames": players_with_names,
        "nightInfoConfirmed": player.night_info_confirmed,
        "taskHistory": [
            {"round": h.round_index, "success": h.success_count, "fail": h.fail_count, "approved": h.approved_team}
            for h in room.task_history
        ],
        "votedCount": len(room.current_votes),
    })


@app.get("/rooms/{room_id}/players/{player_id}/night-info")
def get_night_info(room_id: str, player_id: str) -> JSONResponse:
    """
    T4.2: 获取玩家在夜晚阶段可见的信息（依据 docs/rule.md）
    1. 梅林：看到所有坏人（含奥伯伦）
    2. 坏人（刺客/莫甘娜/爪牙）：互相看到彼此（不含奥伯伦）
    3. 派西维尔：看到两名玩家是「梅林 / 莫甘娜」（无法区分）
    4. 奥伯伦、忠臣：无额外可见信息
    """
    from .game_rules import get_night_visible_roles

    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    player = store.players.get(player_id)
    if player is None or player.room_id != room_id or not player.role:
        raise HTTPException(status_code=404, detail="Player not found or role not assigned")

    room_players = [
        (pid, store.players[pid].role)
        for pid in room.players_order
        if pid in store.players and store.players[pid].role
    ]
    visible_roles = get_night_visible_roles(player_id, player.role, room_players)

    return JSONResponse({"visibleRoles": visible_roles})


@app.post("/rooms/{room_id}/players/{player_id}/confirm-night")
def confirm_night_info(room_id: str, player_id: str) -> JSONResponse:
    """
    T4.2: 玩家确认夜晚信息已知
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    player = store.players.get(player_id)
    if player is None or player.room_id != room_id:
        raise HTTPException(status_code=404, detail="Player not found")

    if room.current_phase != Phase.NIGHT_INFO:
        raise HTTPException(status_code=400, detail="Not in night info phase")

    player.night_info_confirmed = True
    store.save()

    # 检查是否所有人都确认了，如果是则进入下一阶段（T5.1 队长轮转）
    all_confirmed = all(
        store.players[pid].night_info_confirmed
        for pid in room.players_order
        if pid in store.players
    )
    if all_confirmed:
        room.current_phase = Phase.TEAM_BUILD
        # T5.1: 设置第一个队长
        room.current_leader_index = 0
        if room.players_order:
            leader_id = room.players_order[0]
            if leader_id in store.players:
                store.players[leader_id].is_leader = True
        store.save()

    return JSONResponse({"ok": True, "allConfirmed": all_confirmed})


class TeamBuildBody(BaseModel):
    """队长提交队伍 (T5.2)"""
    player_id: str
    member_ids: list[str]


@app.post("/rooms/{room_id}/team")
def submit_team(room_id: str, body: TeamBuildBody) -> JSONResponse:
    """
    T5.2: 队长提交任务队伍
    - 仅队长可调用
    - 校验人数 = 本轮所需人数
    - 校验所有成员在房间内
    """
    from .game_rules import get_required_task_players

    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if room.current_phase != Phase.TEAM_BUILD:
        raise HTTPException(status_code=400, detail="Not in team build phase")

    leader_id = room.players_order[room.current_leader_index] if room.players_order else None
    if body.player_id != leader_id:
        raise HTTPException(status_code=403, detail="Only leader can submit team")

    required = get_required_task_players(room.player_count, room.current_round_index)
    if len(body.member_ids) != required:
        raise HTTPException(
            status_code=400,
            detail=f"本轮需选择 {required} 人，当前选择了 {len(body.member_ids)} 人",
        )

    valid_ids = set(room.players_order)
    for pid in body.member_ids:
        if pid not in valid_ids:
            raise HTTPException(status_code=400, detail=f"玩家 {pid} 不在房间内")

    room.current_team = list(body.member_ids)
    room.current_votes = {}
    room.current_phase = Phase.VOTE
    store.save()

    return JSONResponse({"ok": True, "team": room.current_team})


class VoteBody(BaseModel):
    """玩家投票 (T6.1)"""
    player_id: str
    approve: bool  # True=赞成, False=反对


@app.post("/rooms/{room_id}/vote")
def submit_vote(room_id: str, body: VoteBody) -> JSONResponse:
    """
    T6.1: 玩家对队伍投票（匿名记录）
    - 所有玩家可投票
    - 超过半数同意 → 进入任务执行
    - 否则 → 更换队长重新组队
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if room.current_phase != Phase.VOTE:
        raise HTTPException(status_code=400, detail="Not in vote phase")

    player = store.players.get(body.player_id)
    if player is None or player.room_id != room_id:
        raise HTTPException(status_code=404, detail="Player not found")

    if body.player_id in room.current_votes:
        raise HTTPException(status_code=400, detail="Already voted")

    room.current_votes[body.player_id] = body.approve
    store.save()

    # T6.3: 检查是否所有人都投票了
    all_voted = len(room.current_votes) >= room.player_count
    approved = False
    next_phase = None

    if all_voted:
        approve_count = sum(1 for v in room.current_votes.values() if v)
        approved = approve_count > room.player_count // 2
        if approved:
            room.current_phase = Phase.MISSION
            room.current_submissions = {}
            next_phase = "mission"
        else:
            # 更换队长，回到组队阶段
            room.current_leader_index = (room.current_leader_index + 1) % room.player_count
            for pid in room.players_order:
                if pid in store.players:
                    store.players[pid].is_leader = pid == room.players_order[room.current_leader_index]
            room.current_phase = Phase.TEAM_BUILD
            room.current_team = []
            room.current_votes = {}
            next_phase = "team_build"
        store.save()

    return JSONResponse({
        "ok": True,
        "votedCount": len(room.current_votes),
        "allVoted": all_voted,
        "approved": approved if all_voted else None,
        "nextPhase": next_phase,
    })


class MissionSubmitBody(BaseModel):
    """任务成员提交 (T7.1)"""
    player_id: str
    success: bool  # True=成功, False=失败（好人只能 True）


@app.post("/rooms/{room_id}/mission")
def submit_mission(room_id: str, body: MissionSubmitBody) -> JSONResponse:
    """
    T7.1: 任务成员提交（好人只能成功，坏人可选成功/失败）
    T7.4: 所有人提交后统计结果，更新历史，检查胜利条件
    """
    from .game_rules import is_good, REQUIRED_SUCCESS_COUNT, REQUIRED_FAIL_COUNT

    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if room.current_phase != Phase.MISSION:
        raise HTTPException(status_code=400, detail="Not in mission phase")

    player = store.players.get(body.player_id)
    if player is None or player.room_id != room_id:
        raise HTTPException(status_code=404, detail="Player not found")

    if body.player_id not in room.current_team:
        raise HTTPException(status_code=400, detail="Not in current mission team")

    if body.player_id in room.current_submissions:
        raise HTTPException(status_code=400, detail="Already submitted")

    if player.role and is_good(player.role) and not body.success:
        raise HTTPException(status_code=400, detail="好人只能提交成功")

    room.current_submissions[body.player_id] = body.success
    store.save()

    # T7.4: 检查是否所有任务成员都提交了
    all_submitted = len(room.current_submissions) >= len(room.current_team)
    mission_success = False
    next_phase = None

    if all_submitted:
        success_count = sum(1 for v in room.current_submissions.values() if v)
        fail_count = len(room.current_submissions) - success_count
        mission_success = fail_count == 0

        room.task_history.append(
            MissionHistoryItem(
                round_index=room.current_round_index,
                success_count=success_count,
                fail_count=fail_count,
                approved_team=True,
            )
        )

        success_total = sum(1 for h in room.task_history if h.fail_count == 0)
        fail_total = sum(1 for h in room.task_history if h.fail_count > 0)

        if fail_total >= REQUIRED_FAIL_COUNT:
            room.winner = "evil"
            room.current_phase = Phase.GAME_OVER
            room.finished = True
            next_phase = "game_over"
        elif success_total >= REQUIRED_SUCCESS_COUNT:
            room.current_phase = Phase.ASSASSINATION
            next_phase = "assassination"
        else:
            room.current_phase = Phase.MISSION_RESULT
            next_phase = "mission_result"
        store.save()

    return JSONResponse({
        "ok": True,
        "submittedCount": len(room.current_submissions),
        "allSubmitted": all_submitted,
        "missionSuccess": mission_success if all_submitted else None,
        "nextPhase": next_phase,
    })


class NextRoundBody(BaseModel):
    """进入下一轮 (T8.2)"""
    player_id: str


@app.post("/rooms/{room_id}/next-round")
def next_round(room_id: str, body: NextRoundBody) -> JSONResponse:
    """
    T8.2: 任务结果公布后，进入下一轮（轮转队长、重置状态）
    """
    from .game_rules import get_required_task_players

    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if room.current_phase != Phase.MISSION_RESULT:
        raise HTTPException(status_code=400, detail="Not in mission result phase")

    room.current_round_index += 1
    room.current_leader_index = (room.current_leader_index + 1) % room.player_count
    for pid in room.players_order:
        if pid in store.players:
            store.players[pid].is_leader = pid == room.players_order[room.current_leader_index]
    room.current_team = []
    room.current_votes = {}
    room.current_submissions = {}
    room.current_phase = Phase.TEAM_BUILD
    store.save()

    return JSONResponse({"ok": True, "nextPhase": "team_build"})


class AssassinateBody(BaseModel):
    """刺客刺杀 (T9.1)"""
    player_id: str
    target_id: str  # 被刺杀的玩家 playerId


@app.post("/rooms/{room_id}/assassinate")
def submit_assassination(room_id: str, body: AssassinateBody) -> JSONResponse:
    """
    T9.1: 刺客选择目标刺杀
    - 仅刺客可调用
    - 刺中梅林 → 坏人胜利
    - 刺错 → 好人胜利
    T9.3: 所有人立即看到最终胜利方
    """
    store = storage.STORE
    if store is None:
        raise HTTPException(status_code=500, detail="Store not initialized")

    room = store.rooms.get(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found")

    if room.current_phase != Phase.ASSASSINATION:
        raise HTTPException(status_code=400, detail="Not in assassination phase")

    player = store.players.get(body.player_id)
    if player is None or player.room_id != room_id:
        raise HTTPException(status_code=404, detail="Player not found")

    if player.role != Role.ASSASSIN:
        raise HTTPException(status_code=403, detail="Only assassin can assassinate")

    if body.target_id not in room.players_order:
        raise HTTPException(status_code=400, detail="Target not in room")

    if body.target_id == body.player_id:
        raise HTTPException(status_code=400, detail="Cannot assassinate yourself")

    target = store.players.get(body.target_id)
    if target is None or not target.role:
        raise HTTPException(status_code=400, detail="Invalid target")

    hit_merlin = target.role == Role.MERLIN
    room.winner = "evil" if hit_merlin else "good"
    room.assassination_hit_merlin = hit_merlin
    room.current_phase = Phase.GAME_OVER
    room.finished = True
    store.save()

    return JSONResponse({
        "ok": True,
        "hitMerlin": hit_merlin,
        "winner": room.winner,
    })


# 静态前端（后续会逐步扩展为多页面/单页应用）
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        return HTMLResponse("<h1>AvalonH5Game</h1><p>frontend/index.html not found</p>", status_code=200)
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/favicon.ico")
def favicon():
    icon = FRONTEND_DIR / "static" / "favicon.ico"
    if icon.exists():
        return FileResponse(str(icon))
    return HTMLResponse("", status_code=204)

