(() => {

  function $(selector) {
    return document.querySelector(selector);
  }

  const isAuthPage = Boolean($('#login-form') || $('#register-form'));

  function getCsrfToken() {
    const el = $('[name=csrfmiddlewaretoken]');
    return el ? el.value : '';
  }

  async function apiRequest(url, options = {}) {
    const config = { credentials: 'same-origin', ...options };
    config.headers = { ...(options.headers || {}), 'X-CSRFToken': getCsrfToken() };

    if (config.body && typeof config.body !== 'string') {
      config.body = JSON.stringify(config.body);
      config.headers['Content-Type'] = 'application/json';
    }

    const res = await fetch(url, config);
    const contentType = res.headers.get('content-type') || '';
    const data = contentType.includes('application/json') ? await res.json() : {};

    if (!res.ok) {
      // Only an expired/missing session should bounce to the login page. A 403 for a
      // failed CSRF check (or any other reason) must show its real message instead.
      const sessionExpired = res.status === 401
        || (res.status === 403 && /credentials were not provided/i.test(data.detail || ''));
      if (sessionExpired && !isAuthPage) window.location.href = '/login/';
      const flattenErrors = value => {
        if (Array.isArray(value)) return value.map(flattenErrors).join(' ');
        if (value && typeof value === 'object') return Object.values(value).map(flattenErrors).join(' ');
        return String(value ?? '');
      };
      const msg = data.detail || flattenErrors(data) || 'Something went wrong.';
      throw new Error(msg);
    }
    return data;
  }

  function showMessage(el, msg, success = false) {
    if (!el) return;
    el.textContent = msg;
    el.style.color = success ? '#18956b' : '#d45d6c';
  }

  function toast(msg) {
    const box = document.createElement('div');
    box.className = 'toast';
    box.textContent = msg;
    document.body.appendChild(box);
    setTimeout(() => box.remove(), 2500);
  }

  function getFormData(form) {
    return Object.fromEntries(new FormData(form).entries());
  }

  // Disables the submit button while a request is running so a double click
  // cannot create the same record twice.
  async function withSubmitLock(form, task) {
    const button = form.querySelector('[type=submit]');
    if (button) button.disabled = true;
    try {
      await task();
    } finally {
      if (button) button.disabled = false;
    }
  }

  // Wires every button matching `selector` to confirm, DELETE `${endpoint}${id}/`, then reload.
  function bindDelete(selector, endpoint, confirmText, doneText) {
    document.querySelectorAll(selector).forEach(function(btn) {
      btn.addEventListener('click', async function() {
        if (!confirm(confirmText)) return;
        try {
          await apiRequest(endpoint + btn.dataset.id + '/', { method: 'DELETE' });
          toast(doneText);
          window.location.reload();
        } catch (err) {
          toast(err.message);
        }
      });
    });
  }


  // ---- Login ----

  const loginForm = $('#login-form');
  if (loginForm) {
    loginForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      await withSubmitLock(loginForm, async function() {
        try {
          await apiRequest('/api/login/', { method: 'POST', body: getFormData(loginForm) });
          window.location.href = '/';
        } catch (err) {
          showMessage(msgEl, err.message);
        }
      });
    });
  }


  // ---- Register ----

  const registerForm = $('#register-form');
  if (registerForm) {
    registerForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      await withSubmitLock(registerForm, async function() {
        try {
          await apiRequest('/api/register/', { method: 'POST', body: getFormData(registerForm) });
          showMessage(msgEl, 'Account created. Taking you to sign in…', true);
          registerForm.reset();
          setTimeout(function() { window.location.href = '/login/'; }, 1200);
        } catch (err) {
          showMessage(msgEl, err.message);
        }
      });
    });
  }


  // ---- Logout ----

  const logoutBtn = $('#logout-btn');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async function() {
      try {
        await apiRequest('/api/logout/', { method: 'POST' });
        window.location.href = '/login/';
      } catch (err) {
        toast(err.message);
      }
    });
  }


  // ---- Application modal (Add / Edit) ----

  const modal = $('#modal');
  const appForm = $('#application-form');

  function closeModal() {
    if (modal) modal.classList.add('hidden');
  }

  function openAddModal() {
    appForm.reset();
    appForm.elements.id.value = '';
    $('#modal-title').textContent = 'Add application';
    const now = new Date();
    const localDate = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')].join('-');
    appForm.elements.application_date.value = localDate;
    $('#application-message').textContent = '';
    modal.classList.remove('hidden');
  }

  function openEditModal(btn) {
    appForm.reset();
    const d = btn.dataset;
    appForm.elements.id.value = d.id;
    appForm.elements.company_name.value = d.company;
    appForm.elements.job_role.value = d.role;
    appForm.elements.application_type.value = d.type;
    appForm.elements.platform.value = d.platform;
    appForm.elements.application_date.value = d.date;
    appForm.elements.status.value = d.status;
    appForm.elements.job_url.value = d.url;
    appForm.elements.location.value = d.location;
    appForm.elements.salary_stipend.value = d.salary;
    appForm.elements.deadline.value = d.deadline;
    appForm.elements.notes.value = d.notes;
    $('#modal-title').textContent = 'Edit application';
    $('#application-message').textContent = '';
    modal.classList.remove('hidden');
  }

  if ($('#close-modal')) $('#close-modal').addEventListener('click', closeModal);
  if ($('#cancel-form')) $('#cancel-form').addEventListener('click', closeModal);
  if (modal) {
    modal.addEventListener('click', function(e) {
      if (e.target === modal) closeModal();
    });
  }

  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      closeModal();
      closeSmallModal();
    }
  });

  // Add button in topbar
  const addAppBtn = $('#add-application-btn');
  if (addAppBtn) {
    addAppBtn.addEventListener('click', openAddModal);
  }

  // Edit buttons in table
  document.querySelectorAll('.edit-btn').forEach(function(btn) {
    btn.addEventListener('click', function() { openEditModal(btn); });
  });

  // Delete buttons in table
  bindDelete('.delete-btn', '/api/applications/',
    'Delete this application and its related interviews and follow-ups?', 'Application deleted');

  // Save application form
  if (appForm) {
    appForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const data = getFormData(appForm);
      const id = data.id;
      delete data.id;
      if (data.deadline === '') data.deadline = null;

      const url = id ? '/api/applications/' + id + '/' : '/api/applications/';
      const method = id ? 'PATCH' : 'POST';

      await withSubmitLock(appForm, async function() {
        try {
          await apiRequest(url, { method, body: data });
          closeModal();
          toast(id ? 'Application updated' : 'Application saved');
          window.location.reload();
        } catch (err) {
          showMessage($('#application-message'), err.message);
        }
      });
    });
  }

  // Open modal from sidebar #new link
  if (window.location.hash === '#new' && addAppBtn) {
    openAddModal();
    history.replaceState(null, '', window.location.pathname);
  }

  window.addEventListener('hashchange', function() {
    if (window.location.hash === '#new' && addAppBtn) {
      openAddModal();
      history.replaceState(null, '', window.location.pathname);
    }
  });


  // ---- Interview modal ----

  const smallModal = $('#small-modal');
  const smallForm = $('#small-form');

  function closeSmallModal() {
    if (smallModal) smallModal.classList.add('hidden');
  }

  if ($('#close-small-modal')) $('#close-small-modal').addEventListener('click', closeSmallModal);
  if (smallModal) {
    smallModal.addEventListener('click', function(e) {
      if (e.target === smallModal) closeSmallModal();
    });
  }

  function addField(labelText, control) {
    const label = document.createElement('label');
    label.append(document.createTextNode(labelText));
    label.append(control);
    return label;
  }

  function addInput(name, type, value = '', required = false) {
    const input = document.createElement('input');
    input.name = name;
    input.type = type;
    input.value = value ?? '';
    input.required = required;
    return input;
  }

  function addTextarea(name, value = '') {
    const textarea = document.createElement('textarea');
    textarea.name = name;
    textarea.rows = 3;
    textarea.value = value ?? '';
    return textarea;
  }

  function addSelect(name, values, selected) {
    const select = document.createElement('select');
    select.name = name;
    select.required = name === 'application';
    values.forEach((value, index) => {
      const option = document.createElement('option');
      if (typeof value === 'object') {
        option.value = value.id;
        option.textContent = value.label;
      } else {
        option.value = value;
        option.textContent = value;
      }
      option.selected = String(option.value) === String(selected)
        || ((selected === '' || selected == null) && index === 0);
      select.append(option);
    });
    return select;
  }

  function addWide(element) {
    element.classList.add('wide');
    return element;
  }

  function addSmallFormActions() {
    const actions = document.createElement('div');
    actions.className = 'form-actions wide';
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.className = 'secondary-btn';
    cancel.textContent = 'Cancel';
    cancel.addEventListener('click', closeSmallModal);
    const save = document.createElement('button');
    save.type = 'submit';
    save.className = 'primary-btn';
    save.textContent = 'Save';
    actions.append(cancel, save);
    return actions;
  }

  function buildSmallFormMessage() {
    const message = document.createElement('p');
    message.className = 'form-message wide';
    message.id = 'small-message';
    message.setAttribute('role', 'alert');
    return message;
  }

  function buildApplicationSelect(selectedId) {
    return addSelect('application', window.APPLICATIONS || [], selectedId);
  }

  async function submitSmallForm(endpoint, successMessage, extraData = null) {
    const data = getFormData(smallForm);
    const id = data.id;
    delete data.id;
    if (data.interview_time === '') data.interview_time = null;
    if (extraData) Object.assign(data, extraData());
    await withSubmitLock(smallForm, async function() {
      try {
        await apiRequest(id ? `${endpoint}${id}/` : endpoint, {
          method: id ? 'PATCH' : 'POST',
          body: data,
        });
        closeSmallModal();
        toast(successMessage);
        window.location.reload();
      } catch (err) {
        showMessage($('#small-message'), err.message);
      }
    });
  }

  // Interviews and follow-ups belong to an application, so one must exist first.
  function hasApplications() {
    if ((window.APPLICATIONS || []).length) return true;
    toast('Add an application first.');
    return false;
  }

  function prepareSmallForm(title) {
    $('#small-modal-title').textContent = title;
    smallForm.replaceChildren();
    const hiddenId = addInput('id', 'hidden');
    smallForm.append(hiddenId);
  }

  function openInterviewModal(btn) {
    if (!btn && !hasApplications()) return;
    const d = btn ? btn.dataset : {};
    prepareSmallForm(btn ? 'Edit interview' : 'Add interview');
    smallForm.append(
      addField('Application', buildApplicationSelect(d.application || '')),
      addField('Round name', addInput('round_name', 'text', d.round || '', true)),
      addField('Date', addInput('interview_date', 'date', d.date || '', true)),
      addField('Time', addInput('interview_time', 'time', d.time || '')),
      addField('Mode', addSelect('mode', ['Online', 'Offline'], d.mode || 'Online')),
      addField('Meeting link / location', addInput('meeting_location', 'text', d.location || '')),
      addWide(addField('Notes', addTextarea('notes', d.notes || ''))),
      addSmallFormActions(),
      buildSmallFormMessage()
    );
    smallForm.elements.id.value = d.id || '';
    smallModal.classList.remove('hidden');
    smallForm.onsubmit = event => {
      event.preventDefault();
      submitSmallForm('/api/interviews/', 'Interview saved');
    };
  }

  const addInterviewBtn = $('#add-interview-btn');
  if (addInterviewBtn) {
    addInterviewBtn.addEventListener('click', function() { openInterviewModal(null); });
  }

  document.querySelectorAll('.edit-interview-btn').forEach(function(btn) {
    btn.addEventListener('click', function() { openInterviewModal(btn); });
  });

  bindDelete('.delete-interview-btn', '/api/interviews/', 'Delete this interview?', 'Interview deleted');


  // ---- Follow-up modal ----

  function openFollowupModal(btn) {
    if (!btn && !hasApplications()) return;
    const d = btn ? btn.dataset : {};
    prepareSmallForm(btn ? 'Edit follow-up' : 'Add follow-up');
    const completedLabel = document.createElement('label');
    completedLabel.className = 'wide';
    const completed = document.createElement('input');
    completed.type = 'checkbox';
    completed.name = 'is_completed';
    completed.style.width = 'auto';
    completed.checked = d.completed === 'true';
    completedLabel.append(completed, document.createTextNode(' Completed?'));

    smallForm.append(
      addField('Application', buildApplicationSelect(d.application || '')),
      addField('Follow-up date', addInput('followup_date', 'date', d.date || '', true)),
      addWide(addField('Notes', addTextarea('notes', d.notes || ''))),
      completedLabel,
      addSmallFormActions(),
      buildSmallFormMessage()
    );
    smallForm.elements.id.value = d.id || '';
    smallModal.classList.remove('hidden');
    smallForm.onsubmit = event => {
      event.preventDefault();
      submitSmallForm('/api/followups/', 'Follow-up saved', () => ({
        is_completed: smallForm.elements.is_completed.checked,
      }));
    };
  }

  const addFollowupBtn = $('#add-followup-btn');
  if (addFollowupBtn) {
    addFollowupBtn.addEventListener('click', function() { openFollowupModal(null); });
  }

  document.querySelectorAll('.edit-followup-btn').forEach(function(btn) {
    btn.addEventListener('click', function() { openFollowupModal(btn); });
  });

  bindDelete('.delete-followup-btn', '/api/followups/', 'Delete this follow-up?', 'Follow-up deleted');

  // Toggle followup complete/pending
  document.querySelectorAll('.toggle-followup-btn').forEach(function(btn) {
    btn.addEventListener('click', async function() {
      try {
        await apiRequest('/api/followups/' + btn.dataset.id + '/', {
          method: 'PATCH',
          body: { is_completed: btn.dataset.complete === 'true' },
        });
        window.location.reload();
      } catch (err) {
        toast(err.message);
      }
    });
  });


  // ---- Interview-day popup ----
  // When an interview's time is reached (or its date arrives, if no time is set), show a popup.
  // Runs on every logged-in page; uses the existing /api/interviews/ endpoint.

  if (!isAuthPage) {
    const DISMISS_KEY = 'applytrack_dismissed_interviews';
    // Minutes BEFORE the interview time at which the popup appears. 0 = exactly at the time.
    // Example: set to 10 to get the popup 10 minutes early.
    const REMIND_BEFORE_MIN = 10;
    let interviewCache = null;

    function localToday() {
      const now = new Date();
      return [now.getFullYear(), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')].join('-');
    }

    function readDismissed() {
      try {
        const raw = JSON.parse(localStorage.getItem(DISMISS_KEY) || '{}');
        return raw && typeof raw === 'object' ? raw : {};
      } catch (err) {
        return {};
      }
    }

    // Key includes the details that matter, so editing the time/date/round/mode/location
    // of an interview makes the popup show again for it.
    function dismissKey(iv) {
      return [iv.id, iv.interview_date, iv.interview_time || '', iv.round_name || '', iv.mode || '', iv.meeting_location || ''].join('|');
    }

    function saveDismissed(items, today) {
      try {
        const store = readDismissed();
        items.forEach(iv => { store[dismissKey(iv)] = today; });
        // keep the store small: drop entries from earlier days
        Object.keys(store).forEach(k => { if (store[k] !== today) delete store[k]; });
        localStorage.setItem(DISMISS_KEY, JSON.stringify(store));
      } catch (err) { /* storage blocked: popup may show again, that's fine */ }
    }

    function formatTime(t) {
      if (!t) return '';
      const [h, m] = t.split(':');
      const hour = Number(h);
      return (hour % 12 || 12) + ':' + m + ' ' + (hour >= 12 ? 'PM' : 'AM');
    }

    function closeInterviewPopup() {
      const el = $('#interview-popup');
      if (el) el.remove();
    }

    function showInterviewPopup(items, today) {
      closeInterviewPopup();
      const backdrop = document.createElement('div');
      backdrop.className = 'iv-popup-backdrop';
      backdrop.id = 'interview-popup';

      const card = document.createElement('div');
      card.className = 'iv-popup-card';
      card.setAttribute('role', 'dialog');
      card.setAttribute('aria-modal', 'true');
      card.setAttribute('aria-labelledby', 'iv-popup-title');

      const icon = document.createElement('div');
      icon.className = 'iv-popup-icon';
      icon.textContent = '🔔';

      const title = document.createElement('h2');
      title.id = 'iv-popup-title';
      title.textContent = items.length > 1
        ? 'Time for your interviews (' + items.length + ')'
        : (REMIND_BEFORE_MIN > 0 ? 'Your interview is starting soon' : "It's interview time!");

      const sub = document.createElement('p');
      sub.className = 'iv-popup-sub';
      sub.textContent = 'All the best! Here are the details.';

      const list = document.createElement('div');
      list.className = 'iv-popup-list';
      items.forEach(function(iv) {
        const row = document.createElement('div');
        row.className = 'iv-popup-item';
        const name = document.createElement('strong');
        name.textContent = (iv.company_name || 'Interview') + ' · ' + iv.round_name;
        const meta = document.createElement('span');
        const bits = [formatTime(iv.interview_time) || 'Time not set', iv.mode];
        if (iv.meeting_location) bits.push(iv.meeting_location);
        meta.textContent = bits.join(' · ');
        row.append(name, meta);
        list.append(row);
      });

      const actions = document.createElement('div');
      actions.className = 'iv-popup-actions';
      const viewBtn = document.createElement('a');
      viewBtn.className = 'secondary-btn';
      viewBtn.href = '/interviews/';
      viewBtn.textContent = 'View interviews';
      const okBtn = document.createElement('button');
      okBtn.type = 'button';
      okBtn.className = 'primary-btn';
      okBtn.textContent = 'Got it';
      actions.append(viewBtn, okBtn);

      card.append(icon, title, sub, list, actions);
      backdrop.append(card);
      document.body.appendChild(backdrop);

      function dismiss() {
        saveDismissed(items, today);
        closeInterviewPopup();
        document.removeEventListener('keydown', onKey);
      }
      function onKey(e) { if (e.key === 'Escape') dismiss(); }
      okBtn.addEventListener('click', dismiss);
      viewBtn.addEventListener('click', function() { saveDismissed(items, today); });
      backdrop.addEventListener('click', function(e) { if (e.target === backdrop) dismiss(); });
      document.addEventListener('keydown', onKey);
      okBtn.focus();
    }

    function checkInterviewPopup() {
      if (!interviewCache || $('#interview-popup')) return;
      const today = localToday();
      const dismissed = readDismissed();
      const now = new Date();
      const nowMinutes = now.getHours() * 60 + now.getMinutes();
      const due = interviewCache.filter(function(iv) {
        if (iv.interview_date !== today || dismissed[dismissKey(iv)] === today) return false;
        if (!iv.interview_time) return true; // no time set: show when the day arrives
        const parts = iv.interview_time.split(':');
        const startMinutes = Number(parts[0]) * 60 + Number(parts[1]);
        return nowMinutes >= startMinutes - REMIND_BEFORE_MIN; // time reached (stays until dismissed)
      });
      if (due.length) showInterviewPopup(due, today);
    }

    async function loadInterviewPopup() {
      try {
        const res = await fetch('/api/interviews/', { credentials: 'same-origin', headers: { 'Accept': 'application/json' } });
        if (!res.ok) return;
        const data = await res.json();
        interviewCache = Array.isArray(data) ? data : (data.results || []);
        checkInterviewPopup();
      } catch (err) { /* popup is optional; never break the page */ }
    }

    loadInterviewPopup();
    // Re-check every 15 seconds (no network call, uses the loaded list) so the popup appears
    // right when the interview time is reached, even if the page was already open.
    setInterval(checkInterviewPopup, 15000);
  }

})();
