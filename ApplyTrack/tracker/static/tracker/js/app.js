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
  // Delete confirmation in the project's own style (instead of the browser's box).
  function askDelete(message) {
    return new Promise(function (resolve) {
      const backdrop = document.createElement('div');
      backdrop.className = 'iv-popup-backdrop';
      backdrop.innerHTML = '<div class="iv-popup-card confirm-card" role="alertdialog" aria-modal="true" aria-labelledby="confirm-title">'
        + '<div class="iv-popup-icon">🗑️</div><h2 id="confirm-title">Delete?</h2><p class="iv-popup-sub"></p>'
        + '<div class="confirm-actions"><button type="button" class="secondary-btn">Cancel</button>'
        + '<button type="button" class="primary-btn confirm-delete">Delete</button></div></div>';
      backdrop.querySelector('p').textContent = message;
      const [cancel, remove] = backdrop.querySelectorAll('button');

      function close(answer) {
        document.removeEventListener('keydown', onKey);
        backdrop.remove();
        resolve(answer);
      }
      function onKey(e) {
        if (e.key === 'Escape') close(false);
        if (e.key === 'Tab') {  // keep keyboard focus inside the box
          e.preventDefault();
          (document.activeElement === cancel ? remove : cancel).focus();
        }
      }
      cancel.addEventListener('click', function () { close(false); });
      remove.addEventListener('click', function () { close(true); });
      backdrop.addEventListener('click', function (e) { if (e.target === backdrop) close(false); });
      document.addEventListener('keydown', onKey);
      document.body.append(backdrop);
      cancel.focus();
    });
  }

  function bindDelete(selector, endpoint, confirmText, doneText) {
    document.querySelectorAll(selector).forEach(function (btn) {
      btn.addEventListener('click', async function () {
        if (!(await askDelete(confirmText))) return;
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
    loginForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      await withSubmitLock(loginForm, async function () {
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
    registerForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      await withSubmitLock(registerForm, async function () {
        try {
          await apiRequest('/api/register/', { method: 'POST', body: getFormData(registerForm) });
          showMessage(msgEl, 'Account created. Check your email and open the link to activate it.', true);
          registerForm.reset();
        } catch (err) {
          showMessage(msgEl, err.message);
        }
      });
    });
  }


  // ---- Profile settings ----
  const profileForm = $('#profile-form');
  if (profileForm) {
    profileForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const data = getFormData(profileForm);
      data.interview_email_enabled = profileForm.elements.interview_email_enabled.checked;
      data.followup_email_enabled = profileForm.elements.followup_email_enabled.checked;
      data.interview_popup_enabled = profileForm.elements.interview_popup_enabled.checked;
      data.followup_popup_enabled = profileForm.elements.followup_popup_enabled.checked;
      try {
        const result = await apiRequest('/api/profile/', { method: 'PATCH', body: data });
        showMessage($('#profile-message'), result.message, true);
        const avatar = $('.sidebar-bottom .user-avatar');
        if (avatar) avatar.textContent = data.username.charAt(0).toUpperCase();
        const name = $('.sidebar-bottom .user-info strong');
        if (name) name.textContent = data.username;
      } catch (err) { showMessage($('#profile-message'), err.message); }
    });
  }

  // ---- Logout ----

  const logoutBtn = $('#logout-btn');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', async function () {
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
    modal.addEventListener('click', function (e) {
      if (e.target === modal) closeModal();
    });
  }

  document.addEventListener('keydown', function (e) {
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
  document.querySelectorAll('.edit-btn').forEach(function (btn) {
    btn.addEventListener('click', function () { openEditModal(btn); });
  });

  // Delete buttons in table
  bindDelete('.delete-btn', '/api/applications/',
    'Delete this application and its related interviews and follow-ups?', 'Application deleted');

  // Save application form
  if (appForm) {
    appForm.addEventListener('submit', async function (e) {
      e.preventDefault();
      const data = getFormData(appForm);
      const resumeFile = appForm.elements.resume && appForm.elements.resume.files[0];
      delete data.resume;
      const id = data.id;
      delete data.id;
      if (data.deadline === '') data.deadline = null;

      const url = id ? '/api/applications/' + id + '/' : '/api/applications/';
      const method = id ? 'PATCH' : 'POST';

      await withSubmitLock(appForm, async function () {
        try {
          if (resumeFile) {
            const payload = new FormData();
            Object.entries(data).forEach(([key, value]) => payload.append(key, value === null ? '' : value));
            payload.append('resume', resumeFile);
            const response = await fetch(url, { method, credentials: 'same-origin', headers: { 'X-CSRFToken': getCsrfToken() }, body: payload });
            const result = await response.json();
            if (!response.ok) throw new Error(result.detail || Object.values(result).flat().join(' ') || 'Could not save application.');
          } else {
            await apiRequest(url, { method, body: data });
          }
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

  window.addEventListener('hashchange', function () {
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
    smallModal.addEventListener('click', function (e) {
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
    await withSubmitLock(smallForm, async function () {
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
    addInterviewBtn.addEventListener('click', function () { openInterviewModal(null); });
  }

  document.querySelectorAll('.edit-interview-btn').forEach(function (btn) {
    btn.addEventListener('click', function () { openInterviewModal(btn); });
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
    addFollowupBtn.addEventListener('click', function () { openFollowupModal(null); });
  }

  document.querySelectorAll('.edit-followup-btn').forEach(function (btn) {
    btn.addEventListener('click', function () { openFollowupModal(btn); });
  });

  bindDelete('.delete-followup-btn', '/api/followups/', 'Delete this follow-up?', 'Follow-up deleted');

  // Toggle followup complete/pending
  document.querySelectorAll('.toggle-followup-btn').forEach(function (btn) {
    btn.addEventListener('click', async function () {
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


  // ---- Interview and follow-up popups ----
  // The server decides what is due (profile settings). "Got it" hides an item for good.
  if ($('.sidebar')) {
    const SEEN_KEY = 'applytrack_seen_popups';

    function readSeen() {
      try { return JSON.parse(localStorage.getItem(SEEN_KEY)) || []; } catch (err) { return []; }
    }

    function showPopups(items) {
      const backdrop = document.createElement('div');
      backdrop.className = 'iv-popup-backdrop';
      backdrop.id = 'reminder-popup';
      backdrop.innerHTML = '<div class="iv-popup-card" role="dialog" aria-modal="true">'
        + '<div class="iv-popup-icon">🔔</div><h2>Reminder</h2><div class="iv-popup-list"></div>'
        + '<div class="iv-popup-actions"><a class="secondary-btn">View</a>'
        + '<button type="button" class="primary-btn">Got it</button></div></div>';
      items.forEach(function (item) {
        const row = document.createElement('div');
        row.className = 'iv-popup-item';
        const title = document.createElement('strong');
        title.textContent = item.title;
        const detail = document.createElement('span');
        detail.textContent = item.detail;
        row.append(title, detail);
        backdrop.querySelector('.iv-popup-list').append(row);
      });
      function markSeen() {
        const seen = readSeen().concat(items.map(function (item) { return item.key; }));
        try { localStorage.setItem(SEEN_KEY, JSON.stringify(seen.slice(-500))); } catch (err) { /* storage is optional */ }
      }
      const view = backdrop.querySelector('a');
      view.href = items[0].link;
      view.addEventListener('click', markSeen);
      backdrop.querySelector('button').addEventListener('click', function () { markSeen(); backdrop.remove(); });
      document.body.append(backdrop);
    }

    async function checkPopups() {
      if (document.querySelector('#reminder-popup')) return;
      try {
        const res = await fetch('/api/popups/', { credentials: 'same-origin' });
        if (!res.ok) return;
        const items = await res.json();
        const seen = readSeen();
        const fresh = items.filter(function (item) { return !seen.includes(item.key); });
        if (fresh.length && !document.querySelector('#reminder-popup')) showPopups(fresh);
      } catch (err) { /* popups are optional; never break the page */ }
    }

    checkPopups();
    setInterval(checkPopups, 60000);
  }

})();

// ---- Show / hide password (login, register and reset pages) ----
document.querySelectorAll('.auth-v2 input[type="password"]').forEach(function (input) {
  const wrap = document.createElement('div');
  wrap.className = 'password-wrap';
  input.before(wrap);
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'password-eye';
  button.setAttribute('aria-label', 'Show password');
  button.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/><path class="slash" d="M3 3l18 18"/></svg>';
  wrap.append(input, button);
  button.addEventListener('click', function () {
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    button.classList.toggle('is-visible', show);
    button.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
  });
});
