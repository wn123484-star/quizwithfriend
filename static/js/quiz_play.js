(function () {
  'use strict';

  const boot = window.DD_QUIZ_BOOT;
  if (!boot || !Array.isArray(boot.questions)) return;

  const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];
  const state = {
    index: Math.max(0, Math.min(Number(boot.current_index) || 0, Math.max(0, boot.questions.length - 1))),
    answers: Array.isArray(boot.answers) ? boot.answers.slice() : new Array(boot.questions.length).fill(null),
    autoAdvance: Boolean(boot.auto_advance),
    ttsQuestion: false,
    ttsOptions: false,
    ttsRate: 1.0,
    isSpeaking: false,
    isSubmitting: false,
    autoTimer: null
  };

  const dom = {
    progressLabel: document.getElementById('quizProgressLabel'),
    progressFill: document.getElementById('quizProgressFill'),
    headerAnswered: document.getElementById('quizHeaderAnswered'),
    answeredLabel: document.getElementById('quizAnsweredLabel'),
    syncBadge: document.getElementById('syncBadge'),
    syncText: document.getElementById('syncText'),
    questionStage: document.getElementById('questionStage'),
    questionText: document.getElementById('questionText'),
    optionList: document.getElementById('optionList'),
    dotNav: document.getElementById('dotNav'),
    btnToggleTtsQ: document.getElementById('btnToggleTtsQuestion'),
    iconTtsQ: document.getElementById('iconTtsQuestion'),
    btnToggleTtsO: document.getElementById('btnToggleTtsOptions'),
    iconTtsO: document.getElementById('iconTtsOptions'),
    ttsRateSelect: document.getElementById('ttsRateSelect'),
    btnToggleAuto: document.getElementById('btnToggleAutoAdvance'),
    iconAuto: document.getElementById('iconAutoAdvance'),
    btnSpeakNow: document.getElementById('btnSpeakQuestionNow'),
    iconSpeakNow: document.getElementById('iconSpeakQuestionNow'),
    btnCopyInvite: document.getElementById('btnCopyInvitePlay'),
    btnResetAttempt: document.getElementById('btnResetAttemptPlay')
  };

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function setSyncState(status, text) {
    if (!dom.syncText) return;
    dom.syncText.textContent = text;
    if (dom.syncBadge) {
      dom.syncBadge.classList.toggle('is-error', status === 'error');
    }
  }

  function stopSpeech() {
    if ('speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch {}
    }
    state.isSpeaking = false;
    if (dom.btnSpeakNow) dom.btnSpeakNow.classList.remove('speaking');
    if (dom.iconSpeakNow) dom.iconSpeakNow.className = 'bi bi-volume-up';
  }

  function speakText(text) {
    if (!('speechSynthesis' in window) || !text) return;
    stopSpeech();
    try {
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = 'vi-VN';
      utter.rate = state.ttsRate;
      utter.onstart = () => {
        state.isSpeaking = true;
        if (dom.btnSpeakNow) dom.btnSpeakNow.classList.add('speaking');
        if (dom.iconSpeakNow) dom.iconSpeakNow.className = 'bi bi-stop-fill';
      };
      utter.onend = () => stopSpeech();
      utter.onerror = () => stopSpeech();
      window.speechSynthesis.speak(utter);
    } catch {}
  }

  function speakCurrentQuestion(forceAll = false) {
    const q = boot.questions[state.index];
    if (!q) return;
    let speech = '';
    if (forceAll || state.ttsQuestion) {
      speech += `Câu ${state.index + 1}. ${q.question}. `;
    }
    if (forceAll || state.ttsOptions) {
      (q.options || []).forEach((opt, i) => {
        speech += `Phương án ${LETTERS[i]}. ${opt}. `;
      });
    }
    if (speech.trim()) speakText(speech.trim());
  }

  function updateToolbarUi() {
    if (dom.btnToggleTtsQ) dom.btnToggleTtsQ.classList.toggle('active', state.ttsQuestion);
    if (dom.iconTtsQ) dom.iconTtsQ.className = state.ttsQuestion ? 'bi bi-volume-up-fill' : 'bi bi-volume-mute';
    if (dom.btnToggleTtsO) dom.btnToggleTtsO.classList.toggle('active', state.ttsOptions);
    if (dom.iconTtsO) dom.iconTtsO.className = state.ttsOptions ? 'bi bi-volume-up-fill' : 'bi bi-volume-mute';
    if (dom.ttsRateSelect) dom.ttsRateSelect.style.display = (state.ttsQuestion || state.ttsOptions) ? 'inline-block' : 'none';
    if (dom.btnToggleAuto) dom.btnToggleAuto.classList.toggle('active', state.autoAdvance);
    if (dom.iconAuto) dom.iconAuto.className = state.autoAdvance ? 'bi bi-fast-forward-circle-fill' : 'bi bi-fast-forward-circle';
  }

  function countAnswered() {
    return state.answers.filter((a) => a !== null && a !== undefined).length;
  }

  function renderDots() {
    if (!dom.dotNav) return;
    dom.dotNav.innerHTML = boot.questions.map((_, i) => {
      const answered = state.answers[i] !== null && state.answers[i] !== undefined;
      const cls = ['dot-item'];
      if (answered) cls.push('answered');
      if (i === state.index) cls.push('current');
      return `<button type="button" class="${cls.join(' ')}" data-q-idx="${i}">${i + 1}</button>`;
    }).join('');
    dom.dotNav.querySelectorAll('[data-q-idx]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const idx = Number(btn.getAttribute('data-q-idx'));
        if (!Number.isNaN(idx)) goToQuestion(idx);
      });
    });
  }

  function renderQuestion() {
    const total = boot.questions.length;
    const q = boot.questions[state.index];
    if (!q) return;

    const answered = countAnswered();
    const pct = total ? Math.round(((state.index + 1) / total) * 100) : 0;

    if (dom.progressLabel) dom.progressLabel.textContent = `Câu ${state.index + 1} / ${total}`;
    if (dom.progressFill) dom.progressFill.style.width = `${pct}%`;
    if (dom.headerAnswered) dom.headerAnswered.textContent = `Đã trả lời ${answered} / ${total}`;
    if (dom.answeredLabel) dom.answeredLabel.textContent = `${answered} / ${total}`;

    if (dom.questionText) dom.questionText.textContent = q.question;

    const selectedIdx = state.answers[state.index];
    const opts = q.options || [];
    if (dom.optionList) {
      dom.optionList.classList.toggle('grid-2col', opts.length >= 4);
      dom.optionList.innerHTML = opts.map((optText, i) => `
        <button type="button" class="option-btn ${selectedIdx === i ? 'selected' : ''}" data-opt-idx="${i}">
          <span class="option-key">${LETTERS[i]}</span>
          <span class="flex-fill">${escapeHtml(optText)}</span>
          <span class="opt-speak-btn" data-speak-opt="${i}" title="Nghe phương án ${LETTERS[i]}"><i class="bi bi-volume-up"></i></span>
        </button>
      `).join('');

      dom.optionList.querySelectorAll('[data-opt-idx]').forEach((btn) => {
        btn.addEventListener('click', (ev) => {
          const speakTarget = ev.target.closest('[data-speak-opt]');
          if (speakTarget) {
            ev.stopPropagation();
            const oi = Number(speakTarget.getAttribute('data-speak-opt'));
            speakText(`Phương án ${LETTERS[oi]}. ${opts[oi]}`);
            return;
          }
          const oi = Number(btn.getAttribute('data-opt-idx'));
          selectOption(oi, btn);
        });
      });
    }

    const isLast = state.index === total - 1;
    document.querySelectorAll('.js-prev-q').forEach((b) => { b.disabled = state.index <= 0; });
    document.querySelectorAll('.js-next-label').forEach((el) => {
      el.textContent = isLast ? 'Hoàn tất' : 'Câu tiếp';
    });
    document.querySelectorAll('.js-next-icon').forEach((el) => {
      el.className = isLast ? 'bi bi-check2-circle js-next-icon' : 'bi bi-arrow-right js-next-icon';
    });

    renderDots();
    if (state.ttsQuestion || state.ttsOptions) {
      speakCurrentQuestion(false);
    }
  }

  async function persistAnswer(questionId, optionIndex) {
    setSyncState('saving', 'Đang lưu...');
    try {
      const res = await fetch(`/api/attempts/${encodeURIComponent(boot.attempt_uid)}/answer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          question_id: questionId,
          option_index: optionIndex,
          current_index: state.index,
          used_tts: state.ttsQuestion || state.ttsOptions,
          used_auto_advance: state.autoAdvance
        })
      });
      const data = await res.json();
      if (data.ok) {
        setSyncState('saved', 'Đã lưu');
      } else {
        setSyncState('error', 'Chưa lưu');
      }
    } catch {
      setSyncState('error', 'Mất kết nối');
    }
  }

  function selectOption(optIdx, btnEl) {
    if (state.autoTimer) {
      clearTimeout(state.autoTimer);
      state.autoTimer = null;
    }
    const q = boot.questions[state.index];
    if (!q) return;

    state.answers[state.index] = optIdx;
    persistAnswer(q.id, optIdx);

    if (dom.optionList) {
      dom.optionList.querySelectorAll('.option-btn').forEach((b, idx) => {
        b.classList.toggle('selected', idx === optIdx);
        b.classList.remove('auto-advancing');
      });
    }
    const answered = countAnswered();
    const total = boot.questions.length;
    if (dom.headerAnswered) dom.headerAnswered.textContent = `Đã trả lời ${answered} / ${total}`;
    if (dom.answeredLabel) dom.answeredLabel.textContent = `${answered} / ${total}`;
    renderDots();

    if (state.autoAdvance && state.index < total - 1) {
      if (btnEl) btnEl.classList.add('auto-advancing');
      state.autoTimer = setTimeout(() => {
        goToQuestion(state.index + 1);
      }, 350);
    }
  }

  function goToQuestion(nextIndex) {
    if (state.autoTimer) {
      clearTimeout(state.autoTimer);
      state.autoTimer = null;
    }
    stopSpeech();
    const total = boot.questions.length;
    state.index = Math.max(0, Math.min(nextIndex, total - 1));
    renderQuestion();
  }

  async function completeAttemptNow() {
    if (state.isSubmitting) return;
    const missingIdx = state.answers.findIndex((a) => a === null || a === undefined);
    if (missingIdx >= 0) {
      window.ddShowToast(`Bạn còn câu ${missingIdx + 1} chưa chọn phương án.`, 'bi-exclamation-circle');
      goToQuestion(missingIdx);
      return;
    }
    state.isSubmitting = true;
    setSyncState('saving', 'Đang hoàn tất...');
    try {
      const res = await fetch(`/api/attempts/${encodeURIComponent(boot.attempt_uid)}/complete`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' }
      });
      const data = await res.json();
      if (data.ok && data.result_url) {
        window.location.href = data.result_url;
        return;
      }
      window.ddShowToast(data.error || 'Chưa thể hoàn tất lượt này.', 'bi-exclamation-triangle');
      if (typeof data.missing_index === 'number') goToQuestion(data.missing_index);
    } catch {
      window.ddShowToast('Lỗi kết nối máy chủ, vui lòng thử lại.', 'bi-wifi-off');
    } finally {
      state.isSubmitting = false;
      setSyncState('saved', 'Đã lưu');
    }
  }

  document.querySelectorAll('.js-prev-q').forEach((btn) => {
    btn.addEventListener('click', () => goToQuestion(state.index - 1));
  });

  document.querySelectorAll('.js-next-q').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (state.index === boot.questions.length - 1) completeAttemptNow();
      else goToQuestion(state.index + 1);
    });
  });

  if (dom.btnToggleTtsQ) {
    dom.btnToggleTtsQ.addEventListener('click', () => {
      state.ttsQuestion = !state.ttsQuestion;
      updateToolbarUi();
      if (state.ttsQuestion) speakCurrentQuestion(false);
      else stopSpeech();
    });
  }

  if (dom.btnToggleTtsO) {
    dom.btnToggleTtsO.addEventListener('click', () => {
      state.ttsOptions = !state.ttsOptions;
      updateToolbarUi();
      if (state.ttsOptions) speakCurrentQuestion(false);
      else stopSpeech();
    });
  }

  if (dom.ttsRateSelect) {
    dom.ttsRateSelect.addEventListener('change', () => {
      state.ttsRate = Number(dom.ttsRateSelect.value) || 1.0;
    });
  }

  if (dom.btnToggleAuto) {
    dom.btnToggleAuto.addEventListener('click', () => {
      state.autoAdvance = !state.autoAdvance;
      updateToolbarUi();
      window.ddShowToast(state.autoAdvance ? 'Đã bật tự động chuyển câu.' : 'Đã tắt tự động chuyển câu.');
    });
  }

  if (dom.btnSpeakNow) {
    dom.btnSpeakNow.addEventListener('click', () => {
      if (state.isSpeaking) stopSpeech();
      else speakCurrentQuestion(true);
    });
  }

  if (dom.btnCopyInvite) {
    dom.btnCopyInvite.addEventListener('click', async () => {
      const text = `Cùng trả lời bộ câu hỏi Tần Số · Mã ${boot.seed_code}\n${boot.invite_url}`;
      try {
        await navigator.clipboard.writeText(text);
        window.ddShowToast('Đã sao chép liên kết mời.');
      } catch {
        prompt('Sao chép liên kết mời:', boot.invite_url);
      }
    });
  }

  if (dom.btnResetAttempt) {
    dom.btnResetAttempt.addEventListener('click', async () => {
      if (!confirm('Xóa toàn bộ phương án đã chọn của lượt này để làm lại từ đầu?')) return;
      try {
        const res = await fetch(`/api/attempts/${encodeURIComponent(boot.attempt_uid)}/reset`, { method: 'POST' });
        const data = await res.json();
        if (data.ok) {
          state.answers = new Array(boot.questions.length).fill(null);
          goToQuestion(0);
          setSyncState('saved', 'Đã lưu');
          window.ddShowToast('Đã đặt lại lượt làm bài.');
        }
      } catch {}
    });
  }

  document.addEventListener('keydown', (ev) => {
    const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toLowerCase() : '';
    if (tag === 'input' || tag === 'textarea' || tag === 'select') return;

    const k = ev.key.toLowerCase();
    const optsLen = (boot.questions[state.index] && boot.questions[state.index].options)
      ? boot.questions[state.index].options.length
      : 0;

    if (['a', 'b', 'c', 'd', 'e', 'f'].includes(k)) {
      const idx = k.charCodeAt(0) - 97;
      if (idx < optsLen) selectOption(idx, dom.optionList?.querySelector(`[data-opt-idx="${idx}"]`));
    } else if (['1', '2', '3', '4', '5', '6'].includes(k)) {
      const idx = Number(k) - 1;
      if (idx < optsLen) selectOption(idx, dom.optionList?.querySelector(`[data-opt-idx="${idx}"]`));
    } else if (ev.key === 'ArrowLeft') {
      ev.preventDefault();
      goToQuestion(state.index - 1);
    } else if (ev.key === 'ArrowRight' || ev.key === 'Enter') {
      ev.preventDefault();
      if (state.index === boot.questions.length - 1) completeAttemptNow();
      else goToQuestion(state.index + 1);
    } else if (ev.code === 'Space') {
      ev.preventDefault();
      if (state.isSpeaking) stopSpeech();
      else speakCurrentQuestion(true);
    } else if (k === 'r' && dom.btnToggleTtsQ) {
      dom.btnToggleTtsQ.click();
    } else if (k === 'o' && dom.btnToggleTtsO) {
      dom.btnToggleTtsO.click();
    } else if (k === 'g' && dom.btnToggleAuto) {
      dom.btnToggleAuto.click();
    }
  });

  updateToolbarUi();
  setSyncState('saved', 'Đã lưu');
  renderQuestion();
})();
