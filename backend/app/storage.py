from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Dict

from .models import PhaseState, PlayerState, RoomState


class InMemoryStore:
    """
    简单的内存存储 + JSON 快照，用于满足 T2.4：
    - 运行时使用内存结构（刷新/断线恢复走接口从后端拉取）
    - 后端重启后可以从本地 JSON 恢复最近一次状态（轻量级，避免引入 DB）
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.rooms: Dict[str, RoomState] = {}
        self.players: Dict[str, PlayerState] = {}
        self.phases: Dict[str, PhaseState] = {}

        self._load()

    # ---------- 持久化 ----------

    def _snapshot_path(self) -> Path:
        return self.data_dir / "snapshot.json"

    def _load(self) -> None:
        path = self._snapshot_path()
        if not path.exists():
            return
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return

        # 这里只做最小恢复，后面接口实现时可以按需扩展
        for room in raw.get("rooms", []):
            self.rooms[room["room_id"]] = RoomState(
                room_id=room["room_id"],
                created_at=datetime.fromisoformat(room["created_at"]),
                owner_id=room["owner_id"],
            )

    def _dump(self) -> None:
        payload = {
            "rooms": [
                {
                    **asdict(room),
                    "created_at": room.created_at.isoformat(),
                }
                for room in self.rooms.values()
            ],
            # players / phases 会在后续任务中按需序列化
        }
        self._snapshot_path().write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 对外暴露一个轻量 save 钩子，后续在业务操作后调用
    def save(self) -> None:
        self._dump()


STORE: InMemoryStore | None = None


def init_store(base_dir: str | Path) -> InMemoryStore:
    global STORE
    store = InMemoryStore(Path(base_dir) / "data")
    STORE = store
    return store

