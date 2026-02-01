(function () {
  const ROLE_KEYS = ["merlin", "perceval", "servant", "assassin", "morgana", "minion", "oberon"];
  const POLL_INTERVAL_MS = 15000;  // T10.1: HTTP 轮询间隔（15 秒）
  let roomPollTimer = null;

  function getStored() {
    const roomId = sessionStorage.getItem("roomId");
    const playerId = sessionStorage.getItem("playerId");
    const isOwner = sessionStorage.getItem("isOwner") === "true";
    const playerName = sessionStorage.getItem("playerName") || "";
    return { roomId, playerId, isOwner, playerName };
  }

  function setStored(roomId, playerId, isOwner, playerName) {
    sessionStorage.setItem("roomId", roomId);
    sessionStorage.setItem("playerId", playerId);
    sessionStorage.setItem("isOwner", String(isOwner));
    if (playerName != null) sessionStorage.setItem("playerName", playerName);
  }

  function getRoomIdFromUrl() {
    const params = new URLSearchParams(window.location.search);
    return params.get("roomId") || "";
  }

  // ---------- 创建房间 ----------
  document.getElementById("createRoomBtn").addEventListener("click", async function () {
    const out = document.getElementById("createResult");
    const after = document.getElementById("afterCreate");
    out.textContent = "请求中...";
    after.style.display = "none";
    try {
      const res = await fetch("/rooms", { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        out.textContent = "失败: " + (data.detail || res.status);
        return;
      }
      const roomId = data.roomId;
      out.textContent = "已创建房间";
      document.getElementById("newRoomId").textContent = roomId;
      const base = window.location.origin + window.location.pathname;
      document.getElementById("joinLink").value = base + "?roomId=" + roomId;
      document.getElementById("joinRoomId").value = roomId;
      document.getElementById("joinRoomId").placeholder = "已填入上方房间号";
      after.style.display = "block";
    } catch (e) {
      out.textContent = "错误: " + (e?.message || e);
    }
  });

  document.getElementById("ownerJoinBtn").addEventListener("click", async function () {
    const roomId = document.getElementById("newRoomId").textContent;
    const name = document.getElementById("ownerName").value.trim();
    if (!name) {
      alert("请输入昵称");
      return;
    }
    try {
      const res = await fetch(`/rooms/${roomId}/join?name=${encodeURIComponent(name)}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        alert("加入失败: " + (data.detail || res.status));
        return;
      }
      setStored(data.roomId, data.playerId, data.isOwner, data.playerName);
      showLobby();
      hideEntry();
    } catch (e) {
      alert("错误: " + (e?.message || e));
    }
  });

  // ---------- 加入房间 ----------
  (function initJoinRoomId() {
    const fromUrl = getRoomIdFromUrl();
    if (fromUrl) document.getElementById("joinRoomId").value = fromUrl;
  })();

  document.getElementById("joinBtn").addEventListener("click", async function () {
    let roomId = document.getElementById("joinRoomId").value.trim();
    if (!roomId) roomId = getRoomIdFromUrl();
    const name = document.getElementById("joinName").value.trim();
    const errEl = document.getElementById("joinError");
    errEl.style.display = "none";
    if (!roomId || !name) {
      errEl.textContent = "请填写房间号和昵称";
      errEl.style.display = "block";
      return;
    }
    try {
      const res = await fetch(`/rooms/${roomId}/join?name=${encodeURIComponent(name)}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        errEl.textContent = data.detail || "加入失败";
        errEl.style.display = "block";
        return;
      }
      setStored(data.roomId, data.playerId, data.isOwner, data.playerName);
      showLobby();
      hideEntry();
    } catch (e) {
      errEl.textContent = "错误: " + (e?.message || e);
      errEl.style.display = "block";
    }
  });

  function hideEntry() {
    document.getElementById("entry").style.display = "none";
    document.querySelector(".card:nth-of-type(2)").style.display = "none";
  }

  function showEntry() {
    stopRoomPolling();
    document.getElementById("entry").style.display = "block";
    document.querySelector(".card:nth-of-type(2)").style.display = "block";
    document.getElementById("lobby").style.display = "none";
  }

  function startRoomPolling() {
    stopRoomPolling();
    roomPollTimer = setInterval(function () {
      const { roomId, playerId } = getStored();
      if (roomId && playerId) showLobby();
    }, POLL_INTERVAL_MS);
  }

  function stopRoomPolling() {
    if (roomPollTimer) {
      clearInterval(roomPollTimer);
      roomPollTimer = null;
    }
  }

  // ---------- 大厅 ----------
  async function showLobby() {
    const { roomId, playerId, isOwner } = getStored();
    if (!roomId || !playerId) return;
    document.getElementById("entry").style.display = "none";
    document.querySelector(".card:nth-of-type(2)").style.display = "none";
    const lobby = document.getElementById("lobby");
    lobby.style.display = "block";

    // 移除之前可能添加的夜晚信息卡片（避免重复）
    const oldRoleInfo = document.getElementById("lobbyRoleInfo");
    if (oldRoleInfo) oldRoleInfo.remove();

    try {
      const res = await fetch(`/rooms/${roomId}?player_id=${encodeURIComponent(playerId)}`);
      const data = await res.json();
      if (!res.ok) {
        lobby.querySelector("h2").nextElementSibling.textContent = "获取房间失败: " + (data.detail || res.status);
        return;
      }
      // T4.2: 夜晚信息阶段需用 get_player_state 获取完整数据并显示夜晚面板
      if (data.currentPhase === "night_info" && (data.currentPlayer || {}).role) {
        const playerRes = await fetch(`/rooms/${roomId}/players/${playerId}`);
        const playerData = await playerRes.json();
        if (playerRes.ok) {
          showNightInfo(playerData);
          startRoomPolling();
          return;
        }
      }
      const current = data.currentPlayer || {};
      const playerName = current.playerName || getStored().playerName || "未知";
      const role = current.role;

      document.getElementById("lobbyRoomId").textContent = data.roomId;
      const phaseNames = { lobby: "大厅", night_info: "夜晚信息", team_build: "队长组队", vote: "投票", mission: "任务执行", mission_result: "任务结果", assassination: "刺杀", game_over: "游戏结束" };
      document.getElementById("lobbyPhase").textContent = phaseNames[data.currentPhase] || data.currentPhase || "大厅";
      document.getElementById("lobbyPlayerCount").textContent = data.playerCount;

      // 常驻：任务成功/失败次数、历史、本轮投票进度
      const statsBar = document.getElementById("lobbyStatsBar");
      if (data.started && statsBar) {
        statsBar.style.display = "block";
        const history = data.taskHistory || [];
        const successTotal = history.filter(function (h) { return h.fail === 0; }).length;
        const failTotal = history.filter(function (h) { return h.fail > 0; }).length;
        document.getElementById("statsSuccessCount").textContent = successTotal;
        document.getElementById("statsFailCount").textContent = failTotal;
        document.getElementById("statsHistory").textContent = history.length > 0
          ? history.map(function (h) { return "第" + h.round + "轮" + (h.fail > 0 ? "败" : "成"); }).join(" ")
          : "无";
        const voteProgressEl = document.getElementById("statsVoteProgress");
        if (data.currentPhase === "vote") {
          voteProgressEl.style.display = "block";
          document.getElementById("statsVotedCount").textContent = data.votedCount || 0;
          document.getElementById("statsVoteTotal").textContent = data.playerCount || 0;
        } else {
          voteProgressEl.style.display = "none";
        }
      } else if (statsBar) {
        statsBar.style.display = "none";
      }

      // 常驻：身份信息（游戏开始且有角色时显示，夜晚阶段由 showNightInfo 显示完整卡片）
      const identityPerm = document.getElementById("lobbyIdentityPerm");
      if (data.started && role && data.currentPhase !== "night_info" && identityPerm) {
        identityPerm.style.display = "block";
        document.getElementById("identityRole").textContent = getRoleName(role);
        fetchNightInfo(roomId, playerId).then(function (info) {
          const content = document.getElementById("identityNightContent");
          if (!content) return;
          if (info.visibleRoles && info.visibleRoles.length > 0) {
            content.innerHTML = "<ul style='margin:4px 0; padding-left:20px;'>";
            info.visibleRoles.forEach(function (r) {
              const player = (data.playersWithNames || []).find(function (p) { return p.playerId === r.playerId; });
              const label = r.hint || getRoleName(r.role);
              content.innerHTML += "<li>" + (player ? player.name : r.playerId) + " — " + label + "</li>";
            });
            content.innerHTML += "</ul>";
          } else {
            content.textContent = "无额外可见信息。（忠臣、奥伯伦无夜晚信息）";
          }
        });
      } else if (identityPerm) {
        identityPerm.style.display = "none";
      }

      //  prominently 显示「您是谁」
      const youEl = document.getElementById("lobbyYou");
      if (youEl) {
        youEl.innerHTML = "您：<strong>" + playerName + "</strong>";
        if (role) youEl.innerHTML += "　角色：<strong>" + getRoleName(role) + "</strong>";
      }

      const list = document.getElementById("lobbyPlayerList");
      list.innerHTML = "";
      (data.playersWithNames || []).forEach(function (p) {
        const li = document.createElement("li");
        const isYou = p.playerId === playerId;
        li.textContent = p.name + (isYou ? " (您)" : "");
        list.appendChild(li);
      });
      const startBtn = document.getElementById("startGameBtn");
      if (isOwner && !data.started) {
        startBtn.style.display = "inline-block";
        startBtn.onclick = function () { openRoleConfigModal(data.playerCount); };
      } else {
        startBtn.style.display = "none";
      }

      // T5.3: 队长组队面板
      const teamBuildDiv = document.getElementById("lobbyTeamBuild");
      const waitLeaderDiv = document.getElementById("lobbyWaitLeader");
      const voteDiv = document.getElementById("lobbyVote");
      const missionDiv = document.getElementById("lobbyMission");
      const missionResultDiv = document.getElementById("lobbyMissionResult");
      const gameOverDiv = document.getElementById("lobbyGameOver");
      if (teamBuildDiv) teamBuildDiv.style.display = "none";
      if (waitLeaderDiv) waitLeaderDiv.style.display = "none";
      if (voteDiv) voteDiv.style.display = "none";
      if (missionDiv) missionDiv.style.display = "none";
      if (missionResultDiv) missionResultDiv.style.display = "none";
      if (gameOverDiv) gameOverDiv.style.display = "none";
      const assassinationDiv = document.getElementById("lobbyAssassination");
      if (assassinationDiv) assassinationDiv.style.display = "none";

      // T6.2: 投票面板
      if (data.currentPhase === "vote") {
        voteDiv.style.display = "block";
        document.getElementById("voteRoundIndex").textContent = data.currentRoundIndex || 1;
        const teamNames = (data.currentTeam || []).map(function (pid) {
          const p = (data.playersWithNames || []).find(function (x) { return x.playerId === pid; });
          return p ? p.name : pid;
        });
        document.getElementById("voteTeamList").textContent = teamNames.join("、") || "无";
        document.getElementById("voteProgress").textContent = data.votedCount || 0;
        document.getElementById("voteTotal").textContent = data.playerCount || 0;
        document.getElementById("voteHistoryHint").textContent = (data.taskHistory || []).length > 0
          ? "历史：" + (data.taskHistory || []).map(function (h) { return "第" + h.round + "轮" + (h.fail > 0 ? "败" : "成"); }).join(" ")
          : "";
        const hasVoted = (data.currentPlayer || {}).hasVoted;
        document.getElementById("voteButtons").style.display = hasVoted ? "none" : "block";
        document.getElementById("voteStatus").style.display = hasVoted ? "block" : "none";
        if (!hasVoted) {
          document.getElementById("voteApproveBtn").onclick = function () { submitVote(data.roomId, playerId, true); };
          document.getElementById("voteRejectBtn").onclick = function () { submitVote(data.roomId, playerId, false); };
        }
      } else if (data.currentPhase === "mission") {
        missionDiv.style.display = "block";
        document.getElementById("missionRoundIndex").textContent = data.currentRoundIndex || 1;
        const teamNames = (data.currentTeam || []).map(function (pid) {
          const p = (data.playersWithNames || []).find(function (x) { return x.playerId === pid; });
          return p ? p.name : pid;
        });
        document.getElementById("missionTeamList").textContent = teamNames.join("、") || "无";
        document.getElementById("missionProgress").textContent = data.submittedCount || 0;
        document.getElementById("missionTeamSize").textContent = (data.currentTeam || []).length || 0;
        document.getElementById("missionHistoryHint").textContent = (data.taskHistory || []).length > 0
          ? "历史：" + (data.taskHistory || []).map(function (h) { return "第" + h.round + "轮" + (h.fail > 0 ? "败" : "成"); }).join(" ")
          : "";
        // 任务成员判断：优先用 currentPlayer.isInTeam，否则用 currentTeam 包含 playerId 判断
        const cp = data.currentPlayer || {};
        const isInTeam = cp.isInTeam === true || ((data.currentTeam || []).includes(playerId));
        const hasSubmitted = cp.hasSubmitted === true;
        const role = cp.role;
        const isEvil = role && ["assassin", "morgana", "minion", "oberon"].indexOf(role) >= 0;
        document.getElementById("missionButtons").style.display = (isInTeam && !hasSubmitted) ? "block" : "none";
        document.getElementById("missionStatus").style.display = (isInTeam && hasSubmitted) ? "block" : "none";
        document.getElementById("missionFailBtn").style.display = isEvil ? "inline-block" : "none";
        if (isInTeam && !hasSubmitted) {
          document.getElementById("missionSuccessBtn").onclick = function () { submitMission(data.roomId, playerId, true); };
          document.getElementById("missionFailBtn").onclick = function () { submitMission(data.roomId, playerId, false); };
        }
      } else if (data.currentPhase === "mission_result") {
        missionResultDiv.style.display = "block";
        const last = (data.taskHistory || []).slice(-1)[0];
        document.getElementById("resultRoundIndex").textContent = data.currentRoundIndex || 1;
        document.getElementById("resultSummary").textContent = last
          ? "成功 " + (last.success || 0) + " 票，失败 " + (last.fail || 0) + " 票 → " + (last.fail > 0 ? "任务失败" : "任务成功")
          : "等待结果";
        const historyList = document.getElementById("resultHistoryList");
        historyList.innerHTML = "";
        (data.taskHistory || []).forEach(function (h) {
          const li = document.createElement("li");
          li.className = h.fail > 0 ? "fail" : "success";
          li.textContent = "第" + h.round + "轮：" + (h.fail > 0 ? "失败" : "成功");
          historyList.appendChild(li);
        });
        document.getElementById("nextRoundBtn").onclick = function () { nextRound(data.roomId, playerId); };
      } else if (data.currentPhase === "game_over") {
        gameOverDiv.style.display = "block";
        document.getElementById("gameOverWinner").textContent = data.winner === "evil" ? "坏人胜利" : "好人胜利";
        const detailEl = document.getElementById("gameOverDetail");
        if (data.assassinationHitMerlin === true) {
          detailEl.textContent = "刺客刺中梅林，坏人胜利";
          detailEl.style.display = "block";
        } else if (data.assassinationHitMerlin === false) {
          detailEl.textContent = "刺客刺错，好人胜利";
          detailEl.style.display = "block";
        } else {
          detailEl.style.display = "none";
        }
        document.getElementById("gameOverBackBtn").onclick = function () {
          stopRoomPolling();
          sessionStorage.clear();
          showEntry();
        };
      } else if (data.currentPhase === "assassination") {
        assassinationDiv.style.display = "block";
        const isAssassin = (data.currentPlayer || {}).role === "assassin";
        document.getElementById("assassinationHint").textContent = isAssassin ? "请选择刺杀目标" : "等待刺客选择目标…";
        const targetsDiv = document.getElementById("assassinationTargets");
        if (isAssassin) {
          targetsDiv.style.display = "block";
          targetsDiv.innerHTML = "";
          (data.playersWithNames || []).forEach(function (p) {
            if (p.playerId === playerId) return;
            const btn = document.createElement("button");
            btn.className = "assassination-target-btn";
            btn.textContent = p.name;
            btn.onclick = function () { submitAssassination(data.roomId, playerId, p.playerId); };
            targetsDiv.appendChild(btn);
          });
        } else {
          targetsDiv.style.display = "none";
        }
      } else if (data.currentPhase === "team_build") {
        const isLeader = data.currentLeaderId === playerId;
        if (isLeader) {
          teamBuildDiv.style.display = "block";
          document.getElementById("teamRoundIndex").textContent = data.currentRoundIndex || 1;
          document.getElementById("teamRequiredCount").textContent = data.requiredTaskPlayers || 0;
          const container = document.getElementById("teamPlayerCheckboxes");
          container.innerHTML = "";
          (data.playersWithNames || []).forEach(function (p) {
            const label = document.createElement("label");
            label.className = "team-checkbox";
            label.innerHTML = '<input type="checkbox" data-pid="' + p.playerId + '" /> ' + p.name + (p.playerId === playerId ? " (您)" : "");
            container.appendChild(label);
          });
          document.getElementById("teamBuildError").style.display = "none";
          document.getElementById("teamSubmitBtn").onclick = function () {
            const checked = container.querySelectorAll('input[type="checkbox"]:checked');
            const memberIds = Array.from(checked).map(function (c) { return c.dataset.pid; });
            submitTeam(data.roomId, playerId, memberIds, data.requiredTaskPlayers);
          };
        } else {
          waitLeaderDiv.style.display = "block";
        }
      }

      // 房主展示邀请链接
      const inviteDiv = document.getElementById("lobbyInviteLink");
      const linkInput = document.getElementById("lobbyJoinLink");
      if (inviteDiv && linkInput) {
        if (isOwner) {
          const base = window.location.origin + window.location.pathname;
          const inviteUrl = base + "?roomId=" + data.roomId;
          linkInput.value = inviteUrl;
          inviteDiv.style.display = "block";
          const copyBtn = document.getElementById("lobbyCopyBtn");
          if (copyBtn) {
            copyBtn.onclick = function () {
              const url = linkInput.value;
              if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(url).then(function () {
                  copyBtn.textContent = "已复制";
                  setTimeout(function () { copyBtn.textContent = "复制链接"; }, 1500);
                });
              } else {
                linkInput.select();
                document.execCommand("copy");
                copyBtn.textContent = "已复制";
                setTimeout(function () { copyBtn.textContent = "复制链接"; }, 1500);
              }
            };
          }
        } else {
          inviteDiv.style.display = "none";
        }
      }

      startRoomPolling();
    } catch (e) {
      lobby.querySelector("h2").nextElementSibling.textContent = "错误: " + (e?.message || e);
    }
  }

  // ---------- 角色人数配置弹窗 T3.3a / T3.3b ----------
  function openRoleConfigModal(playerTotal) {
    document.getElementById("modalPlayerTotal").textContent = playerTotal;
    ROLE_KEYS.forEach(function (k) {
      const el = document.getElementById("role_" + k);
      if (el) el.value = 0;
    });
    updateModalTotal();
    document.getElementById("roleConfigModal").style.display = "flex";
    document.getElementById("modalApiError").style.display = "none";
  }

  function updateModalTotal() {
    let sum = 0;
    ROLE_KEYS.forEach(function (k) {
      const el = document.getElementById("role_" + k);
      if (el) sum += parseInt(el.value, 10) || 0;
    });
    const totalEl = document.getElementById("modalAssignedTotal");
    const totalNum = parseInt(document.getElementById("modalPlayerTotal").textContent, 10) || 0;
    totalEl.textContent = sum;
    const mismatch = document.getElementById("modalMismatch");
    const confirmBtn = document.getElementById("modalConfirmBtn");
    if (sum !== totalNum) {
      mismatch.style.display = "inline";
      confirmBtn.disabled = true;
    } else {
      mismatch.style.display = "none";
      confirmBtn.disabled = false;
    }
  }

  ROLE_KEYS.forEach(function (k) {
    const el = document.getElementById("role_" + k);
    if (el) el.addEventListener("input", updateModalTotal);
  });

  document.getElementById("modalCancelBtn").addEventListener("click", function () {
    document.getElementById("roleConfigModal").style.display = "none";
  });

  document.getElementById("modalConfirmBtn").addEventListener("click", async function () {
    const { roomId, playerId } = getStored();
    const roleCounts = {};
    ROLE_KEYS.forEach(function (k) {
      const el = document.getElementById("role_" + k);
      roleCounts[k] = parseInt(el.value, 10) || 0;
    });
    const errEl = document.getElementById("modalApiError");
    errEl.style.display = "none";
    try {
      const res = await fetch(`/rooms/${roomId}/start`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId, role_counts: roleCounts }),
      });
      const data = await res.json();
      if (!res.ok) {
        errEl.textContent = data.detail || "请求失败";
        errEl.style.display = "block";
        return;
      }
      document.getElementById("roleConfigModal").style.display = "none";
      showLobby();
    } catch (e) {
      errEl.textContent = "错误: " + (e?.message || e);
      errEl.style.display = "block";
    }
  });

  // ---------- T3.4: 刷新/断线恢复 ----------
  async function restoreState() {
    const { roomId, playerId } = getStored();
    if (!roomId || !playerId) return false;
    try {
      const res = await fetch(`/rooms/${roomId}/players/${playerId}`);
      const data = await res.json();
      if (!res.ok) {
        console.warn("恢复失败:", data.detail);
        return false;
      }
      // 更新存储（可能 isOwner、playerName 状态变化）
      setStored(data.roomId, data.playerId, data.isOwner, data.playerName);
      // 根据阶段显示不同界面
      if (data.currentPhase === "night_info" && data.role) {
        showNightInfo(data);
      } else {
        showLobby();
      }
      return true;
    } catch (e) {
      console.warn("恢复错误:", e);
      return false;
    }
  }

  // ---------- T4.2: 夜晚信息展示 ----------
  function showNightInfo(data) {
    hideEntry();
    const lobby = document.getElementById("lobby");
    lobby.style.display = "block";

    const playerName = data.playerName || getStored().playerName || "未知";
    document.getElementById("lobbyYou").innerHTML = "您：<strong>" + playerName + "</strong>　角色：<strong>" + getRoleName(data.role) + "</strong>";
    document.getElementById("lobbyRoomId").textContent = data.roomId;
    document.getElementById("lobbyPhase").textContent = "夜晚信息阶段";
    document.getElementById("lobbyPlayerCount").textContent = data.playerCount;
    const statsBar = document.getElementById("lobbyStatsBar");
    if (data.started && statsBar) {
      statsBar.style.display = "block";
      const history = data.taskHistory || [];
      const successTotal = history.filter(function (h) { return h.fail === 0; }).length;
      const failTotal = history.filter(function (h) { return h.fail > 0; }).length;
      document.getElementById("statsSuccessCount").textContent = successTotal;
      document.getElementById("statsFailCount").textContent = failTotal;
      document.getElementById("statsHistory").textContent = history.length > 0
        ? history.map(function (h) { return "第" + h.round + "轮" + (h.fail > 0 ? "败" : "成"); }).join(" ")
        : "无";
      document.getElementById("statsVoteProgress").style.display = "none";
    } else if (statsBar) {
      statsBar.style.display = "none";
    }
    const list = document.getElementById("lobbyPlayerList");
    list.innerHTML = "";
    (data.playersWithNames || []).forEach(function (p) {
      const li = document.createElement("li");
      li.textContent = p.name + (p.playerId === data.playerId ? " (您)" : "");
      list.appendChild(li);
    });
    document.getElementById("startGameBtn").style.display = "none";
    const identityPerm = document.getElementById("lobbyIdentityPerm");
    if (identityPerm) identityPerm.style.display = "none";

    // 移除之前的角色信息卡片（避免重复）
    const oldRoleInfo = document.getElementById("lobbyRoleInfo");
    if (oldRoleInfo) oldRoleInfo.remove();

    // 显示角色信息
    const roleInfo = document.createElement("div");
    roleInfo.id = "lobbyRoleInfo";
    roleInfo.className = "card";
    roleInfo.style.marginTop = "12px";
    roleInfo.innerHTML = `
      <h3>您的身份：${getRoleName(data.role)}</h3>
      <div id="nightInfoContent"></div>
      <button id="confirmNightInfoBtn" ${data.nightInfoConfirmed ? "disabled" : ""}>
        ${data.nightInfoConfirmed ? "已确认" : "确认信息已知"}
      </button>
    `;
    lobby.appendChild(roleInfo);

    // 获取并显示可见信息（依据 docs/rule.md）
    fetchNightInfo(data.roomId, data.playerId).then(function (info) {
      const content = document.getElementById("nightInfoContent");
      if (info.visibleRoles && info.visibleRoles.length > 0) {
        content.innerHTML = "<p>您能看到以下信息：</p><ul>";
        info.visibleRoles.forEach(function (r) {
          const player = data.playersWithNames.find(function (p) {
            return p.playerId === r.playerId;
          });
          const label = r.hint || getRoleName(r.role);
          content.innerHTML += "<li>" + (player ? player.name : r.playerId) + " — " + label + "</li>";
        });
        content.innerHTML += "</ul>";
      } else {
        content.innerHTML = "<p>您没有额外的可见信息。（忠臣、奥伯伦无夜晚信息）</p>";
      }
    });

    document.getElementById("confirmNightInfoBtn").addEventListener("click", async function () {
      if (data.nightInfoConfirmed) return;
      try {
        const res = await fetch(`/rooms/${data.roomId}/players/${data.playerId}/confirm-night`, { method: "POST" });
        const result = await res.json();
        if (res.ok) {
          document.getElementById("confirmNightInfoBtn").disabled = true;
          document.getElementById("confirmNightInfoBtn").textContent = "已确认";
        } else {
          alert("确认失败: " + (result.detail || res.status));
        }
      } catch (e) {
        alert("错误: " + (e?.message || e));
      }
    });

    startRoomPolling();
  }

  async function submitMission(roomId, playerId, success) {
    try {
      const res = await fetch(`/rooms/${roomId}/mission`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId, success: success }),
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "提交失败");
        return;
      }
      showLobby();
    } catch (e) {
      alert("错误: " + (e?.message || e));
    }
  }

  async function nextRound(roomId, playerId) {
    try {
      const res = await fetch(`/rooms/${roomId}/next-round`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId }),
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "操作失败");
        return;
      }
      showLobby();
    } catch (e) {
      alert("错误: " + (e?.message || e));
    }
  }

  async function submitVote(roomId, playerId, approve) {
    try {
      const res = await fetch(`/rooms/${roomId}/vote`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId, approve: approve }),
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "投票失败");
        return;
      }
      showLobby();
    } catch (e) {
      alert("错误: " + (e?.message || e));
    }
  }

  async function submitAssassination(roomId, playerId, targetId) {
    try {
      const res = await fetch(`/rooms/${roomId}/assassinate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId, target_id: targetId }),
      });
      const data = await res.json();
      if (!res.ok) {
        alert(data.detail || "刺杀失败");
        return;
      }
      showLobby();
    } catch (e) {
      alert("错误: " + (e?.message || e));
    }
  }

  async function submitTeam(roomId, playerId, memberIds, required) {
    const errEl = document.getElementById("teamBuildError");
    errEl.style.display = "none";
    if (memberIds.length !== required) {
      errEl.textContent = "请选择 " + required + " 名玩家";
      errEl.style.display = "block";
      return;
    }
    try {
      const res = await fetch(`/rooms/${roomId}/team`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ player_id: playerId, member_ids: memberIds }),
      });
      const data = await res.json();
      if (!res.ok) {
        errEl.textContent = data.detail || "提交失败";
        errEl.style.display = "block";
        return;
      }
      showLobby();
    } catch (e) {
      errEl.textContent = "错误: " + (e?.message || e);
      errEl.style.display = "block";
    }
  }

  function getRoleName(role) {
    const names = {
      merlin: "梅林",
      perceval: "派西维尔",
      servant: "忠臣",
      assassin: "刺客",
      morgana: "莫甘娜",
      minion: "爪牙",
      oberon: "奥伯伦",
    };
    return names[role] || role;
  }

  async function fetchNightInfo(roomId, playerId) {
    try {
      const res = await fetch(`/rooms/${roomId}/players/${playerId}/night-info`);
      const data = await res.json();
      return res.ok ? data : { visibleRoles: [] };
    } catch (e) {
      return { visibleRoles: [] };
    }
  }

  // ---------- 页面加载时恢复状态 ----------
  (function init() {
    restoreState().then(function (restored) {
      if (!restored) {
        const { roomId, playerId } = getStored();
        if (roomId && playerId) showLobby();
      }
    });
  })();

  // ---------- Ping ----------
  async function ping() {
    const out = document.getElementById("pingOut");
    out.textContent = "请求中...";
    try {
      const res = await fetch("/ping");
      const json = await res.json();
      out.textContent = JSON.stringify(json, null, 2);
    } catch (e) {
      out.textContent = String(e?.message || e);
    }
  }
  document.getElementById("pingBtn").addEventListener("click", ping);
})();
