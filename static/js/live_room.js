(function () {
  'use strict';

  const boot = window.DD_LIVE_BOOT;
  if (!boot) return;

  let roomState = boot.state;
  let lastRefreshMs = 0;

  const dom = {
    phaseBadge: document.getElementById('roomPhaseBadge'),
    onlineCountPill: document.getElementById('onlineCountPill'),
    membersHost: document.getElementById('membersListHost'),
    decksHost: document.getElementById('decksListHost'),
    deckCountLabel: document.getElementById('deckCountLabel'),
    phaseStage: document.getElementById('livePhaseStage'),
    contributeCard: document.getElementById('contributeDeckCard'),
    btnCopyInvite: document.getElementById('btnCopyRoomInvite'),
    btnRefresh: document.getElementById('btnRefreshLiveRoom'),
    btnAddDeck: document.getElementById('btnAddLiveDeck'),
    deckCountSelect: document.getElementById('liveDeckCount'),
    deckSeedInput: document.getElementById('liveDeckSeed'),
    quickJoinInput: document.getElementById('quickJoinRoomName'),
    btnQuickJoin: document.getElementById('btnQuickJoinRoom')
  };

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function phaseLabel(status) {
    if (status === 'LOBBY') return 'Sảnh chờ';
    if (status === 'IN_ROUND') return `Đang làm vòng ${roomState.current_deck_order}`;
    if (status === 'INTERMISSION') return 'Quãng nghỉ & đối chiếu';
    if (status === 'FINISHED') return 'Tổng kết buổi chơi';
    return status;
  }

  function renderMembers() {
    dom.onlineCountPill.textContent = `${roomState.online_count} trực tuyến`;
    dom.membersHost.innerHTML = (roomState.members || []).map((m) => {
      let badgeHtml = '';
      if (roomState.status === 'IN_ROUND') {
        if (m.round_status === 'completed') badgeHtml = '<span class="status-chip ready"><i class="bi bi-check2"></i> Xong</span>';
        else if (m.round_status === 'in_progress') badgeHtml = '<span class="status-chip playing">Đang làm</span>';
        else badgeHtml = '<span class="status-chip waiting">Chưa vào</span>';
      } else if (roomState.status === 'LOBBY' || roomState.status === 'INTERMISSION') {
        badgeHtml = m.is_ready
          ? '<span class="status-chip ready"><i class="bi bi-check2-circle"></i> Sẵn sàng</span>'
          : '<span class="status-chip waiting">Đang chờ</span>';
      }

      const kickBtn = (roomState.viewer_is_host && !m.is_me)
        ? `<button type="button" class="btn btn-outline-theme btn-sm py-0 px-2 js-kick-member" data-member-id="${m.id}" title="Mời rời phòng"><i class="bi bi-x"></i></button>`
        : '';

      return `
        <div class="member-row">
          <div class="d-flex align-items-center gap-2 min-width-0">
            <span class="presence-dot ${m.is_online ? 'online' : 'offline'}"></span>
            <div class="text-truncate">
              <span class="fw-semibold small">${escapeHtml(m.display_name)}</span>
              ${m.is_host ? '<span class="topic-pill py-0 px-2 ms-1" style="font-size:0.66rem;">Chủ phòng</span>' : ''}
              ${m.is_me ? '<span class="small text-muted-theme ms-1">· Bạn</span>' : ''}
            </div>
          </div>
          <div class="d-flex align-items-center gap-1 flex-shrink-0">
            ${badgeHtml}
            ${kickBtn}
          </div>
        </div>
      `;
    }).join('');

    dom.membersHost.querySelectorAll('.js-kick-member').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const mid = btn.getAttribute('data-member-id');
        if (!mid || !confirm('Mời thành viên này rời khỏi phòng?')) return;
        const res = await fetch(`/api/live/${boot.room_code}/kick/${mid}`, { method: 'POST' });
        const data = await res.json();
        if (data.ok) {
          roomState = data.state;
          renderAll();
        } else {
          window.ddShowToast(data.error || 'Không thể thực hiện.', 'bi-exclamation-triangle');
        }
      });
    });
  }

  function renderDecks() {
    const decks = roomState.decks || [];
    dom.deckCountLabel.textContent = `${decks.length} vòng`;
    if (!decks.length) {
      dom.decksHost.innerHTML = '<div class="subtle-box small text-muted-theme text-center py-3">Chưa có bộ câu hỏi nào. Mỗi thành viên hãy góp một mã ở khung bên cạnh để bắt đầu.</div>';
      return;
    }
    dom.decksHost.innerHTML = decks.map((d) => {
      let cls = 'deck-card';
      let tag = '<span class="status-chip waiting">Đang chờ</span>';
      if (d.status === 'ACTIVE') {
        cls += ' is-active';
        tag = '<span class="status-chip playing"><i class="bi bi-play-fill"></i> Đang làm</span>';
      } else if (d.status === 'COMPLETED') {
        cls += ' is-completed';
        tag = `<span class="status-chip ready"><i class="bi bi-check2-all"></i> Đã xong · ${d.completed_count} lượt</span>`;
      }
      const viewResultBtn = (d.status === 'COMPLETED' && d.viewer_attempt_uid && d.viewer_attempt_status === 'completed')
        ? `<a href="/result/${escapeHtml(d.viewer_attempt_uid)}" class="btn btn-outline-theme btn-sm py-1 px-2">Xem & đối chiếu</a>`
        : '';
      const delBtn = d.can_remove
        ? `<button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-del-deck" data-deck-id="${d.id}" title="Gỡ bộ câu hỏi"><i class="bi bi-trash3"></i></button>`
        : '';

      return `
        <div class="${cls}">
          <div>
            <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
              <span class="fw-bold small">Vòng ${d.deck_order} · Mã ${escapeHtml(d.seed_code)}</span>
              <span class="small text-muted-theme">${d.question_count} câu</span>
            </div>
            <div class="small text-muted-theme">Đề xuất bởi <strong>${escapeHtml(d.proposed_by_name)}</strong></div>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2">
            ${tag}
            ${viewResultBtn}
            ${delBtn}
          </div>
        </div>
      `;
    }).join('');

    dom.decksHost.querySelectorAll('.js-del-deck').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const did = btn.getAttribute('data-deck-id');
        const res = await fetch(`/api/live/${boot.room_code}/decks/${did}`, { method: 'DELETE' });
        const data = await res.json();
        if (data.ok) {
          roomState = data.state;
          renderAll();
        } else {
          window.ddShowToast(data.error || 'Không thể gỡ.', 'bi-exclamation-triangle');
        }
      });
    });
  }

  function renderPhaseStage() {
    dom.phaseBadge.textContent = phaseLabel(roomState.status);
    if (dom.contributeCard) {
      dom.contributeCard.style.display = roomState.status === 'FINISHED' ? 'none' : 'block';
    }

    if (roomState.status === 'LOBBY') {
      const nextD = roomState.next_queued_deck;
      const pct = roomState.online_count ? Math.round((roomState.ready_count / roomState.online_count) * 100) : 0;
      const readyBtnText = roomState.viewer_is_ready ? 'Hủy sẵn sàng' : 'Tôi đã sẵn sàng';
      const readyBtnCls = roomState.viewer_is_ready ? 'btn btn-outline-theme' : 'btn btn-accent';
      dom.phaseStage.innerHTML = `
        <section class="phase-stage-card">
          <h3 class="h5 fw-bold mb-1">Sảnh chờ đồng thuận bắt đầu</h3>
          <p class="small text-muted-theme mb-3">
            ${nextD ? `Vòng 1 chuẩn bị mở: <strong>Mã ${escapeHtml(nextD.seed_code)} · ${nextD.question_count} câu</strong> do ${escapeHtml(nextD.proposed_by_name)} góp.` : 'Hãy góp ít nhất 1 bộ câu hỏi vào hàng đợi để cả phòng cùng bắt đầu.'}
          </p>
          <div class="d-flex justify-content-between small fw-semibold mb-1">
            <span>Mức độ đồng thuận sẵn sàng</span>
            <span>${roomState.ready_count} / ${roomState.online_count} thành viên</span>
          </div>
          <div class="ready-meter-track mb-3"><div class="ready-meter-fill" style="width:${pct}%;"></div></div>
          ${roomState.viewer_joined ? `<button type="button" class="${readyBtnCls} px-4 py-2" id="btnToggleReadyLive" ${nextD ? '' : 'disabled'}><i class="bi bi-check2-circle me-1"></i> ${readyBtnText}</button>` : ''}
        </section>
      `;
    } else if (roomState.status === 'IN_ROUND' && roomState.active_round) {
      const ar = roomState.active_round;
      const pct = ar.total_online ? Math.round((ar.completed_members / ar.total_online) * 100) : 0;
      let actionHtml = '';
      if (!roomState.viewer_joined) {
        actionHtml = '<div class="small text-muted-theme">Nhập tên ở trên để tham gia vòng đang diễn ra.</div>';
      } else if (ar.viewer_status === 'completed') {
        actionHtml = `<div class="subtle-box small fw-semibold"><i class="bi bi-hourglass-split me-1" style="color:var(--accent);"></i>Bạn đã hoàn tất vòng ${ar.deck_order}. Đang chờ các thành viên còn lại hoàn thành để mở quãng nghỉ đối chiếu.</div>`;
      } else {
        actionHtml = `<button type="button" class="btn btn-accent px-4 py-2" id="btnEnterActiveRound"><i class="bi bi-play-fill me-1"></i> ${ar.viewer_status === 'in_progress' ? 'Tiếp tục làm vòng này' : 'Vào làm vòng ' + ar.deck_order + ' ngay'}</button>`;
      }
      const hostCloseBtn = roomState.viewer_is_host
        ? `<button type="button" class="btn btn-outline-theme btn-sm" id="btnHostForceIntermission">Chốt vòng sang quãng nghỉ</button>`
        : '';

      dom.phaseStage.innerHTML = `
        <section class="phase-stage-card">
          <div class="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
            <div>
              <h3 class="h5 fw-bold mb-1">Đang làm Vòng ${ar.deck_order} · Mã ${escapeHtml(ar.seed_code)}</h3>
              <p class="small text-muted-theme mb-0">${ar.question_count} câu hỏi · Đề xuất bởi ${escapeHtml(ar.proposed_by_name)}</p>
            </div>
            ${hostCloseBtn}
          </div>
          <div class="d-flex justify-content-between small fw-semibold mt-3 mb-1">
            <span>Tiến độ hoàn tất của phòng</span>
            <span>${ar.completed_members} / ${ar.total_online} thành viên đã nộp</span>
          </div>
          <div class="ready-meter-track mb-3"><div class="ready-meter-fill" style="width:${pct}%;"></div></div>
          ${actionHtml}
        </section>
      `;
    } else if (roomState.status === 'INTERMISSION') {
      const inter = roomState.intermission;
      const nextD = roomState.next_queued_deck;
      const pct = roomState.online_count ? Math.round((roomState.ready_count / roomState.online_count) * 100) : 0;
      const pairwiseHtml = inter && inter.group_stats && inter.group_stats.pairwise && inter.group_stats.pairwise.length
        ? inter.group_stats.pairwise.map((pw) => `
            <div class="subtle-box py-2 px-3 d-flex justify-content-between align-items-center">
              <span class="small fw-semibold">${escapeHtml(pw.name_a)} & ${escapeHtml(pw.name_b)}</span>
              <span class="topic-pill py-1 px-2">${pw.match_percent}% · ${pw.match_count}/${pw.overlap_count}</span>
            </div>
          `).join('')
        : '<div class="subtle-box small text-muted-theme">Cần tối thiểu 2 người nộp bài để hiển thị bảng đối chiếu cặp của vòng này.</div>';

      const detailBtn = inter && inter.viewer_result_url
        ? `<a href="${escapeHtml(inter.viewer_result_url)}" class="btn btn-outline-theme"><i class="bi bi-unlock me-1"></i> Mở đối chiếu chi tiết vòng ${inter.deck_order}</a>`
        : '';

      const nextReadyBtn = nextD && roomState.viewer_joined
        ? `<button type="button" class="${roomState.viewer_is_ready ? 'btn btn-outline-theme' : 'btn btn-accent'}" id="btnToggleReadyLive"><i class="bi bi-fast-forward-circle me-1"></i> ${roomState.viewer_is_ready ? 'Hủy sẵn sàng' : 'Sẵn sàng sang Vòng ' + nextD.deck_order}</button>`
        : '';

      const finishBtn = roomState.viewer_is_host
        ? `<button type="button" class="btn btn-outline-theme btn-sm" id="btnHostFinishSession">Tổng kết buổi chơi</button>`
        : '';

      dom.phaseStage.innerHTML = `
        <section class="surface-card">
          <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
            <div>
              <h3 class="h5 fw-bold mb-1">Quãng nghỉ & Đối chiếu · Vòng ${inter ? inter.deck_order : ''}</h3>
              <p class="small text-muted-theme mb-0">Thoải mái xem kết quả, bật công tắc đối chiếu chi tiết trước khi cả phòng đồng ý sang vòng tiếp theo.</p>
            </div>
            ${finishBtn}
          </div>

          <div class="mb-3">
            <div class="small fw-bold mb-2">Độ đồng điệu vòng vừa rồi</div>
            <div class="d-flex flex-column gap-2">${pairwiseHtml}</div>
          </div>

          <div class="d-flex flex-wrap gap-2 mb-3">${detailBtn}${nextReadyBtn}</div>

          ${nextD ? `
            <div class="subtle-box">
              <div class="d-flex justify-content-between small fw-semibold mb-1">
                <span>Vòng tiếp theo: Mã ${escapeHtml(nextD.seed_code)} · ${nextD.question_count} câu</span>
                <span>${roomState.ready_count} / ${roomState.online_count} sẵn sàng</span>
              </div>
              <div class="ready-meter-track"><div class="ready-meter-fill" style="width:${pct}%;"></div></div>
            </div>
          ` : '<div class="subtle-box small text-muted-theme">Đã hết bộ câu hỏi trong hàng đợi. Thêm mã mới bên trái hoặc bấm Tổng kết buổi chơi.</div>'}
        </section>
      `;
    } else if (roomState.status === 'FINISHED') {
      const gs = roomState.grand_summary;
      const lbHtml = gs && gs.leaderboard && gs.leaderboard.length
        ? gs.leaderboard.map((row, idx) => `
            <div class="subtle-box py-2 px-3 d-flex justify-content-between align-items-center">
              <span class="small fw-bold">#${idx + 1} · ${escapeHtml(row.name_a)} & ${escapeHtml(row.name_b)}</span>
              <span class="topic-pill py-1 px-2">${row.match_percent}% · ${row.match_count}/${row.overlap_count} câu</span>
            </div>
          `).join('')
        : '<div class="subtle-box small text-muted-theme">Chưa có đủ dữ liệu cặp đối chiếu.</div>';

      dom.phaseStage.innerHTML = `
        <section class="phase-stage-card">
          <span class="topic-pill mb-2"><i class="bi bi-trophy-fill"></i> Tổng kết cả buổi</span>
          <h3 class="h4 fw-bold mb-1">${gs ? gs.completed_rounds : 0} vòng chơi · ${gs ? gs.total_questions_played : 0} câu hỏi đã trải qua</h3>
          <p class="small text-muted-theme mb-3">Độ đồng điệu tích lũy xuyên suốt toàn bộ các bộ câu hỏi của phòng.</p>
          <div class="d-flex flex-column gap-2 mb-3">${lbHtml}</div>
          <a href="/live" class="btn btn-accent">Mở phòng mới</a>
        </section>
      `;
    }

    bindStageButtons();
  }

  function bindStageButtons() {
    const btnReady = document.getElementById('btnToggleReadyLive');
    if (btnReady) {
      btnReady.addEventListener('click', async () => {
        btnReady.disabled = true;
        const res = await fetch(`/api/live/${boot.room_code}/ready`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ is_ready: !roomState.viewer_is_ready })
        });
        const data = await res.json();
        if (data.ok) {
          roomState = data.state;
          renderAll();
        } else {
          window.ddShowToast(data.error || 'Chưa thể cập nhật trạng thái.', 'bi-exclamation-triangle');
          btnReady.disabled = false;
        }
      });
    }

    const btnEnter = document.getElementById('btnEnterActiveRound');
    if (btnEnter) {
      btnEnter.addEventListener('click', async () => {
        btnEnter.disabled = true;
        const res = await fetch(`/api/live/${boot.room_code}/enter-round`, { method: 'POST' });
        const data = await res.json();
        if (data.ok && data.target_url) {
          window.location.href = data.target_url;
        } else {
          window.ddShowToast(data.error || 'Không thể vào vòng làm bài.', 'bi-exclamation-triangle');
          btnEnter.disabled = false;
        }
      });
    }

    const btnForce = document.getElementById('btnHostForceIntermission');
    if (btnForce) {
      btnForce.addEventListener('click', async () => {
        if (!confirm('Chốt vòng hiện tại để cả phòng chuyển sang quãng nghỉ đối chiếu?')) return;
        const res = await fetch(`/api/live/${boot.room_code}/force-intermission`, { method: 'POST' });
        const data = await res.json();
        if (data.ok) {
          roomState = data.state;
          renderAll();
        }
      });
    }

    const btnFinish = document.getElementById('btnHostFinishSession');
    if (btnFinish) {
      btnFinish.addEventListener('click', async () => {
        if (!confirm('Kết thúc buổi chơi và hiển thị bảng tổng kết xuyên suốt các vòng?')) return;
        const res = await fetch(`/api/live/${boot.room_code}/finish`, { method: 'POST' });
        const data = await res.json();
        if (data.ok) {
          roomState = data.state;
          renderAll();
        }
      });
    }
  }

  function renderAll() {
    renderMembers();
    renderDecks();
    renderPhaseStage();
  }

  async function refreshState(showNotify = false) {
    try {
      const res = await fetch(`/api/live/${boot.room_code}/state`);
      const data = await res.json();
      if (data.ok) {
        roomState = data.state;
        renderAll();
        if (showNotify) window.ddShowToast('Đã cập nhật trạng thái phòng mới nhất.');
      }
    } catch {}
  }

  dom.btnRefresh.addEventListener('click', () => {
    const now = Date.now();
    if (now - lastRefreshMs < 1500) return;
    lastRefreshMs = now;
    refreshState(true);
  });

  dom.btnCopyInvite.addEventListener('click', async () => {
    const text = `Vào Phòng cùng làm trên Tần Số · Mã phòng ${boot.room_code}
${boot.room_url}`;
    try {
      await navigator.clipboard.writeText(text);
      window.ddShowToast('Đã sao chép lời mời kèm mã phòng.');
    } catch {
      prompt('Sao chép liên kết phòng:', boot.room_url);
    }
  });

  if (dom.btnAddDeck) {
    dom.btnAddDeck.addEventListener('click', async () => {
      dom.btnAddDeck.disabled = true;
      try {
        const res = await fetch(`/api/live/${boot.room_code}/decks`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            question_count: Number(dom.deckCountSelect.value) || 20,
            seed_code: dom.deckSeedInput.value.trim().toUpperCase()
          })
        });
        const data = await res.json();
        if (!data.ok) {
          window.ddShowToast(data.error || 'Không thể thêm bộ câu hỏi.', 'bi-exclamation-triangle');
        } else {
          dom.deckSeedInput.value = '';
          roomState = data.state;
          renderAll();
          window.ddShowToast('Đã góp bộ câu hỏi vào hàng đợi của phòng.');
        }
      } finally {
        dom.btnAddDeck.disabled = false;
      }
    });
  }

  if (dom.btnQuickJoin) {
    dom.btnQuickJoin.addEventListener('click', async () => {
      const name = dom.quickJoinInput.value.trim();
      if (!name) {
        window.ddShowToast('Hãy nhập tên hiển thị của bạn.', 'bi-exclamation-circle');
        return;
      }
      const res = await fetch('/api/live/join', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ room_code: boot.room_code, display_name: name })
      });
      const data = await res.json();
      if (data.ok) {
        window.location.reload();
      } else {
        window.ddShowToast(data.error || 'Không thể tham gia phòng.', 'bi-exclamation-triangle');
      }
    });
  }

  if (window.ddSocket) {
    window.ddSocket.emit('live_join', { room_code: boot.room_code });
    window.ddSocket.on('live_room_event', (ev) => {
      if (!ev || ev.room_code !== boot.room_code) return;
      refreshState(false);
      if (ev.event === 'round_started') {
        window.ddShowToast('Cả phòng đã sẵn sàng — Vòng chơi mới vừa bắt đầu.', 'bi-play-circle-fill');
      } else if (ev.event === 'round_intermission') {
        window.ddShowToast('Cả phòng đã hoàn tất vòng này — Vào xem đối chiếu ngay.', 'bi-stars');
      }
    });
    setInterval(() => {
      window.ddSocket.emit('live_ping', { room_code: boot.room_code });
    }, 25000);
  }

  renderAll();
})();
