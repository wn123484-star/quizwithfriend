(function () {
  'use strict';

  const boot = window.DD_SCHEDULE_BOOT;
  if (!boot) return;

  let driftData = boot.drift || null;
  let activeMatrixFilter = 'all';
  let timelineChartInst = null;
  let radarChartInst = null;
  let driftEvalRequested = '';

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  document.querySelectorAll('.js-detail-respond').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const decision = btn.getAttribute('data-decision');
      const res = await fetch(`/api/schedules/${boot.schedule_uid}/respond`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decision })
      });
      const data = await res.json();
      if (data.ok) window.location.reload();
      else window.ddShowToast(data.error || 'Không thể xử lý.', 'bi-exclamation-triangle');
    });
  });

  const btnEnter = document.getElementById('btnEnterScheduleQuiz');
  if (btnEnter) {
    btnEnter.addEventListener('click', async () => {
      btnEnter.disabled = true;
      const res = await fetch(`/api/schedules/${boot.schedule_uid}/enter`, { method: 'POST' });
      const data = await res.json();
      if (data.ok && data.target_url) {
        window.location.href = data.target_url;
      } else {
        window.ddShowToast(data.error || 'Chưa thể vào làm bài.', 'bi-exclamation-triangle');
        btnEnter.disabled = false;
      }
    });
  }

  if (!driftData) return;

  const dom = {
    kpiGrid: document.getElementById('driftKpiGrid'),
    radarHighlight: document.getElementById('radarShiftHighlight'),
    driftEvalHost: document.getElementById('driftEvalHost'),
    consentCaption: document.getElementById('driftConsentCaption'),
    consentSwitch: document.getElementById('driftConsentSwitch'),
    btnRefresh: document.getElementById('btnRefreshDrift'),
    matrixSection: document.getElementById('transitionMatrixSection'),
    matrixSummaryGrid: document.getElementById('matrixSummaryGrid'),
    transitionItemsHost: document.getElementById('transitionItemsHost'),
    swapBadge: document.getElementById('swapCountBadge')
  };

  function getCssVar(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  }

  function renderKpis() {
    const d = driftData;
    const deltaSign = d.delta_match > 0 ? '+' : '';
    const deltaText = d.has_previous ? `${deltaSign}${d.delta_match}%` : 'Mốc đầu';
    const consMe = d.self_consistency_me !== null ? `${d.self_consistency_me}%` : '—';
    const consPartner = d.self_consistency_partner !== null ? `${d.self_consistency_partner}%` : '—';

    dom.kpiGrid.innerHTML = `
      <div class="kpi-box">
        <div class="small text-muted-theme mb-1">Đồng điệu lần này</div>
        <div class="kpi-value">${d.new_match_percent}%</div>
        <div class="small text-muted-theme mt-1">Cốt lõi ${d.new_weighted_percent}%</div>
      </div>
      <div class="kpi-box">
        <div class="small text-muted-theme mb-1">Biến thiên so lần trước</div>
        <div class="kpi-value">${deltaText}</div>
        <div class="small text-muted-theme mt-1">${escapeHtml(d.trend_label)}</div>
      </div>
      <div class="kpi-box">
        <div class="small text-muted-theme mb-1">Ổn định quan điểm · ${escapeHtml(d.my_name)}</div>
        <div class="kpi-value">${consMe}</div>
        <div class="small text-muted-theme mt-1">${d.retake_mode === 'same_deck' ? 'Giữ nguyên đáp án cũ' : 'Bộ câu hỏi mới'}</div>
      </div>
      <div class="kpi-box">
        <div class="small text-muted-theme mb-1">Ổn định quan điểm · ${escapeHtml(d.partner_name)}</div>
        <div class="kpi-value">${consPartner}</div>
        <div class="small text-muted-theme mt-1">${d.timeline ? d.timeline.length : 1} cột mốc đã ghi nhận</div>
      </div>
    `;
  }

  function renderEvaluation() {
    if (!dom.driftEvalHost) return;
    const ev = driftData.evaluation;
    if (!ev) {
      dom.driftEvalHost.innerHTML = '';
      return;
    }
    const highlightsHtml = (ev.highlights || []).map((line) => `<li class="small">${escapeHtml(line)}</li>`).join('');
    dom.driftEvalHost.innerHTML = `
      <div class="evaluation-card">
        <div class="mb-1">
          <span class="topic-pill py-1 px-2"><i class="bi bi-chat-square-heart"></i><span>${escapeHtml(ev.title || 'Đánh giá')}</span></span>
        </div>
        <div class="fw-bold mb-1">${escapeHtml(ev.headline || '')}</div>
        <p class="small text-muted-theme mb-0">${escapeHtml(ev.summary || '')}</p>
        ${highlightsHtml ? `<ul class="evaluation-list">${highlightsHtml}</ul>` : ''}
        ${ev.suggestion ? `<div class="evaluation-suggestion"><i class="bi bi-lightbulb me-1" style="color:var(--accent);"></i>${escapeHtml(ev.suggestion)}</div>` : ''}
      </div>
    `;
    maybeFetchEnhancedDriftEval();
  }

  async function maybeFetchEnhancedDriftEval() {
    if (!driftData || !driftData.evaluation || driftData.evaluation.source === 'enhanced') return;
    const key = `${boot.schedule_uid}:${driftData.comparison && driftData.comparison.mutual_unlocked ? '1' : '0'}`;
    if (driftEvalRequested === key) return;
    driftEvalRequested = key;
    try {
      const res = await fetch(`/api/evaluations/drift/${encodeURIComponent(boot.schedule_uid)}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      const data = await res.json();
      if (data.ok && data.evaluation) {
        driftData.evaluation = data.evaluation;
        renderEvaluation();
      }
    } catch {}
  }

  function renderCharts() {
    if (typeof window.Chart !== 'function') return;
    const accent = getCssVar('--accent', '#3A5E4E');
    const diffCol = getCssVar('--diff-color', '#9C5A3C');
    const textSec = getCssVar('--text-secondary', '#665F55');
    const borderCol = getCssVar('--border-color', '#DED6C5');

    const tlCanvas = document.getElementById('timelineChart');
    if (tlCanvas) {
      if (timelineChartInst) timelineChartInst.destroy();
      const tl = driftData.timeline || [];
      timelineChartInst = new window.Chart(tlCanvas, {
        type: 'line',
        data: {
          labels: tl.map((p) => p.label),
          datasets: [
            {
              label: 'Đồng điệu tổng thể',
              data: tl.map((p) => p.match_percent),
              borderColor: accent,
              backgroundColor: accent,
              tension: 0.3,
              borderWidth: 3,
              pointRadius: 5
            },
            {
              label: 'Đồng điệu cốt lõi',
              data: tl.map((p) => p.weighted_percent),
              borderColor: diffCol,
              backgroundColor: diffCol,
              borderDash: [6, 4],
              tension: 0.3,
              borderWidth: 2,
              pointRadius: 4
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            y: { min: 0, max: 100, ticks: { color: textSec }, grid: { color: borderCol } },
            x: { ticks: { color: textSec }, grid: { display: false } }
          },
          plugins: { legend: { labels: { color: textSec } } }
        }
      });
    }

    const rdCanvas = document.getElementById('radarChart');
    const radar = driftData.radar || { labels: [], prev_scores: [], new_scores: [] };
    if (dom.radarHighlight) {
      if (radar.top_rising) {
        dom.radarHighlight.textContent = `Tăng mạnh: ${radar.top_rising.category} +${radar.top_rising.delta}%`;
      } else {
        dom.radarHighlight.textContent = `${radar.labels.length} nhóm chủ đề`;
      }
    }
    if (rdCanvas && radar.labels.length > 0) {
      if (radarChartInst) radarChartInst.destroy();
      const datasets = [
        {
          label: 'Lần này',
          data: radar.new_scores,
          borderColor: accent,
          backgroundColor: 'rgba(58, 94, 78, 0.22)',
          borderWidth: 2.5
        }
      ];
      if (driftData.has_previous) {
        datasets.push({
          label: 'Lần trước',
          data: radar.prev_scores,
          borderColor: diffCol,
          backgroundColor: 'rgba(156, 90, 60, 0.14)',
          borderDash: [5, 4],
          borderWidth: 2
        });
      }
      radarChartInst = new window.Chart(rdCanvas, {
        type: 'radar',
        data: { labels: radar.labels, datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: {
            r: {
              min: 0,
              max: 100,
              ticks: { display: false },
              pointLabels: { color: textSec, font: { size: 11 } },
              grid: { color: borderCol },
              angleLines: { color: borderCol }
            }
          },
          plugins: { legend: { labels: { color: textSec } } }
        }
      });
    }
  }

  function renderConsentAndMatrix() {
    const comp = driftData.comparison;
    dom.consentSwitch.checked = Boolean(comp && comp.my_consent);
    if (comp.consent_state === 'MUTUAL_UNLOCKED') {
      dom.consentCaption.textContent = 'Cả hai đã đồng ý — chi tiết đáp án cũ và mới của đối phương đã mở khóa.';
    } else if (comp.consent_state === 'ME_ONLY') {
      dom.consentCaption.textContent = `Bạn đã mở khóa — đang chờ ${driftData.partner_name} gạt công tắc đồng ý.`;
    } else if (comp.consent_state === 'PARTNER_ONLY') {
      dom.consentCaption.textContent = `${driftData.partner_name} đã đồng ý mở chi tiết — gạt công tắc để xem ngay.`;
    } else {
      dom.consentCaption.textContent = 'Mặc định giữ kín đáp án chi tiết của đối phương cho đến khi cả hai cùng đồng ý.';
    }

    if (driftData.retake_mode !== 'same_deck' || !driftData.transition_items || !driftData.transition_items.length) {
      dom.matrixSection.style.display = 'none';
      return;
    }

    dom.matrixSection.style.display = 'block';
    const ts = driftData.transition_summary;
    if (ts.swap_count > 0) {
      dom.swapBadge.style.display = 'inline-flex';
      dom.swapBadge.textContent = `${ts.swap_count} câu Hoán đổi vị trí`;
    } else {
      dom.swapBadge.style.display = 'none';
    }

    const cards = [
      { key: 'anchored_match', label: 'Đồng điệu bền vững', count: ts.anchored_match },
      { key: 'co_evolution', label: 'Cùng nhịp chuyển hóa', count: ts.co_evolution },
      { key: 'convergence', label: 'Hội tụ góc nhìn', count: ts.convergence },
      { key: 'divergence', label: 'Phân tách góc nhìn', count: ts.divergence },
      { key: 'persistent_diff', label: 'Khác biệt bền vững', count: ts.persistent_diff }
    ];

    dom.matrixSummaryGrid.innerHTML = cards.map((c) => `
      <button type="button" class="matrix-pill-card ${activeMatrixFilter === c.key ? 'active' : ''}" data-mfilter="${c.key}">
        <div class="h4 fw-bold mb-1" style="color: var(--accent);">${c.count}</div>
        <div class="small fw-semibold">${c.label}</div>
      </button>
    `).join('');

    dom.matrixSummaryGrid.querySelectorAll('[data-mfilter]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const key = btn.getAttribute('data-mfilter');
        activeMatrixFilter = activeMatrixFilter === key ? 'all' : key;
        renderConsentAndMatrix();
      });
    });

    const unlocked = Boolean(comp.mutual_unlocked);
    const items = driftData.transition_items.filter((it) => activeMatrixFilter === 'all' || it.state === activeMatrixFilter);
    dom.transitionItemsHost.innerHTML = items.map((it) => {
      let partnerBlock = '';
      if (unlocked) {
        partnerBlock = `
          <div class="small mt-1" style="color: var(--diff-color);">
            <strong>${escapeHtml(driftData.partner_name)}:</strong>
            Lần trước ${escapeHtml(it.partner_prev_letter)}. ${escapeHtml(it.partner_prev_text)}
            → Lần này ${escapeHtml(it.partner_new_letter)}. ${escapeHtml(it.partner_new_text)}
          </div>
        `;
      } else {
        partnerBlock = '<div class="small text-muted-theme mt-1"><i class="bi bi-lock me-1"></i>Đáp án chi tiết của đối phương đang khóa</div>';
      }
      return `
        <div class="drift-item state-${escapeHtml(it.state)}">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-1">
            <span class="small fw-semibold text-muted-theme">Câu ${it.index} · ${escapeHtml(it.category)}</span>
            <span class="topic-pill py-0 px-2" style="font-size:0.72rem;">${escapeHtml(it.state_label)}</span>
          </div>
          <div class="fw-semibold small mb-1">${escapeHtml(it.question_text)}</div>
          <div class="small" style="color: var(--accent);">
            <strong>${escapeHtml(driftData.my_name)}:</strong>
            Lần trước ${escapeHtml(it.my_prev_letter)}. ${escapeHtml(it.my_prev_text)}
            → Lần này ${escapeHtml(it.my_new_letter)}. ${escapeHtml(it.my_new_text)}
          </div>
          ${partnerBlock}
        </div>
      `;
    }).join('');
  }

  async function refreshDrift(notify = false) {
    const res = await fetch(`/api/schedules/${boot.schedule_uid}/drift`);
    const data = await res.json();
    if (data.ok && data.drift) {
      driftData = data.drift;
      renderKpis();
      renderEvaluation();
      renderCharts();
      renderConsentAndMatrix();
      if (notify) window.ddShowToast('Đã cập nhật dữ liệu Nhịp chuyển biến mới nhất.');
    }
  }

  dom.btnRefresh.addEventListener('click', () => refreshDrift(true));

  dom.consentSwitch.addEventListener('change', async () => {
    const desired = dom.consentSwitch.checked;
    const res = await fetch(`/api/attempts/${driftData.my_attempt_uid}/consent/${driftData.partner_attempt_uid}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ allow_detail: desired })
    });
    const data = await res.json();
    if (data.ok) {
      await refreshDrift(false);
      window.ddShowToast(data.comparison.mutual_unlocked ? 'Đã mở khóa chi tiết hai chiều.' : 'Đã cập nhật công tắc chi tiết.');
    }
  });

  if (window.ddSocket) {
    window.ddSocket.emit('join_attempt_room', { attempt_uid: driftData.my_attempt_uid, group_code: '' });
    window.ddSocket.on('consent_updated', (ev) => {
      if (ev && ev.attempt_uid === driftData.my_attempt_uid) {
        refreshDrift(false);
      }
    });
  }

  renderKpis();
  renderEvaluation();
  renderCharts();
  renderConsentAndMatrix();
})();
