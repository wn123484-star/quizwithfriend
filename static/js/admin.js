(function () {
  'use strict';

  const isAdmin = Boolean(window.DD_ADMIN_BOOT && window.DD_ADMIN_BOOT.is_admin);
  let activeTab = 'overview';
  let qPage = 1;
  let qTotalPages = 1;
  let uPage = 1;
  let uTotalPages = 1;
  let gPage = 1;
  let gTotalPages = 1;
  let dailyChart = null;
  let catChart = null;
  let cachedQuestions = [];

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function getCssVar(name, fallback) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
  }

  function showAiOutputBox(ok, metaText, outputText) {
    const box = document.getElementById('aiTestOutputBox');
    if (!box) return;
    box.style.display = 'block';
    if (ok) {
      box.innerHTML = `
        <div class="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-2">
          <span class="key-status-badge ok"><i class="bi bi-check2-circle"></i> Phản hồi thật từ Groq</span>
          <span class="small text-muted-theme">${escapeHtml(metaText)}</span>
        </div>
        <div class="fw-medium" style="white-space:pre-wrap;line-height:1.55;">${escapeHtml(outputText)}</div>
      `;
    } else {
      box.innerHTML = `
        <div class="mb-1"><span class="key-status-badge warn"><i class="bi bi-exclamation-triangle"></i> Gọi thử thất bại</span></div>
        <div class="small text-muted-theme">${escapeHtml(outputText || metaText)}</div>
      `;
    }
  }

  function switchTab(tab) {
    activeTab = tab;
    document.querySelectorAll('.js-admin-tab').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-tab') === tab);
    });
    document.getElementById('adminTabOverview').style.display = tab === 'overview' ? 'block' : 'none';
    document.getElementById('adminTabQuestions').style.display = tab === 'questions' ? 'block' : 'none';
    document.getElementById('adminTabUsers').style.display = tab === 'users' ? 'block' : 'none';
    document.getElementById('adminTabGuests').style.display = tab === 'guests' ? 'block' : 'none';
    document.getElementById('adminTabGroq').style.display = tab === 'groq' ? 'block' : 'none';
    document.getElementById('adminTabAudit').style.display = tab === 'audit' ? 'block' : 'none';

    if (tab === 'overview') loadAnalytics();
    if (tab === 'questions') loadQuestions();
    if (tab === 'users') loadUsers();
    if (tab === 'guests') loadGuests();
    if (tab === 'groq' && isAdmin) loadGroqConfig();
    if (tab === 'audit') loadAuditLogs();
  }

  document.querySelectorAll('.js-admin-tab').forEach((btn) => {
    btn.addEventListener('click', () => switchTab(btn.getAttribute('data-tab')));
  });

  async function loadAnalytics() {
    const res = await fetch('/admin/api/analytics');
    const data = await res.json();
    if (!data.ok) return;
    const a = data.analytics;

    document.getElementById('adminKpiGrid').innerHTML = `
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">1. Người dùng & Khách vãng lai</div>
        <div class="admin-kpi-num">${a.growth.total_users} <span class="small fw-normal text-muted-theme">/ ${a.growth.total_guests} khách</span></div>
        <div class="small text-muted-theme mt-1">Ghé hôm nay: ${a.growth.today_visitors || 0} · Chuyển đổi: ${a.growth.guest_conversion_rate || 0}%</div>
      </div>
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">2. Lượt làm bài & Hoàn thành</div>
        <div class="admin-kpi-num">${a.growth.completed_attempts} <span class="small fw-normal text-muted-theme">(${a.growth.completion_rate}%)</span></div>
        <div class="small text-muted-theme mt-1">Tổng ${a.growth.total_attempts} lượt · ${a.growth.total_rooms} mã bộ</div>
      </div>
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">3. Ngân hàng câu hỏi</div>
        <div class="admin-kpi-num">${a.growth.active_questions}</div>
        <div class="small text-muted-theme mt-1">${a.growth.total_categories} chủ đề · Tổng kho ${a.growth.total_questions}</div>
      </div>
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">4. Tương tác & Đồng điệu</div>
        <div class="admin-kpi-num">${a.engagement.avg_match_percent}%</div>
        <div class="small text-muted-theme mt-1">Mở khóa 2 chiều: ${a.engagement.mutual_reveal_rate}% (${a.engagement.mutual_unlocked}/${a.engagement.total_consents})</div>
      </div>
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">5. Phòng cùng làm & Lịch hẹn</div>
        <div class="admin-kpi-num">${a.modes.live_total} <span class="small fw-normal text-muted-theme">phòng · ${a.modes.sched_total} hẹn</span></div>
        <div class="small text-muted-theme mt-1">Đang mở: ${a.modes.live_active} phòng · ${a.modes.sched_pending} lịch hẹn</div>
      </div>
      <div class="admin-kpi-card">
        <div class="small text-muted-theme mb-1">6. Động cơ Groq Đa Key</div>
        <div class="admin-kpi-num">${a.ai_engine.keys_active} <span class="small fw-normal text-muted-theme">key bật</span></div>
        <div class="small text-muted-theme mt-1">${a.ai_engine.eval_total} đánh giá · TB ${a.ai_engine.avg_latency_ms}ms</div>
      </div>
    `;

    document.getElementById('adminBatchesBody').innerHTML = (a.recent_batches || []).map((b) => `
      <tr>
        <td class="fw-semibold">${escapeHtml(b.pack_code)}</td>
        <td>${escapeHtml(b.filename)}</td>
        <td>${b.total_rows}</td>
        <td>${b.inserted_count}</td>
        <td>${b.updated_count}</td>
        <td><span class="key-status-badge ${b.status === 'success' ? 'ok' : 'warn'}">${escapeHtml(b.status)}</span></td>
        <td class="text-muted-theme">${escapeHtml(b.imported_at)}</td>
      </tr>
    `).join('') || '<tr><td colspan="7" class="text-center text-muted-theme py-3">Chưa có lịch sử nạp JSON.</td></tr>';

    if (typeof window.Chart === 'function') {
      const accent = getCssVar('--accent', '#3A5E4E');
      const diffCol = getCssVar('--diff-color', '#9C5A3C');
      const textSec = getCssVar('--text-secondary', '#665F55');
      const borderCol = getCssVar('--border-color', '#DED6C5');

      const dCanvas = document.getElementById('adminDailyChart');
      if (dCanvas) {
        if (dailyChart) dailyChart.destroy();
        dailyChart = new window.Chart(dCanvas, {
          type: 'bar',
          data: {
            labels: a.daily_activity.map((d) => d.label),
            datasets: [
              { label: 'Bắt đầu', data: a.daily_activity.map((d) => d.started), backgroundColor: diffCol, borderRadius: 6 },
              { label: 'Hoàn tất', data: a.daily_activity.map((d) => d.completed), backgroundColor: accent, borderRadius: 6 }
            ]
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              y: { beginAtZero: true, ticks: { precision: 0, color: textSec }, grid: { color: borderCol } },
              x: { ticks: { color: textSec }, grid: { display: false } }
            },
            plugins: { legend: { labels: { color: textSec } } }
          }
        });
      }

      const cCanvas = document.getElementById('adminCategoryChart');
      if (cCanvas) {
        if (catChart) catChart.destroy();
        const cats = (a.category_distribution || []).slice(0, 10);
        catChart = new window.Chart(cCanvas, {
          type: 'bar',
          data: {
            labels: cats.map((c) => c.name),
            datasets: [{ label: 'Số câu hỏi', data: cats.map((c) => c.count), backgroundColor: accent, borderRadius: 5 }]
          },
          options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              x: { beginAtZero: true, ticks: { precision: 0, color: textSec }, grid: { color: borderCol } },
              y: { ticks: { color: textSec, font: { size: 11 } }, grid: { display: false } }
            },
            plugins: { legend: { display: false } }
          }
        });
      }
    }
  }

  async function loadQuestions() {
    const search = document.getElementById('qSearchInput').value.trim();
    const catId = document.getElementById('qCategoryFilter').value;
    const status = document.getElementById('qStatusFilter').value;
    const qs = new URLSearchParams({ page: qPage, per_page: 20, search, category_id: catId, status });
    const res = await fetch(`/admin/api/questions?${qs.toString()}`);
    const data = await res.json();
    if (!data.ok) return;

    cachedQuestions = data.items || [];
    qTotalPages = data.pages || 1;
    document.getElementById('qPaginationInfo').textContent = `Trang ${data.page} / ${qTotalPages} · Tổng ${data.total} câu`;
    document.getElementById('btnQPrev').disabled = data.page <= 1;
    document.getElementById('btnQNext').disabled = data.page >= qTotalPages;

    document.getElementById('adminQuestionsBody').innerHTML = cachedQuestions.map((q) => `
      <tr>
        <td class="text-muted-theme small">${escapeHtml(q.external_uid)}</td>
        <td><span class="topic-pill py-0 px-2" style="font-size:0.72rem;">${escapeHtml(q.category_name)}</span></td>
        <td class="fw-medium">${escapeHtml(q.question_text)}</td>
        <td><span class="key-status-badge ${q.is_active ? 'ok' : 'muted'}">${q.is_active ? 'Đang bật' : 'Đang ẩn'}</span></td>
        <td class="text-nowrap">
          <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-edit-q" data-qid="${q.id}">Sửa</button>
          <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-toggle-q" data-qid="${q.id}">${q.is_active ? 'Ẩn' : 'Bật'}</button>
        </td>
      </tr>
    `).join('') || '<tr><td colspan="5" class="text-center text-muted-theme py-3">Không có câu hỏi phù hợp.</td></tr>';

    document.querySelectorAll('.js-toggle-q').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const qid = btn.getAttribute('data-qid');
        const r = await fetch(`/admin/api/questions/${qid}/toggle`, { method: 'POST' });
        const d = await r.json();
        if (d.ok) loadQuestions();
      });
    });

    document.querySelectorAll('.js-edit-q').forEach((btn) => {
      btn.addEventListener('click', () => {
        const qid = Number(btn.getAttribute('data-qid'));
        const item = cachedQuestions.find((x) => x.id === qid);
        if (!item) return;
        document.getElementById('editQId').value = String(item.id);
        document.getElementById('editQCategory').value = String(item.category_id);
        document.getElementById('editQText').value = item.question_text;
        document.getElementById('editQOptions').value = (item.options || []).join('\n');
        const modal = new window.bootstrap.Modal(document.getElementById('editQuestionModal'));
        modal.show();
      });
    });
  }

  document.getElementById('btnSaveEditQuestion').addEventListener('click', async () => {
    const qid = document.getElementById('editQId').value;
    const options = document.getElementById('editQOptions').value.split('\n').map((s) => s.trim()).filter(Boolean);
    const res = await fetch(`/admin/api/questions/${qid}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        category_id: Number(document.getElementById('editQCategory').value),
        question_text: document.getElementById('editQText').value.trim(),
        options
      })
    });
    const data = await res.json();
    if (data.ok) {
      window.bootstrap.Modal.getInstance(document.getElementById('editQuestionModal')).hide();
      window.ddShowToast('Đã cập nhật câu hỏi.');
      loadQuestions();
    } else {
      window.ddShowToast(data.error || 'Không thể lưu câu hỏi.', 'bi-exclamation-triangle');
    }
  });

  async function loadUsers() {
    const search = document.getElementById('uSearchInput').value.trim();
    const role = document.getElementById('uRoleFilter').value;
    const qs = new URLSearchParams({ page: uPage, per_page: 20, search, role });
    const res = await fetch(`/admin/api/users?${qs.toString()}`);
    const data = await res.json();
    if (!data.ok) return;

    uTotalPages = data.pages || 1;
    document.getElementById('uPaginationInfo').textContent = `Trang ${data.page} / ${uTotalPages} · Tổng ${data.total} tài khoản`;
    document.getElementById('btnUPrev').disabled = data.page <= 1;
    document.getElementById('btnUNext').disabled = data.page >= uTotalPages;

    document.getElementById('adminUsersBody').innerHTML = (data.items || []).map((u) => `
      <tr>
        <td>
          <div class="fw-semibold">${escapeHtml(u.display_name)}</div>
          <div class="small text-muted-theme">@${escapeHtml(u.username)}</div>
        </td>
        <td>${escapeHtml(u.email)}</td>
        <td><span class="topic-pill py-0 px-2" style="font-size:0.72rem;">${escapeHtml(u.role)}</span></td>
        <td><span class="key-status-badge ${u.is_active ? 'ok' : 'warn'}">${u.is_active ? 'Hoạt động' : 'Đang khóa'}</span></td>
        <td class="text-muted-theme small">${escapeHtml(u.last_login_at)}</td>
        <td class="text-nowrap">
          ${isAdmin ? `
            <select class="form-select form-select-sm d-inline-block w-auto py-1 js-user-role" data-uid="${u.id}" style="min-height:32px;font-size:0.78rem;">
              <option value="user" ${u.role === 'user' ? 'selected' : ''}>user</option>
              <option value="mod" ${u.role === 'mod' ? 'selected' : ''}>mod</option>
              <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>admin</option>
            </select>
            <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-user-toggle" data-uid="${u.id}" data-active="${u.is_active ? '1' : '0'}">${u.is_active ? 'Khóa' : 'Mở'}</button>
          ` : '<span class="small text-muted-theme">Chỉ xem</span>'}
        </td>
      </tr>
    `).join('');

    document.querySelectorAll('.js-user-role').forEach((sel) => {
      sel.addEventListener('change', async () => {
        const uid = sel.getAttribute('data-uid');
        const r = await fetch(`/admin/api/users/${uid}/update`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ role: sel.value })
        });
        const d = await r.json();
        if (d.ok) window.ddShowToast('Đã cập nhật vai trò.');
        else { window.ddShowToast(d.error || 'Lỗi', 'bi-exclamation-triangle'); loadUsers(); }
      });
    });

    document.querySelectorAll('.js-user-toggle').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const uid = btn.getAttribute('data-uid');
        const cur = btn.getAttribute('data-active') === '1';
        const r = await fetch(`/admin/api/users/${uid}/update`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ is_active: !cur })
        });
        const d = await r.json();
        if (d.ok) loadUsers();
        else window.ddShowToast(d.error || 'Lỗi', 'bi-exclamation-triangle');
      });
    });
  }

  async function loadGuests() {
    const search = document.getElementById('gSearchInput').value.trim();
    const status = document.getElementById('gStatusFilter').value;
    const qs = new URLSearchParams({ page: gPage, per_page: 20, search, status });
    const res = await fetch(`/admin/api/guests?${qs.toString()}`);
    const data = await res.json();
    if (!data.ok) return;

    gTotalPages = data.pages || 1;
    document.getElementById('gPaginationInfo').textContent = `Trang ${data.page} / ${gTotalPages} · Tổng ${data.total} phiên khách`;
    document.getElementById('btnGPrev').disabled = data.page <= 1;
    document.getElementById('btnGNext').disabled = data.page >= gTotalPages;

    const sumEl = document.getElementById('guestVisitorSummary');
    if (sumEl) {
      sumEl.textContent = `Lượt ghé ẩn danh hôm nay: ${data.today_visitors || 0} · Tổng lượt ghé tích lũy: ${data.total_visitors || 0}`;
    }

    document.getElementById('adminGuestsBody').innerHTML = (data.items || []).map((gItem) => `
      <tr>
        <td class="fw-semibold">${escapeHtml(gItem.display_name)}</td>
        <td>
          ${gItem.is_converted
            ? `<span class="key-status-badge ok">Đã gộp · @${escapeHtml(gItem.claimed_username)}</span>`
            : '<span class="key-status-badge muted">Đang là khách</span>'}
        </td>
        <td><strong>${gItem.attempts_count}</strong> lượt</td>
        <td class="small text-muted-theme">${escapeHtml(gItem.device_summary)}</td>
        <td class="small text-muted-theme">${escapeHtml(gItem.created_at)}</td>
        <td class="small text-muted-theme">${escapeHtml(gItem.last_seen_at)}</td>
      </tr>
    `).join('') || '<tr><td colspan="6" class="text-center text-muted-theme py-3">Chưa có phiên khách vãng lai nào.</td></tr>';
  }

  function populateModelSelect(selectEl, models, currentVal) {
    const list = Array.from(new Set([...(models || []), currentVal].filter(Boolean)));
    selectEl.innerHTML = list.map((m) => `<option value="${escapeHtml(m)}" ${m === currentVal ? 'selected' : ''}>${escapeHtml(m)}</option>`).join('');
  }

  async function loadGroqConfig() {
    const res = await fetch('/admin/api/ai/config');
    const data = await res.json();
    if (!data.ok) return;
    const cfg = data.config;

    document.getElementById('aiEnabledSwitch').checked = Boolean(cfg.is_enabled);
    document.getElementById('aiRequireRevealSwitch').checked = Boolean(cfg.require_mutual_reveal);
    document.getElementById('aiAllowGuestSwitch').checked = Boolean(cfg.allow_guests);
    document.getElementById('aiRotationStrategy').value = cfg.rotation_strategy || 'round_robin';
    document.getElementById('aiDailyLimit').value = cfg.daily_limit_per_user || 5;
    populateModelSelect(document.getElementById('aiPrimaryModel'), cfg.available_models, cfg.primary_model);
    populateModelSelect(document.getElementById('aiFallbackModel'), cfg.available_models, cfg.fallback_model);

    const hintEl = document.getElementById('aiModelsCountHint');
    if (hintEl) {
      hintEl.textContent = `${(cfg.available_models || []).length} mô hình khả dụng`;
    }

    const keysHost = document.getElementById('adminGroqKeysHost');
    keysHost.innerHTML = (data.keys || []).map((k) => {
      let badgeCls = 'muted';
      let badgeText = k.last_test_status || 'chưa test';
      if (k.in_cooldown) { badgeCls = 'warn'; badgeText = `Tạm nghỉ đến ${k.cooldown_until}`; }
      else if (k.last_test_status === 'ok') { badgeCls = 'ok'; badgeText = `OK · ${k.last_latency_ms || 0}ms`; }
      else if (k.last_test_status === 'error') { badgeCls = 'warn'; badgeText = 'Lỗi'; }

      return `
        <div class="subtle-box d-flex flex-wrap align-items-center justify-content-between gap-2">
          <div>
            <div class="d-flex flex-wrap align-items-center gap-2 mb-1">
              <span class="fw-bold small">${escapeHtml(k.label)}</span>
              <code class="small">${escapeHtml(k.masked_key)}</code>
              <span class="key-status-badge ${badgeCls}">${escapeHtml(badgeText)}</span>
            </div>
            <div class="small text-muted-theme">Ưu tiên ${k.priority} · Hôm nay: ${k.usage_today} · Tổng: ${k.usage_total}${k.last_test_message ? ' · ' + escapeHtml(k.last_test_message) : ''}</div>
          </div>
          ${isAdmin ? `
            <div class="d-flex gap-1">
              <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-test-key" data-kid="${k.id}">Test Key</button>
              <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-toggle-key" data-kid="${k.id}">${k.is_active ? 'Tắt' : 'Bật'}</button>
              <button type="button" class="btn btn-outline-theme btn-sm py-1 px-2 js-del-key" data-kid="${k.id}"><i class="bi bi-trash3"></i></button>
            </div>
          ` : ''}
        </div>
      `;
    }).join('') || '<div class="subtle-box small text-muted-theme text-center py-3">Chưa có Groq API Key nào. Hãy thêm key ở khung bên trái.</div>';

    document.getElementById('adminCriteriaHost').innerHTML = (data.criteria || []).map((c, i) => `
      <div class="subtle-box py-2 px-3">
        <div class="fw-semibold small">${i + 1}. ${escapeHtml(c.label)}</div>
        <div class="small text-muted-theme">${escapeHtml(c.description)}</div>
      </div>
    `).join('');

    keysHost.querySelectorAll('.js-test-key').forEach((btn) => {
      btn.addEventListener('click', async () => {
        btn.disabled = true;
        const oldText = btn.textContent;
        btn.textContent = 'Đang gọi thử...';
        try {
          const kid = btn.getAttribute('data-kid');
          const r = await fetch(`/admin/api/ai/keys/${kid}/test`, { method: 'POST' });
          const d = await r.json();
          window.ddShowToast(d.message || (d.ok ? 'Kết nối thành công.' : 'Test thất bại.'), d.ok ? 'bi-check-circle' : 'bi-exclamation-triangle');
          if (d.ok && d.sample_output) {
            showAiOutputBox(true, `${d.tested_model} · ${d.latency_ms}ms · ${d.total_tokens || 0} tokens`, d.sample_output);
          } else {
            showAiOutputBox(false, '', d.message || 'Không nhận được phản hồi từ Groq.');
          }
          await loadGroqConfig();
        } finally {
          btn.disabled = false;
          btn.textContent = oldText;
        }
      });
    });

    keysHost.querySelectorAll('.js-toggle-key').forEach((btn) => {
      btn.addEventListener('click', async () => {
        const kid = btn.getAttribute('data-kid');
        await fetch(`/admin/api/ai/keys/${kid}/toggle`, { method: 'POST' });
        loadGroqConfig();
      });
    });

    keysHost.querySelectorAll('.js-del-key').forEach((btn) => {
      btn.addEventListener('click', async () => {
        if (!confirm('Xóa API Key này khỏi kho xoay vòng?')) return;
        const kid = btn.getAttribute('data-kid');
        await fetch(`/admin/api/ai/keys/${kid}`, { method: 'DELETE' });
        loadGroqConfig();
      });
    });
  }

  async function loadAuditLogs() {
    const res = await fetch('/admin/api/audit-logs?limit=50');
    const data = await res.json();
    if (!data.ok) return;
    document.getElementById('adminAuditBody').innerHTML = (data.logs || []).map((l) => `
      <tr>
        <td class="text-muted-theme small text-nowrap">${escapeHtml(l.created_at)}</td>
        <td class="fw-semibold small">${escapeHtml(l.actor)}</td>
        <td><span class="topic-pill py-0 px-2" style="font-size:0.72rem;">${escapeHtml(l.action)}</span></td>
        <td class="small">${escapeHtml(l.target_type)} #${escapeHtml(l.target_id)}</td>
        <td class="small text-muted-theme">${escapeHtml(l.detail)}</td>
      </tr>
    `).join('') || '<tr><td colspan="5" class="text-center text-muted-theme py-3">Chưa có nhật ký.</td></tr>';
  }

  document.getElementById('btnFilterQuestions').addEventListener('click', () => { qPage = 1; loadQuestions(); });
  document.getElementById('btnQPrev').addEventListener('click', () => { if (qPage > 1) { qPage--; loadQuestions(); } });
  document.getElementById('btnQNext').addEventListener('click', () => { if (qPage < qTotalPages) { qPage++; loadQuestions(); } });

  document.getElementById('btnFilterUsers').addEventListener('click', () => { uPage = 1; loadUsers(); });
  document.getElementById('btnUPrev').addEventListener('click', () => { if (uPage > 1) { uPage--; loadUsers(); } });
  document.getElementById('btnUNext').addEventListener('click', () => { if (uPage < uTotalPages) { uPage++; loadUsers(); } });

  document.getElementById('btnFilterGuests').addEventListener('click', () => { gPage = 1; loadGuests(); });
  document.getElementById('btnGPrev').addEventListener('click', () => { if (gPage > 1) { gPage--; loadGuests(); } });
  document.getElementById('btnGNext').addEventListener('click', () => { if (gPage < gTotalPages) { gPage++; loadGuests(); } });

  const btnCleanupGuests = document.getElementById('btnCleanupGuests');
  if (btnCleanupGuests) {
    btnCleanupGuests.addEventListener('click', async () => {
      if (!confirm('Xóa các phiên khách rỗng (0 lượt làm) đã quá 30 ngày?')) return;
      btnCleanupGuests.disabled = true;
      try {
        const res = await fetch('/admin/api/guests/cleanup', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ days: 30 })
        });
        const d = await res.json();
        window.ddShowToast(d.ok ? `Đã dọn ${d.deleted} phiên khách rỗng.` : (d.error || 'Không thể dọn.'));
        loadGuests();
      } finally {
        btnCleanupGuests.disabled = false;
      }
    });
  }

  const btnSaveCfg = document.getElementById('btnSaveAiConfig');
  if (btnSaveCfg) {
    btnSaveCfg.addEventListener('click', async () => {
      const res = await fetch('/admin/api/ai/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          is_enabled: document.getElementById('aiEnabledSwitch').checked,
          require_mutual_reveal: document.getElementById('aiRequireRevealSwitch').checked,
          allow_guests: document.getElementById('aiAllowGuestSwitch').checked,
          primary_model: document.getElementById('aiPrimaryModel').value,
          fallback_model: document.getElementById('aiFallbackModel').value,
          rotation_strategy: document.getElementById('aiRotationStrategy').value,
          daily_limit_per_user: Number(document.getElementById('aiDailyLimit').value) || 5
        })
      });
      const d = await res.json();
      window.ddShowToast(d.ok ? 'Đã lưu cấu hình.' : (d.error || 'Lỗi lưu cấu hình.'));
    });
  }

  const btnAddKeys = document.getElementById('btnAddGroqKeys');
  if (btnAddKeys) {
    btnAddKeys.addEventListener('click', async () => {
      const raw = document.getElementById('newKeysTextarea').value.trim();
      if (!raw) { window.ddShowToast('Hãy dán ít nhất 1 Groq API Key.', 'bi-exclamation-circle'); return; }
      const res = await fetch('/admin/api/ai/keys', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          raw_keys: raw,
          label: document.getElementById('newKeyLabel').value.trim() || 'Groq Key',
          priority: Number(document.getElementById('newKeyPriority').value) || 10
        })
      });
      const d = await res.json();
      if (d.ok) {
        document.getElementById('newKeysTextarea').value = '';
        window.ddShowToast(`Đã thêm ${d.added_count} key vào kho xoay vòng.`);
        loadGroqConfig();
      } else {
        window.ddShowToast(d.error || 'Không thể thêm key.', 'bi-exclamation-triangle');
      }
    });
  }

  const btnFetchModels = document.getElementById('btnFetchGroqModels');
  if (btnFetchModels) {
    btnFetchModels.addEventListener('click', async () => {
      btnFetchModels.disabled = true;
      try {
        const res = await fetch('/admin/api/ai/models/fetch', { method: 'POST' });
        const d = await res.json();
        if (d.ok) {
          window.ddShowToast(`Đã tải ${d.models.length} mô hình chat khả dụng từ Groq.`);
          loadGroqConfig();
        } else {
          window.ddShowToast(d.error || 'Không thể tải danh sách mô hình.', 'bi-exclamation-triangle');
        }
      } finally {
        btnFetchModels.disabled = false;
      }
    });
  }

  const btnRunPrompt = document.getElementById('btnRunTestPrompt');
  if (btnRunPrompt) {
    btnRunPrompt.addEventListener('click', async () => {
      btnRunPrompt.disabled = true;
      const oldHtml = btnRunPrompt.innerHTML;
      btnRunPrompt.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Đang chạy...';
      try {
        const res = await fetch('/admin/api/ai/test-prompt', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            model: document.getElementById('aiPrimaryModel').value,
            prompt: document.getElementById('aiTestPromptInput').value.trim()
          })
        });
        const d = await res.json();
        if (d.ok) {
          showAiOutputBox(true, `${d.model} · ${d.key_label} · ${d.latency_ms}ms · ${d.total_tokens || 0} tokens`, d.output);
          loadGroqConfig();
        } else {
          showAiOutputBox(false, '', d.error || 'Chạy thử thất bại.');
        }
      } finally {
        btnRunPrompt.disabled = false;
        btnRunPrompt.innerHTML = oldHtml;
      }
    });
  }

  document.getElementById('btnAdminSyncBanks').addEventListener('click', async () => {
    const btn = document.getElementById('btnAdminSyncBanks');
    btn.disabled = true;
    try {
      const res = await fetch('/admin/api/banks/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ force: false })
      });
      const d = await res.json();
      window.ddShowToast(d.ok ? `Đã đồng bộ ${d.results.length} tệp JSON.` : 'Lỗi đồng bộ.');
      loadAnalytics();
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById('btnAdminRefreshAll').addEventListener('click', () => {
    switchTab(activeTab);
    window.ddShowToast('Đã làm mới dữ liệu quản trị.');
  });

  loadAnalytics();
})();
