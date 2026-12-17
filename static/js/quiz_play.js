(function () {
  'use strict';

  const boot = window.DD_QUIZ_BOOT;
  if (!boot) return;

  const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];
  const AUTO_ADVANCE_MS = 350;
  const PENDING_QUEUE_KEY = `dd_pending_answers_${boot.attempt_uid}`;

  const state = {
    questions: boot.questions || [],
    answers: (boot.answers || []).slice(),
    currentIndex: Math.min(Math.max(0, Number(boot.current_index) || 0), Math.max(0, (boot.questions || []).length - 1)),
    autoAdvance: Boolean(boot.auto_advance),
    ttsQuestion: false,
    ttsOptions: false,
    ttsRate: 1
  };

  const tts = { token: 0, audio: null, isSpeaking: false, googleBlocked: false };
  let autoNextTimer = null;

  const dom = {
    progressLabel: document.getElementById('quizProgressLabel'),
    headerAnswered: document.getElementById('quizHeaderAnswered'),
    answeredLabel: document.getElementById('quizAnsweredLabel'),
    progressFill: document.getElementById('quizProgressFill'),
    syncText: document.getElementById('syncText'),
    questionStage: document.getElementById('questionStage'),
    questionText: document.getElementById('questionText'),
    optionList: document.getElementById('optionList'),
    dotNav: document.getElementById('dotNav'),
    prevBtns: document.querySelectorAll('.js-prev-q'),
    nextBtns: document.querySelectorAll('.js-next-q'),
    btnToggleTtsQuestion: document.getElementById('btnToggleTtsQuestion'),
    iconTtsQuestion: document.getElementById('iconTtsQuestion'),
    btnToggleTtsOptions: document.getElementById('btnToggleTtsOptions'),
    iconTtsOptions: document.getElementById('iconTtsOptions'),
    ttsRateSelect: document.getElementById('ttsRateSelect'),
    btnToggleAutoAdvance: document.getElementById('btnToggleAutoAdvance'),
    iconAutoAdvance: document.getElementById('iconAutoAdvance'),
    btnSpeakQuestionNow: document.getElementById('btnSpeakQuestionNow'),
    iconSpeakQuestionNow: document.getElementById('iconSpeakQuestionNow'),
    btnCopyInvite: document.getElementById('btnCopyInvitePlay'),
    btnReset: document.getElementById('btnResetAttemptPlay')
  };

  function escapeHtml(str) {
    return String(str ?? '')
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;')
      .replaceAll("'", '&#39;');
  }

  function setSyncLabel(text) {
    if (dom.syncText) dom.syncText.textContent = text;
  }

  function enqueueOfflineAnswer(payload) {
    try {
      const list = JSON.parse(localStorage.getItem(PENDING_QUEUE_KEY) || '[]');
      const filtered = list.filter((item) => item.question_id !== payload.question_id);
      filtered.push(payload);
      localStorage.setItem(PENDING_QUEUE_KEY, JSON.stringify(filtered));
    } catch {}
  }

  async function flushOfflineQueue() {
    let list = [];
    try {
      list = JSON.parse(localStorage.getItem(PENDING_QUEUE_KEY) || '[]');
    } catch { return; }
    if (!list.length) return;
    const remain = [];
    for (const item of list) {
      try {
        const res = await fetch(`/api/attempts/${boot.attempt_uid}/answer`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(item)
        });
        if (!res.ok) remain.push(item);
      } catch {
        remain.push(item);
      }
    }
    try {
      if (remain.length) localStorage.setItem(PENDING_QUEUE_KEY, JSON.stringify(remain));
      else localStorage.removeItem(PENDING_QUEUE_KEY);
    } catch {}
    if (!remain.length) setSyncLabel('Đã lưu trên máy chủ');
  }

  async function persistAnswer(questionId, optionIndex, currentIndex) {
    const payload = {
      question_id: questionId,
      option_index: optionIndex,
      current_index: currentIndex,
      used_tts: state.ttsQuestion || state.ttsOptions,
      used_auto_advance: state.autoAdvance
    };
    setSyncLabel('Đang lưu...');
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/answer`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!res.ok) throw new Error('save_failed');
      setSyncLabel('Đã lưu trên máy chủ');
      flushOfflineQueue();
    } catch {
      enqueueOfflineAnswer(payload);
      setSyncLabel('Lưu tạm cục bộ (sẽ đồng bộ lại)');
    }
  }

  function setSpeakingIndicator(active) {
    tts.isSpeaking = active;
    if (dom.btnSpeakQuestionNow) dom.btnSpeakQuestionNow.classList.toggle('speaking', active);
    if (dom.iconSpeakQuestionNow) dom.iconSpeakQuestionNow.className = active ? 'bi bi-stop-fill' : 'bi bi-volume-up';
  }

  function stopSpeech() {
    tts.token++;
    if (tts.audio) {
      try { tts.audio.pause(); tts.audio.removeAttribute('src'); tts.audio.load(); } catch {}
      tts.audio = null;
    }
    if ('speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch {}
    }
    setSpeakingIndicator(false);
  }

  function playGoogleTts(text, rate, token) {
    return new Promise((resolve, reject) => {
      if (token !== tts.token) return resolve();
      const url = `https://translate.google.com/translate_tts?ie=UTF-8&tl=vi&client=tw-ob&q=${encodeURIComponent(text.slice(0, 180))}`;
      const audio = new Audio();
      tts.audio = audio;
      let doneFlag = false;
      const done = (err) => {
        if (doneFlag) return;
        doneFlag = true;
        clearTimeout(tm);
        if (tts.audio === audio) tts.audio = null;
        if (err) reject(err); else resolve();
      };
      const tm = setTimeout(() => done(new Error('timeout')), 3800);
      audio.onended = () => done(null);
      audio.onerror = () => done(new Error('err'));
      audio.src = url;
      audio.playbackRate = rate;
      const p = audio.play();
      if (p && p.catch) p.catch((e) => done(e));
    });
  }

  function playWebSpeech(text, rate, token) {
    return new Promise((resolve, reject) => {
      if (token !== tts.token) return resolve();
      if (!('speechSynthesis' in window)) return reject(new Error('unsupported'));
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = 'vi-VN';
      utter.rate = rate;
      utter.onend = () => resolve();
      utter.onerror = () => resolve();
      window.speechSynthesis.speak(utter);
    });
  }

  async function speakTexts(list) {
    stopSpeech();
    const token = tts.token;
    if (!list.length) return;
    setSpeakingIndicator(true);
    for (const chunk of list) {
      if (token !== tts.token) break;
      let played = false;
      if (navigator.onLine && !tts.googleBlocked) {
        try { await playGoogleTts(chunk, state.ttsRate, token); played = true; }
        catch { tts.googleBlocked = true; }
      }
      if (!played && token === tts.token) {
        try { await playWebSpeech(chunk, state.ttsRate, token); } catch { break; }
      }
    }
    if (token === tts.token) setSpeakingIndicator(false);
  }

  function speakCurrentBySettings() {
    const q = state.questions[state.currentIndex];
    if (!q) return;
    const queue = [];
    if (state.ttsQuestion) queue.push(q.question);
    if (state.ttsOptions) {
      q.options.forEach((opt, i) => queue.push(`Phương án ${LETTERS[i] || (i + 1)}. ${opt}`));
    }
    if (queue.length) speakTexts(queue);
    else stopSpeech();
  }

  function updateToolbarUi() {
    dom.btnToggleTtsQuestion.classList.toggle('active', state.ttsQuestion);
    dom.iconTtsQuestion.className = state.ttsQuestion ? 'bi bi-volume-up-fill' : 'bi bi-volume-mute';
    dom.btnToggleTtsOptions.classList.toggle('active', state.ttsOptions);
    dom.iconTtsOptions.className = state.ttsOptions ? 'bi bi-volume-up-fill' : 'bi bi-volume-mute';
    dom.ttsRateSelect.style.display = (state.ttsQuestion || state.ttsOptions) ? 'inline-block' : 'none';
    dom.btnToggleAutoAdvance.classList.toggle('active', state.autoAdvance);
    dom.iconAutoAdvance.className = state.autoAdvance ? 'bi bi-fast-forward-circle-fill' : 'bi bi-fast-forward-circle';
  }

  function goToQuestion(newIdx) {
    clearTimeout(autoNextTimer);
    stopSpeech();
    state.currentIndex = newIdx;
    renderQuestion(true, true);
  }

  function selectOptionAt(optIdx) {
    const total = state.questions.length;
    const idx = state.currentIndex;
    const q = state.questions[idx];
    if (!q || optIdx < 0 || optIdx >= q.options.length) return;
    clearTimeout(autoNextTimer);
    stopSpeech();
    state.answers[idx] = optIdx;
    const willAutoNext = state.autoAdvance && idx < total - 1;
    renderQuestion(false, false, willAutoNext ? optIdx : -1);
    persistAnswer(q.id, optIdx, willAutoNext ? idx + 1 : idx);
    if (willAutoNext) {
      autoNextTimer = setTimeout(() => {
        if (state.currentIndex === idx) goToQuestion(idx + 1);
      }, AUTO_ADVANCE_MS);
    }
  }

  function renderQuestion(triggerSpeech = false, animateStage = false, autoOptIdx = -1) {
    const total = state.questions.length;
    const idx = state.currentIndex;
    const q = state.questions[idx];
    if (!q) return;

    if (animateStage && dom.questionStage) {
      dom.questionStage.classList.remove('question-stage');
      void dom.questionStage.offsetWidth;
      dom.questionStage.classList.add('question-stage');
    }

    const answeredCount = state.answers.filter((a) => a !== null && a !== undefined).length;
    dom.progressLabel.textContent = `Câu ${idx + 1} / ${total}`;
    dom.headerAnswered.textContent = `Đã trả lời ${answeredCount} / ${total}`;
    dom.answeredLabel.textContent = `${answeredCount} / ${total}`;
    dom.progressFill.style.width = `${((idx + 1) / total) * 100}%`;
    dom.questionText.textContent = q.question;

    dom.optionList.classList.toggle('grid-2col', q.options.length >= 4);
    dom.optionList.innerHTML = '';
    q.options.forEach((optText, optIdx) => {
      const isSelected = state.answers[idx] === optIdx;
      const letter = LETTERS[optIdx] || (optIdx + 1);
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'option-btn' + (isSelected ? ' selected' : '') + (autoOptIdx === optIdx ? ' auto-advancing' : '');
      btn.innerHTML = `<span class="option-key">${isSelected ? '<i class="bi bi-check-lg"></i>' : letter}</span><span class="flex-grow-1">${escapeHtml(optText)}</span><span class="opt-speak-btn" role="button" tabindex="0" title="Nghe đọc phương án ${letter}"><i class="bi bi-volume-up"></i></span>`;
      const sp = btn.querySelector('.opt-speak-btn');
      sp.addEventListener('click', (ev) => { ev.stopPropagation(); speakTexts([`Phương án ${letter}. ${optText}`]); });
      btn.addEventListener('click', () => selectOptionAt(optIdx));
      dom.optionList.appendChild(btn);
    });

    dom.dotNav.innerHTML = '';
    state.questions.forEach((_, dotIdx) => {
      const dot = document.createElement('button');
      dot.type = 'button';
      dot.className = 'dot-item';
      if (dotIdx === idx) dot.classList.add('current');
      else if (state.answers[dotIdx] !== null && state.answers[dotIdx] !== undefined) dot.classList.add('answered');
      dot.textContent = dotIdx + 1;
      dot.addEventListener('click', () => goToQuestion(dotIdx));
      dom.dotNav.appendChild(dot);
    });

    dom.prevBtns.forEach((b) => { b.disabled = idx === 0; });
    const isLast = idx === total - 1;
    dom.nextBtns.forEach((b) => {
      const lbl = b.querySelector('.js-next-label');
      const ico = b.querySelector('.js-next-icon');
      if (lbl) lbl.textContent = isLast ? 'Hoàn tất & Xem kết quả' : 'Câu tiếp';
      if (ico) ico.className = isLast ? 'bi bi-check2-all js-next-icon' : 'bi bi-arrow-right js-next-icon';
    });

    if (triggerSpeech) speakCurrentBySettings();
  }

  async function finishQuiz() {
    clearTimeout(autoNextTimer);
    stopSpeech();
    await flushOfflineQueue();
    const missingIdx = state.answers.findIndex((a) => a === null || a === undefined);
    if (missingIdx !== -1) {
      goToQuestion(missingIdx);
      window.ddShowToast(`Bạn còn câu ${missingIdx + 1} chưa chọn phương án.`, 'bi-exclamation-circle');
      return;
    }
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/complete`, { method: 'POST' });
      const data = await res.json();
      if (!data.ok) {
        if (typeof data.missing_index === 'number') goToQuestion(data.missing_index);
        window.ddShowToast(data.error || 'Chưa thể hoàn tất lượt trả lời.', 'bi-exclamation-triangle');
        return;
      }
      window.location.href = data.result_url;
    } catch {
      window.ddShowToast('Kết nối máy chủ gián đoạn, vui lòng bấm hoàn tất lại.', 'bi-wifi-off');
    }
  }

  dom.prevBtns.forEach((b) => b.addEventListener('click', () => { if (state.currentIndex > 0) goToQuestion(state.currentIndex - 1); }));
  dom.nextBtns.forEach((b) => b.addEventListener('click', () => {
    if (state.currentIndex < state.questions.length - 1) goToQuestion(state.currentIndex + 1);
    else finishQuiz();
  }));

  dom.btnToggleTtsQuestion.addEventListener('click', () => {
    state.ttsQuestion = !state.ttsQuestion;
    updateToolbarUi();
    if (state.ttsQuestion) speakCurrentBySettings();
    else if (!state.ttsOptions) stopSpeech();
  });

  dom.btnToggleTtsOptions.addEventListener('click', () => {
    state.ttsOptions = !state.ttsOptions;
    updateToolbarUi();
    if (state.ttsOptions) speakCurrentBySettings();
    else if (!state.ttsQuestion) stopSpeech();
  });

  dom.ttsRateSelect.addEventListener('change', () => {
    state.ttsRate = parseFloat(dom.ttsRateSelect.value) || 1;
    if (state.ttsQuestion || state.ttsOptions) speakCurrentBySettings();
  });

  dom.btnToggleAutoAdvance.addEventListener('click', () => {
    state.autoAdvance = !state.autoAdvance;
    if (!state.autoAdvance) clearTimeout(autoNextTimer);
    updateToolbarUi();
    window.ddShowToast(state.autoAdvance ? 'Đã bật tự động chuyển câu.' : 'Đã tắt tự động chuyển câu.', 'bi-fast-forward-circle');
  });

  dom.btnSpeakQuestionNow.addEventListener('click', () => {
    if (tts.isSpeaking) { stopSpeech(); return; }
    const q = state.questions[state.currentIndex];
    if (q) speakTexts([q.question]);
  });

  dom.btnCopyInvite.addEventListener('click', async () => {
    const inviteText = `Cùng trả lời bộ câu hỏi Đồng Điệu (Mã ${boot.seed_code}) với mình nhé!
${boot.invite_url}`;
    try {
      await navigator.clipboard.writeText(inviteText);
      window.ddShowToast('Đã sao chép lời mời kèm liên kết để gửi bạn bè.');
    } catch {
      prompt('Sao chép liên kết mời:', boot.invite_url);
    }
  });

  dom.btnReset.addEventListener('click', async () => {
    if (!confirm('Xóa các lựa chọn trong lượt này và làm lại từ câu 1?')) return;
    try {
      const res = await fetch(`/api/attempts/${boot.attempt_uid}/reset`, { method: 'POST' });
      const data = await res.json();
      if (data.ok) {
        state.answers = new Array(state.questions.length).fill(null);
        state.currentIndex = 0;
        localStorage.removeItem(PENDING_QUEUE_KEY);
        renderQuestion(false, true);
        window.ddShowToast('Đã đặt lại lượt trả lời về câu đầu tiên.');
      }
    } catch {}
  });

  document.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const tag = document.activeElement ? document.activeElement.tagName : '';
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
    const q = state.questions[state.currentIndex];
    if (!q) return;
    const lower = e.key.toLowerCase();
    if (e.key === 'ArrowRight') { e.preventDefault(); if (state.currentIndex < state.questions.length - 1) goToQuestion(state.currentIndex + 1); return; }
    if (e.key === 'ArrowLeft' || e.key === 'Backspace') { e.preventDefault(); if (state.currentIndex > 0) goToQuestion(state.currentIndex - 1); return; }
    if (e.key === 'Enter') { e.preventDefault(); if (state.currentIndex < state.questions.length - 1) goToQuestion(state.currentIndex + 1); else finishQuiz(); return; }
    if (e.code === 'Space' || e.key === ' ') { e.preventDefault(); dom.btnSpeakQuestionNow.click(); return; }
    if (e.key === 'Escape') { e.preventDefault(); stopSpeech(); return; }
    if (lower === 'r') { e.preventDefault(); dom.btnToggleTtsQuestion.click(); return; }
    if (lower === 'o') { e.preventDefault(); dom.btnToggleTtsOptions.click(); return; }
    if (lower === 'g') { e.preventDefault(); dom.btnToggleAutoAdvance.click(); return; }
    const num = parseInt(e.key, 10);
    if (num >= 1 && num <= q.options.length) { e.preventDefault(); selectOptionAt(num - 1); return; }
    const lIdx = LETTERS.indexOf(e.key.toUpperCase());
    if (lIdx >= 0 && lIdx < q.options.length) { e.preventDefault(); selectOptionAt(lIdx); }
  });

  window.addEventListener('online', flushOfflineQueue);
  updateToolbarUi();
  renderQuestion(false, false);
  flushOfflineQueue();
})();
