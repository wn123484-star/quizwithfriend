(function () {
  'use strict';

  const boot = window.DD_RESULT_BOOT;
  if (!boot) return;

  const state = {
    activeTab: 'details',
    reviewFilter: 'all',
    isDetailsExpanded: false,
    activePartnerUid: boot.active_partner_uid || '',
    comparison: boot.comparison || null,
    groupStats: boot.group_stats || null,
    communityStats: boot.community_stats || null,
    lastManualRefreshMs: 0,
    lastPngDataUrl: '',
    evalRequestedFor: ''
  };

  const dom = {
    btnCopyInvite: document.getElementById('btnCopyInviteResult'),
    btnManualRefresh: document.getElementById('btnManualRefresh'),
    lastRefreshedAt: document.getElementById('lastRefreshedAt'),
    tabGroupCountBadge: document.getElementById('tabGroupCountBadge'),
    tabCommunityCountBadge: document.getElementById('tabCommunityCountBadge'),
    partnerPickerSection: document.getElementById('partnerPickerSection'),
    partnerPillHost: document.getElementById('partnerPillHost'),
    comparisonSummaryHost: document.getElementById('comparisonSummaryHost'),
    evaluationCardHost: document.getElementById('evaluationCardHost'),
    consentControlHost: document.getElementById('consentControlHost'),
    consentStatusCaption: document.getElementById('consentStatusCaption'),
    mutualConsentSwitch: document.getElementById('mutualConsentSwitch'),
    revealAllSwitch: document.getElementById('revealAllSwitch'),
    detailsSectionTitle: document.getElementById('detailsSectionTitle'),
    detailsSectionSub: document.getElementById('detailsSectionSub'),
    btnToggleDetailsBody: document.getElementById('btnToggleDetailsBody'),
    iconToggleDetailsBody: document.getElementById('iconToggleDetailsBody'),
    labelToggleDetailsBody: document.getElementById('labelToggleDetailsBody'),
    detailsCollapsibleBody: document.getElementById('detailsCollapsibleBody'),
    detailFilterHeader: document.getElementById('detailFilterHeader'),
    btnFilterAll: document.getElementById('btnFilterAll'),
    btnFilterMatch: document.getElementById('btnFilterMatch'),
    btnFilterDiff: document.getElementById('btnFilterDiff'),
    reviewSummaryCount: document.getElementById('reviewSummaryCount'),
    reviewListHost: document.getElementById('reviewListHost'),
    tabPanelDetails: document.getElementById('tabPanelDetails'),
    tabPanelGroupStats: document.getElementById('tabPanelGroupStats'),
    tabPanelCommunityStats: document.getElementById('tabPanelCommunityStats'),
    btnExportPng: document.getElementById('btnExportPng'),
    reportCaptureWrapper: document.getElementById('report-capture-wrapper'),
    pngLoadingBox: document.getElementById('pngLoadingBox'),
    pngPreviewImg: document.getElementById('pngPreviewImg'),
    btnDownloadPng: document.getElementById('btnDownloadPng')
  };

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function stampRefreshTime() {
    if (!dom.lastRefreshedAt) return;
    const now = new Date();
    dom.lastRefreshedAt.textContent = `Cập nhật lúc ${now.toLocaleTimeString('vi-VN')}`;
  }

  function updateTabBadges() {
    if (dom.tabGroupCountBadge && state.groupStats) {
      dom.tabGroupCountBadge.textContent = String(state.groupStats.completed_count || 0);
    }
    if (dom.tabCommunityCountBadge && state.communityStats) {
      dom.tabCommunityCountBadge.textContent = String(state.communityStats.room_total_completed || 0);
    }
  }

  function renderPartnerPills() {
    const gs = state.groupStats;
    const peers = gs && Array.isArray(gs.participants) ? gs.participants.filter((p) => !p.is_me) : [];
    if (!peers.length) {
      dom.partnerPickerSection.style.display = 'none';
      return;
    }
    dom.partnerPickerSection.style.display = 'block';
    dom.partnerPillHost.innerHTML = peers.map((p) => `
      <button type="button" class="partner-pill ${p.attempt_uid === state.activePartnerUid ? 'active' : ''}" data-partner-uid="${escapeHtml(p.attempt_uid)}">
        <i class="bi bi-person-circle"></i><span>${escapeHtml(p.name)}</span>
      </button>
    `).join('');
    dom.partnerPillHost.querySelectorAll('[data-partner-uid]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const uid = btn.getAttribute('data-partner-uid');
        if (uid) selectPartner(uid);
      });
    });
  }

  function renderEvaluationCard(ev) {
    if (!dom.evaluationCardHost) return;
    if (!ev) {
      dom.evaluationCardHost.innerHTML = '';
      return;
    }
    const highlightsHtml = (ev.highlights || []).map((line) => `<li class="small">${escapeHtml(line)}</li>`).join('');
    dom.evaluationCardHost.innerHTML = `
      <div class="evaluation-card">
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-1">
          <span class="topic-pill py-1 px-2"><i class="bi bi-chat-square-heart"></i><span>${escapeHtml(ev.title || 'Đánh giá')}</span></span>
        </div>
        <div class="fw-bold mb-1">${escapeHtml(ev.headline || '')}</div>
        <p class="small text-muted-theme mb-0">${escapeHtml(ev.summary || '')}</p>
        ${highlightsHtml ? `<ul class="evaluation-list">${highlightsHtml}</ul>` : ''}
        ${ev.suggestion ? `<div class="evaluation-suggestion"><i class="bi bi-lightbulb me-1" style="color:var(--accent);"></i>${escapeHtml(ev.suggestion)}</div>` : ''}
      </div>
    `;
  }

  async function maybeFetchEnhancedEvaluation() {
    const comp = state.comparison;
    if (!comp || !state.activePartnerUid) return;
    const ev = comp.evaluation;
    if (ev && ev.source === 'enhanced') return;
    const reqKey = `${state.activePartnerUid}:${comp.mutual_unlocked ? '1' : '0'}`;
    if (state.evalRequestedFor === reqKey) return;
    state.evalRequestedFor = reqKey;
    try {
      const res = await fetch(`/api/evaluations/pair/${encodeURIComponent(boot.attempt_uid)}/${encodeURIComponent(state.activePartnerUid)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      const data = await res.json();
      if (data.ok && data.evaluation && state.comparison && state.comparison.partner_attempt_uid === state.activePartnerUid) {
        state.comparison.evaluation = data.evaluation;
        renderEvaluationCard(data.evaluation);
      }
    } catch {}
  }

  function renderComparisonSummary() {
    const comp = state.comparison;
    if (!comp) {
      dom.consentControlHost.style.display = 'none';
      dom.comparisonSummaryHost.innerHTML = `
        <div class="subtle-box text-center py-4">
          <div class="fw-bold mb-1">Chưa có bạn bè hoàn tất chung liên kết này</div>
          <div class="small text-muted-theme">Gửi liên kết mời ở cột bên trái cho bạn bè. Khi họ hoàn tất, biểu đồ đồng điệu và phần đánh giá sẽ hiển thị ngay tại đây.</div>
        </div>
      `;
      renderEvaluationCard(null);
      return;
    }

    dom.consentControlHost.style.display = 'block';
    dom.mutualConsentSwitch.checked = Boolean(comp.my_consent);

    let caption = 'Mặc định chỉ hiện bức tranh tổng quan.';
    if (comp.consent_state === 'MUTUAL_UNLOCKED') {
      caption = 'Cả hai đã đồng ý — có thể mở xem chi tiết từng câu bên dưới.';
    } else if (comp.consent_state === 'ME_ONLY') {
      caption = `Bạn đã đồng ý — đang chờ ${comp.partner_name} gạt công tắc.`;
    } else if (comp.consent_state === 'PARTNER_ONLY') {
      caption = `${comp.partner_name} đã sẵn sàng mở chi tiết — gạt công tắc để xem ngay.`;
    }
    dom.consentStatusCaption.textContent = caption;

    const barsHtml = (comp.by_category || []).map((c) => `
      <div>
        <div class="d-flex justify-content-between small">
          <span class="fw-medium">${escapeHtml(c.category)}</span>
          <span class="text-muted-theme">${c.percent}% · ${c.match}/${c.total}</span>
        </div>
        <div class="cat-bar-track"><div class="cat-bar-fill" style="width:${c.percent}%;"></div></div>
      </div>
    `).join('');

    dom.comparisonSummaryHost.innerHTML = `
      <div class="row g-3 align-items-center">
        <div class="col-12 col-md-5">
          <div class="match-banner h-100">
            <div class="small fw-semibold text-muted-theme mb-1">${escapeHtml(comp.my_name)} & ${escapeHtml(comp.partner_name)}</div>
            <div class="score-ring" style="--pct:${comp.match_percent};">
              <div class="score-ring-inner">
                <div class="match-score">${comp.match_percent}%</div>
              </div>
            </div>
            <div class="small fw-medium">Đồng điệu ${comp.match_count} / ${comp.overlap_count} câu · Cốt lõi ${comp.weighted_percent}%</div>
            <div class="topic-pill mt-2"><i class="bi ${escapeHtml(comp.insight.icon)}"></i><span>${escapeHtml(comp.insight.text)}</span></div>
          </div>
        </div>
        <div class="col-12 col-md-7">
          <div class="subtle-box h-100">
            <div class="small fw-bold mb-2">Biểu đồ đồng điệu theo từng chủ đề</div>
            <div class="d-flex flex-column gap-2">${barsHtml}</div>
          </div>
        </div>
      </div>
    `;

    renderEvaluationCard(comp.evaluation);
    maybeFetchEnhancedEvaluation();
  }

  function renderDetailsSectionHeader() {
    const comp = state.comparison;
    const isUnlocked = Boolean(comp && comp.mutual_unlocked);
    const totalCount = comp ? comp.overlap_count : (boot.my_answers ? boot.my_answers.length : 0);

    if (isUnlocked) {
      dom.detailsSectionTitle.textContent = `Đối chiếu chi tiết từng câu (${totalCount} câu)`;
      dom.detailsSectionSub.textContent = 'Cả hai đã mở khóa — bấm để xem toàn bộ câu đồng điệu và khác biệt.';
      dom.labelToggleDetailsBody.textContent = state.isDetailsExpanded ? 'Thu gọn chi tiết' : 'Xem chi tiết từng câu';
    } else {
      dom.detailsSectionTitle.textContent = `Tóm tắt các câu đã trả lời (${totalCount} câu)`;
      dom.detailsSectionSub.textContent = comp
        ? `Xem lại lựa chọn của bạn. Đáp án của ${comp.partner_name} đang được giữ kín cho đến khi cả hai đồng ý.`
        : 'Bấm vào để xem lại danh sách câu hỏi và phương án bạn đã chọn.';
      dom.labelToggleDetailsBody.textContent = state.isDetailsExpanded ? 'Thu gọn tóm tắt' : 'Xem tóm tắt';
    }
    dom.iconToggleDetailsBody.className = state.isDetailsExpanded ? 'bi bi-chevron-up me-1' : 'bi bi-chevron-down me-1';
    dom.detailsCollapsibleBody.style.display = state.isDetailsExpanded ? 'block' : 'none';
  }

  function renderDetailsList() {
    renderDetailsSectionHeader();
    if (!state.isDetailsExpanded) return;

    const comp = state.comparison;
    const isUnlocked = Boolean(comp && comp.mutual_unlocked);

    if (isUnlocked) {
      dom.detailFilterHeader.style.display = 'flex';
      dom.btnFilterAll.textContent = `Tất cả · ${comp.overlap_count}`;
      dom.btnFilterMatch.textContent = `Đồng điệu · ${comp.match_count}`;
      dom.btnFilterDiff.textContent = `Khác biệt · ${comp.diff_count}`;
      dom.reviewSummaryCount.textContent = `${comp.match_count} đồng điệu · ${comp.diff_count} khác biệt`;
      document.querySelectorAll('.js-review-filter').forEach((b) => {
        b.classList.toggle('active', b.getAttribute('data-filter') === state.reviewFilter);
      });
    } else {
      dom.detailFilterHeader.style.display = 'none';
      state.reviewFilter = 'all';
    }

    const rows = comp ? comp.details : boot.my_answers;
    let html = '';

    if (comp && !isUnlocked) {
      html += `
        <div class="subtle-box mb-2 small">
          <i class="bi bi-lock-fill me-1" style="color: var(--accent);"></i>
          <strong>Đang ở chế độ tóm tắt:</strong> Đáp án từng câu của <strong>${escapeHtml(comp.partner_name)}</strong> được giữ kín cho đến khi cả hai cùng gạt công tắc mở khóa.
        </div>
      `;
    }

    let rendered = 0;
    rows.forEach((row) => {
      if (isUnlocked && state.reviewFilter === 'match' && row.status !== 'match') return;
      if (isUnlocked && state.reviewFilter === 'diff' && row.status !== 'diff') return;
      rendered++;
      let cls = 'review-item';
      let badge = '';
      let partnerLine = '';
      if (isUnlocked && row.status === 'match') {
        cls += ' is-match';
        badge = '<span class="status-badge match"><i class="bi bi-check2"></i> Đồng điệu</span>';
      } else if (isUnlocked && row.status === 'diff') {
        cls += ' is-diff';
        badge = '<span class="status-badge diff"><i class="bi bi-arrows-expand-vertical"></i> Khác biệt</span>';
        partnerLine = `<div class="small mt-1" style="color: var(--diff-color);"><strong>${escapeHtml(comp.partner_name)}:</strong> ${escapeHtml(row.partner_letter)}. ${escapeHtml(row.partner_text)}</div>`;
      }
      html += `
        <div class="${cls}">
          <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
            <span class="small fw-semibold text-muted-theme">Câu ${row.index} · ${escapeHtml(row.category)}</span>
            ${badge}
          </div>
          <div class="fw-semibold mb-1" style="font-size: 0.94rem;">${escapeHtml(row.question_text)}</div>
          <div class="small" style="color: var(--accent);"><strong>${escapeHtml(boot.player_name)}:</strong> ${escapeHtml(row.my_letter)}. ${escapeHtml(row.my_text)}</div>
          ${partnerLine}
        </div>
      `;
    });

    if (rendered === 0) {
      html += '<div class="subtle-box text-center small text-muted-theme py-4">Không có câu hỏi nào thuộc mục lọc này.</div>';
    }
    dom.reviewListHost.innerHTML = html;
  }

  function renderGroupStatsPanel() {
    const gs = state.groupStats;
    if (!gs) {
      dom.tabPanelGroupStats.innerHTML = '<div class="subtle-box small text-muted-theme">Chưa có dữ liệu nhóm chia sẻ.</div>';
      return;
    }

    const participantsRows = (gs.participants || []).map((p) => `
      <div class="d-flex align-items-center justify-content-between py-2 border-bottom" style="border-color:var(--border-color)!important;">
        <div>
          <span class="fw-semibold small">${escapeHtml(p.name)}</span>
          ${p.is_me ? '<span class="topic-pill py-0 px-2 ms-1" style="font-size:0.68rem;">Bạn</span>' : ''}
          ${p.is_guest ? '<span class="badge rounded-pill ms-1" style="background:var(--bg-surface);color:var(--text-secondary);font-size:0.65rem;">Nhanh</span>' : ''}
        </div>
        <div class="small text-muted-theme">${p.duration_sec}s · ${escapeHtml(p.completed_at)}</div>
      </div>
    `).join('');

    const pairwiseRows = (gs.pairwise || []).length
      ? gs.pairwise.map((pw) => `
          <div class="subtle-box py-2 px-3 d-flex justify-content-between align-items-center">
            <span class="small fw-semibold">${escapeHtml(pw.name_a)} & ${escapeHtml(pw.name_b)}</span>
            <span class="topic-pill py-1 px-2">${pw.match_percent}% · ${pw.match_count}/${pw.overlap_count}</span>
          </div>
        `).join('')
      : '<div class="small text-muted-theme">Cần tối thiểu 2 người hoàn tất trong nhóm để tạo bảng đối chiếu.</div>';

    const consensusHtml = (gs.consensus_questions || []).map((q) => `
      <div class="subtle-box py-2 px-3">
        <div class="d-flex justify-content-between small"><span class="fw-semibold">Câu ${q.index} · ${escapeHtml(q.category)}</span><span style="color:var(--match-color);font-weight:700;">${q.agreement_pct}% đồng thuận</span></div>
        <div class="small text-muted-theme mt-1">${escapeHtml(q.question_text)}</div>
      </div>
    `).join('');

    const debateHtml = (gs.debate_questions || []).map((q) => `
      <div class="subtle-box py-2 px-3">
        <div class="d-flex justify-content-between small"><span class="fw-semibold">Câu ${q.index} · ${escapeHtml(q.category)}</span><span style="color:var(--diff-color);font-weight:700;">${q.distinct_choices} góc nhìn</span></div>
        <div class="small text-muted-theme mt-1">${escapeHtml(q.question_text)}</div>
      </div>
    `).join('');

    dom.tabPanelGroupStats.innerHTML = `
      <div class="row g-2 mb-3">
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Hoàn tất</div><div class="h5 fw-bold mb-0">${gs.completed_count}</div></div></div>
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Đang làm</div><div class="h5 fw-bold mb-0">${gs.in_progress_count}</div></div></div>
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Trung bình</div><div class="h5 fw-bold mb-0">${gs.avg_duration_sec}s</div></div></div>
      </div>
      <div class="mb-3">
        <h4 class="h6 fw-bold mb-2">Thành viên trong liên kết này</h4>
        <div class="subtle-box py-1 px-3">${participantsRows || '<div class="small text-muted-theme py-2">Chưa có thành viên.</div>'}</div>
      </div>
      <div class="mb-3">
        <h4 class="h6 fw-bold mb-2">Độ đồng điệu nội bộ nhóm</h4>
        <div class="d-flex flex-column gap-2">${pairwiseRows}</div>
      </div>
      ${consensusHtml ? `<div class="mb-3"><h4 class="h6 fw-bold mb-2">Câu hỏi cả nhóm đồng thuận nhất</h4><div class="d-flex flex-column gap-2">${consensusHtml}</div></div>` : ''}
      ${debateHtml ? `<div><h4 class="h6 fw-bold mb-2">Câu hỏi đa chiều nhất</h4><div class="d-flex flex-column gap-2">${debateHtml}</div></div>` : ''}
    `;
  }

  function renderCommunityStatsPanel() {
    const cs = state.communityStats;
    if (!cs) {
      dom.tabPanelCommunityStats.innerHTML = '<div class="subtle-box small text-muted-theme">Chưa có dữ liệu cộng đồng.</div>';
      return;
    }

    const qBlocks = (cs.questions || []).map((q) => {
      if (!q.is_unlocked) {
        return `
          <div class="subtle-box">
            <div class="d-flex justify-content-between align-items-center mb-1">
              <span class="small fw-semibold text-muted-theme">Câu ${q.index} · ${escapeHtml(q.category)}</span>
              <span class="small text-muted-theme">${q.total_votes}/${cs.min_sample_size} lượt</span>
            </div>
            <div class="small fw-semibold mb-1">${escapeHtml(q.question_text)}</div>
            <div class="small text-muted-theme">Cần tối thiểu ${cs.min_sample_size} lượt hoàn tất toàn web để mở biểu đồ ẩn danh.</div>
          </div>
        `;
      }
      const bars = q.options.map((o) => `
        <div class="mb-1">
          <div class="d-flex justify-content-between small">
            <span class="${o.is_my_choice ? 'fw-bold' : ''}" style="${o.is_my_choice ? 'color:var(--accent);' : ''}">${escapeHtml(o.letter)}. ${escapeHtml(o.text)} ${o.is_my_choice ? '· Bạn chọn' : ''}</span>
            <span class="fw-semibold">${o.percent}%</span>
          </div>
          <div class="cat-bar-track"><div class="cat-bar-fill" style="width:${o.percent}%;opacity:${o.is_my_choice ? '1' : '0.45'};"></div></div>
        </div>
      `).join('');
      return `
        <div class="subtle-box">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-1 mb-1">
            <span class="small fw-semibold text-muted-theme">Câu ${q.index} · ${escapeHtml(q.category)} · ${q.total_votes} lượt ẩn danh</span>
            ${q.stance_label ? `<span class="topic-pill py-0 px-2" style="font-size:0.7rem;">${escapeHtml(q.stance_label)}</span>` : ''}
          </div>
          <div class="small fw-semibold mb-2">${escapeHtml(q.question_text)}</div>
          ${bars}
        </div>
      `;
    }).join('');

    dom.tabPanelCommunityStats.innerHTML = `
      <div class="row g-2 mb-3">
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Lượt hoàn tất</div><div class="h5 fw-bold mb-0">${cs.room_total_completed}</div></div></div>
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Hoàn thành</div><div class="h5 fw-bold mb-0">${cs.room_completion_rate}%</div></div></div>
        <div class="col-4"><div class="subtle-box text-center"><div class="small text-muted-theme">Trung bình</div><div class="h5 fw-bold mb-0">${cs.room_avg_duration_sec}s</div></div></div>
      </div>
      <div class="small text-muted-theme mb-3">Dữ liệu cộng đồng được tổng hợp ẩn danh trên toàn hệ thống với ngưỡng bảo vệ tối thiểu ${cs.min_sample_size} lượt.</div>
      <div class="d-flex flex-column gap-2">${qBlocks}</div>
    `;
  }

  function renderAll() {
    updateTabBadges();
    renderPartnerPills();
    renderComparisonSummary();
    renderDetailsList();
    renderGroupStatsPanel();
    renderCommunityStatsPanel();
  }

  async function selectPartner(partnerUid) {
    state.activePartnerUid = partnerUid;
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/compare/${partnerUid}`);
      const data = await res.json();
      if (data.ok) {
        state.comparison = data.comparison;
        stampRefreshTime();
        renderAll();
      }
    } catch {}
  }

  async function refreshAllLiveData(showNotify = false) {
    try {
      if (boot.group_code) {
        const gRes = await fetch(`/api/groups/${encodeURIComponent(boot.group_code)}/stats?attempt_uid=${encodeURIComponent(boot.attempt_uid)}`);
        const gData = await gRes.json();
        if (gData.ok) {
          state.groupStats = gData.group_stats;
          state.communityStats = gData.community_stats;
          const peers = (gData.group_stats.participants || []).filter((p) => !p.is_me);
          if (!state.activePartnerUid && peers.length > 0) {
            state.activePartnerUid = peers[0].attempt_uid;
          }
        }
      }
      if (state.activePartnerUid) {
        const cRes = await fetch(`/api/attempts/${boot.attempt_uid}/compare/${state.activePartnerUid}`);
        const cData = await cRes.json();
        if (cData.ok) state.comparison = cData.comparison;
      }
      stampRefreshTime();
      renderAll();
      if (showNotify) window.ddShowToast('Đã cập nhật dữ liệu mới nhất.');
    } catch {
      if (showNotify) window.ddShowToast('Không thể làm mới lúc này.', 'bi-wifi-off');
    }
  }

  if (dom.btnToggleDetailsBody) {
    dom.btnToggleDetailsBody.addEventListener('click', () => {
      state.isDetailsExpanded = !state.isDetailsExpanded;
      renderDetailsList();
    });
  }

  dom.btnManualRefresh.addEventListener('click', () => {
    const now = Date.now();
    if (now - state.lastManualRefreshMs < 2000) return;
    state.lastManualRefreshMs = now;
    refreshAllLiveData(true);
  });

  dom.mutualConsentSwitch.addEventListener('change', async () => {
    if (!state.activePartnerUid) return;
    const desired = dom.mutualConsentSwitch.checked;
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/consent/${state.activePartnerUid}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ allow_detail: desired })
      });
      const data = await res.json();
      if (data.ok) {
        state.comparison = data.comparison;
        stampRefreshTime();
        renderAll();
        if (data.comparison.mutual_unlocked) {
          window.ddShowToast('Đã mở khóa góc nhìn chi tiết giữa hai bạn.', 'bi-unlock-fill');
        } else if (desired) {
          window.ddShowToast('Đã bật đồng ý — đang chờ đối phương gạt công tắc.', 'bi-hourglass-split');
        } else {
          window.ddShowToast('Đã khóa lại về chế độ tóm tắt.', 'bi-lock');
        }
      }
    } catch {
      dom.mutualConsentSwitch.checked = !desired;
    }
  });

  dom.revealAllSwitch.addEventListener('change', async () => {
    const desired = dom.revealAllSwitch.checked;
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/reveal-all`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reveal_all: desired })
      });
      const data = await res.json();
      if (data.ok) {
        await refreshAllLiveData(false);
        window.ddShowToast(desired ? 'Đã bật mở chi tiết cho nhóm chia sẻ này.' : 'Đã tắt mở chi tiết mặc định.');
      }
    } catch {}
  });

  document.querySelectorAll('.js-result-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.activeTab = btn.getAttribute('data-tab') || 'details';
      document.querySelectorAll('.js-result-tab').forEach((b) => b.classList.toggle('active', b === btn));
      dom.tabPanelDetails.style.display = state.activeTab === 'details' ? 'block' : 'none';
      dom.tabPanelGroupStats.style.display = state.activeTab === 'group_stats' ? 'block' : 'none';
      dom.tabPanelCommunityStats.style.display = state.activeTab === 'community_stats' ? 'block' : 'none';
    });
  });

  document.querySelectorAll('.js-review-filter').forEach((btn) => {
    btn.addEventListener('click', () => {
      state.reviewFilter = btn.getAttribute('data-filter') || 'all';
      renderDetailsList();
    });
  });

  dom.btnCopyInvite.addEventListener('click', async () => {
    const text = `Cùng trả lời bộ câu hỏi Tần Số · Mã ${boot.seed_code} và đối chiếu với mình nhé!
${boot.invite_url}`;
    try {
      await navigator.clipboard.writeText(text);
      window.ddShowToast('Đã sao chép liên kết mời.');
    } catch {
      prompt('Sao chép liên kết mời:', boot.invite_url);
    }
  });

  function buildPngMarkup() {
    const comp = state.comparison;
    const isUnlocked = Boolean(comp && comp.mutual_unlocked);
    const rows = comp ? comp.details : boot.my_answers;
    const headerRight = comp
      ? `<div style="text-align:right;"><div style="font-size:12px;color:var(--text-secondary);">Mức độ đồng điệu</div><div style="font-size:36px;font-weight:700;color:var(--accent);">${comp.match_percent}%</div><div style="font-size:12px;color:var(--text-secondary);">${comp.match_count}/${comp.overlap_count} câu trùng</div></div>`
      : `<div style="text-align:right;"><div style="font-size:12px;color:var(--text-secondary);">Mã bộ câu hỏi</div><div style="font-size:20px;font-weight:700;color:var(--accent);">${escapeHtml(boot.seed_code)}</div></div>`;
    const bodyHtml = rows.map((r) => {
      let cls = 'report-row';
      let partnerRow = '';
      if (isUnlocked && r.status === 'match') cls += ' is-match';
      if (isUnlocked && r.status === 'diff') {
        cls += ' is-diff';
        partnerRow = `<div style="font-size:13px;color:var(--diff-color);margin-top:3px;"><strong>${escapeHtml(comp.partner_name)}:</strong> ${escapeHtml(r.partner_letter)}. ${escapeHtml(r.partner_text)}</div>`;
      }
      return `<div class="${cls}"><div style="font-size:11px;font-weight:600;color:var(--text-secondary);margin-bottom:3px;">CÂU ${r.index} · ${escapeHtml(r.category.toUpperCase())}</div><div style="font-size:14px;font-weight:600;margin-bottom:3px;">${escapeHtml(r.question_text)}</div><div style="font-size:13px;color:var(--accent);"><strong>${escapeHtml(boot.player_name)}:</strong> ${escapeHtml(r.my_letter)}. ${escapeHtml(r.my_text)}</div>${partnerRow}</div>`;
    }).join('');
    return `<div class="report-canvas-card" id="pngCardTarget"><div class="report-inner"><div style="display:flex;justify-content:space-between;align-items:flex-start;border-bottom:1px solid var(--border-color);padding-bottom:16px;margin-bottom:16px;"><div><div style="font-size:12px;font-weight:700;color:var(--accent);">TẦN SỐ</div><div style="font-size:22px;font-weight:700;margin-top:4px;">${comp ? 'Báo Cáo Mức Độ Đồng Điệu' : 'Phiếu Kết Quả Cá Nhân'}</div><div style="font-size:13px;color:var(--text-secondary);margin-top:4px;">${escapeHtml(boot.player_name)}${comp ? ' & ' + escapeHtml(comp.partner_name) : ''} · Mã ${escapeHtml(boot.seed_code)}</div></div>${headerRight}</div>${bodyHtml}</div></div>`;
  }

  dom.btnExportPng.addEventListener('click', async () => {
    const modalEl = document.getElementById('pngPreviewModal');
    const modal = window.bootstrap ? new window.bootstrap.Modal(modalEl) : null;
    if (modal) modal.show();
    dom.pngLoadingBox.style.display = 'block';
    dom.pngPreviewImg.style.display = 'none';
    dom.btnDownloadPng.disabled = true;
    try {
      dom.reportCaptureWrapper.innerHTML = buildPngMarkup();
      const target = document.getElementById('pngCardTarget');
      const bg = getComputedStyle(document.documentElement).getPropertyValue('--bg-page').trim();
      const canvas = await window.html2canvas(target, { scale: 2, useCORS: true, backgroundColor: bg || '#F5F1E8', logging: false });
      state.lastPngDataUrl = canvas.toDataURL('image/png');
      dom.pngPreviewImg.src = state.lastPngDataUrl;
      dom.pngPreviewImg.style.display = 'block';
      dom.btnDownloadPng.disabled = false;
    } catch {
      window.ddShowToast('Không thể kết xuất ảnh báo cáo.', 'bi-exclamation-triangle');
    } finally {
      dom.reportCaptureWrapper.innerHTML = '';
      dom.pngLoadingBox.style.display = 'none';
    }
  });

  dom.btnDownloadPng.addEventListener('click', () => {
    if (!state.lastPngDataUrl) return;
    const a = document.createElement('a');
    a.href = state.lastPngDataUrl;
    a.download = `tan-so-${boot.seed_code}.png`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.ddShowToast('Đã tải ảnh PNG về máy.');
  });

  if (window.ddSocket) {
    window.ddSocket.emit('join_attempt_room', {
      attempt_uid: boot.attempt_uid,
      group_code: boot.group_code
    });
    window.ddSocket.on('consent_updated', (ev) => {
      if (ev && ev.attempt_uid === boot.attempt_uid) {
        refreshAllLiveData(false);
        window.ddShowToast(
          ev.mutual_unlocked
            ? `${ev.actor_name} đã đồng ý — Góc nhìn chi tiết đã mở khóa.`
            : `${ev.actor_name} vừa cập nhật trạng thái công tắc chi tiết.`,
          'bi-unlock'
        );
      }
    });
    window.ddSocket.on('group_updated', (ev) => {
      if (ev && ev.group_code === boot.group_code) {
        refreshAllLiveData(false);
        if (ev.attempt_uid !== boot.attempt_uid) {
          window.ddShowToast(`${ev.player_name} vừa hoàn tất bộ câu hỏi này.`, 'bi-people-fill');
        }
      }
    });
  }

  stampRefreshTime();
  renderAll();
})();
