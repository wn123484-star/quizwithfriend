(function () {
  'use strict';

  const THEMES = window.DD_THEMES || [];
  const THEME_MAP = new Map(THEMES.map((t) => [t.id, t]));
  const toastHost = document.getElementById('toastHost');
  const htmlEl = document.documentElement;
  const themeIcon = document.getElementById('themeQuickIcon');

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function showToast(message, iconClass = 'bi-check-circle') {
    if (!toastHost) return;
    const el = document.createElement('div');
    el.className = 'app-toast mb-2';
    el.innerHTML = `<i class="bi ${iconClass}" style="color: var(--accent);"></i><span>${escapeHtml(message)}</span>`;
    toastHost.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transition = 'opacity 0.25s ease';
      setTimeout(() => el.remove(), 260);
    }, 3000);
  }

  window.ddShowToast = showToast;

  async function applyTheme(themeId, persist = true, notify = false) {
    const info = THEME_MAP.get(themeId) || THEME_MAP.get('sage');
    if (!info) return;
    htmlEl.setAttribute('data-theme', info.id);
    htmlEl.setAttribute('data-mode', info.mode);
    if (themeIcon) {
      themeIcon.className = info.mode === 'dark' ? 'bi bi-sun' : 'bi bi-moon-stars';
    }
    localStorage.setItem('dd_theme_id', info.id);
    if (info.mode === 'light') {
      localStorage.setItem('dd_last_light_theme', info.id);
    } else {
      localStorage.setItem('dd_last_dark_theme', info.id);
    }
    document.querySelectorAll('[data-theme-pick]').forEach((btn) => {
      const isAct = btn.getAttribute('data-theme-pick') === info.id;
      btn.classList.toggle('active', isAct);
      const checkEl = btn.querySelector('.js-theme-check');
      if (checkEl) checkEl.style.display = isAct ? 'inline-block' : 'none';
    });
    document.querySelectorAll('.js-live-theme-select').forEach((sel) => {
      if (sel.value !== info.id) sel.value = info.id;
    });
    const activeLabel = document.getElementById('activeThemeLabel');
    if (activeLabel) {
      activeLabel.textContent = `Đang dùng: ${info.name} · ${info.mode_label}`;
    }
    if (persist) {
      try {
        await fetch('/api/preferences/theme', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ theme_id: info.id })
        });
      } catch {}
    }
    if (notify) {
      showToast(`Đã chuyển sang giao diện ${info.name}.`, 'bi-palette2');
    }
  }

  window.ddApplyTheme = applyTheme;

  document.querySelectorAll('[data-theme-pick]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const picked = btn.getAttribute('data-theme-pick');
      applyTheme(picked, true, true);
      const modalEl = document.getElementById('themePickerModal');
      if (modalEl && window.bootstrap) {
        const inst = window.bootstrap.Modal.getInstance(modalEl);
        if (inst) inst.hide();
      }
    });
  });

  document.querySelectorAll('.js-live-theme-select').forEach((sel) => {
    sel.addEventListener('change', () => {
      applyTheme(sel.value, true, false);
    });
  });

  const btnQuickToggle = document.getElementById('btnThemeQuickToggle');
  if (btnQuickToggle) {
    btnQuickToggle.addEventListener('click', () => {
      const curId = htmlEl.getAttribute('data-theme') || 'sage';
      const cur = THEME_MAP.get(curId) || THEME_MAP.get('sage');
      if (cur && cur.mode === 'light') {
        const lastDark = localStorage.getItem('dd_last_dark_theme');
        const nextId = (THEME_MAP.has(lastDark) && THEME_MAP.get(lastDark).mode === 'dark') ? lastDark : 'forest';
        applyTheme(nextId, true, false);
      } else {
        const lastLight = localStorage.getItem('dd_last_light_theme');
        const nextId = (THEME_MAP.has(lastLight) && THEME_MAP.get(lastLight).mode === 'light') ? lastLight : 'sage';
        applyTheme(nextId, true, false);
      }
    });
  }

  const notifBadge = document.getElementById('notifUnreadBadge');
  const notifListHost = document.getElementById('notifListHost');
  const btnNotifDropdown = document.getElementById('btnNotifDropdown');
  const btnMarkAllRead = document.getElementById('btnMarkAllRead');

  function updateUnreadBadge(count) {
    if (!notifBadge) return;
    const n = Number(count) || 0;
    if (n > 0) {
      notifBadge.textContent = n > 99 ? '99+' : String(n);
      notifBadge.style.display = 'inline-flex';
    } else {
      notifBadge.style.display = 'none';
    }
  }

  async function loadNotifications() {
    if (!notifListHost) return;
    try {
      const res = await fetch('/api/notifications');
      const data = await res.json();
      if (!data.ok) return;
      updateUnreadBadge(data.unread_count);
      if (!data.items || data.items.length === 0) {
        notifListHost.innerHTML = '<div class="text-center small text-muted-theme py-4">Chưa có thông báo mới.</div>';
        return;
      }
      notifListHost.innerHTML = data.items.map((item) => {
        const href = item.target_url || '#';
        return `
          <a href="${escapeHtml(href)}" class="notif-item ${item.is_read ? '' : 'unread'}" data-notif-id="${item.id}">
            <div class="d-flex justify-content-between align-items-start gap-2">
              <div class="fw-semibold small">${escapeHtml(item.title)}</div>
              ${item.is_read ? '' : '<span class="badge rounded-pill" style="background:var(--accent);font-size:0.65rem;">Mới</span>'}
            </div>
            <div class="text-muted-theme mt-1" style="font-size:0.78rem;">${escapeHtml(item.body)}</div>
            <div class="text-muted-theme mt-1" style="font-size:0.7rem;">${escapeHtml(item.created_at)}</div>
          </a>
        `;
      }).join('');
      notifListHost.querySelectorAll('[data-notif-id]').forEach((el) => {
        el.addEventListener('click', () => {
          const nid = el.getAttribute('data-notif-id');
          if (nid) {
            fetch(`/api/notifications/${nid}/read`, { method: 'POST' }).catch(() => {});
          }
        });
      });
    } catch {}
  }

  if (btnNotifDropdown) {
    btnNotifDropdown.addEventListener('click', loadNotifications);
  }

  if (btnMarkAllRead) {
    btnMarkAllRead.addEventListener('click', async (ev) => {
      ev.preventDefault();
      ev.stopPropagation();
      try {
        await fetch('/api/notifications/read-all', { method: 'POST' });
        updateUnreadBadge(0);
        loadNotifications();
      } catch {}
    });
  }

  if (typeof window.io === 'function') {
    try {
      const socket = window.io({ transports: ['polling'], upgrade: false });
      window.ddSocket = socket;
      socket.on('new_notification', (payload) => {
        const cur = notifBadge && notifBadge.style.display !== 'none' ? parseInt(notifBadge.textContent, 10) || 0 : 0;
        updateUnreadBadge(cur + 1);
        if (payload && payload.title) {
          showToast(payload.title, 'bi-bell-fill');
        }
      });
    } catch {}
  }

  document.querySelectorAll('.js-daily-opt').forEach((btn) => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.js-daily-opt').forEach((b) => b.classList.remove('selected'));
      btn.classList.add('selected');
      const feedback = document.getElementById('dailyQuestionFeedback');
      if (feedback) {
        feedback.style.display = 'block';
        feedback.textContent = 'Đã ghi nhận lựa chọn của bạn hôm nay. Tạo mã kết nối để rủ bạn bè cùng thử ngay.';
      }
    });
  });

  document.querySelectorAll('.js-avatar-pick').forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-target-input');
      const val = btn.getAttribute('data-avatar-val');
      const previewId = btn.getAttribute('data-preview-id');
      const labelId = btn.getAttribute('data-label-id');
      const bg = btn.getAttribute('data-avatar-bg') || '';
      const fg = btn.getAttribute('data-avatar-fg') || '';
      const label = btn.getAttribute('data-avatar-label') || '';
      const inputEl = document.getElementById(targetId);
      if (inputEl) inputEl.value = val;
      btn.parentElement.querySelectorAll('.js-avatar-pick').forEach((b) => b.classList.remove('selected'));
      btn.classList.add('selected');

      const svgHtml = btn.innerHTML;
      if (previewId) {
        const prevEl = document.getElementById(previewId);
        if (prevEl) {
          prevEl.innerHTML = svgHtml;
          if (bg) prevEl.style.background = bg;
          if (fg) prevEl.style.color = fg;
          prevEl.style.transform = 'scale(1.08)';
          setTimeout(() => { prevEl.style.transform = ''; }, 160);
        }
      }
      if (labelId && label) {
        const lblEl = document.getElementById(labelId);
        if (lblEl) lblEl.textContent = label;
      }
    });
  });
})();
