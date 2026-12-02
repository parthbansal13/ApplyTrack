(() => {

  function $(selector) {
    return document.querySelector(selector);
  }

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
      if (res.status === 401 || res.status === 403) window.location.href = '/login/';
      const msg = data.detail || Object.values(data).flat().join(' ') || 'Something went wrong.';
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


  // ---- Login ----

  const loginForm = $('#login-form');
  if (loginForm) {
    loginForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      try {
        await apiRequest('/api/login/', { method: 'POST', body: getFormData(loginForm) });
        window.location.href = '/';
      } catch (err) {
        showMessage(msgEl, err.message);
      }
    });
  }


  // ---- Register ----

  const registerForm = $('#register-form');
  if (registerForm) {
    registerForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const msgEl = $('#form-message');
      showMessage(msgEl, '');
      try {
        await apiRequest('/api/register/', { method: 'POST', body: getFormData(registerForm) });
        showMessage(msgEl, 'Account created. You can now sign in.', true);
        registerForm.reset();
      } catch (err) {
        showMessage(msgEl, err.message);
      }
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
    appForm.elements.application_date.value = new Date().toISOString().slice(0, 10);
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
  document.querySelectorAll('.delete-btn').forEach(function(btn) {
    btn.addEventListener('click', async function() {
      if (!confirm('Delete this application and its related interviews and follow-ups?')) return;
      try {
        await apiRequest('/api/applications/' + btn.dataset.id + '/', { method: 'DELETE' });
        toast('Application deleted');
        window.location.reload();
      } catch (err) {
        toast(err.message);
      }
    });
  });

  // Save application form
  if (appForm) {
    appForm.addEventListener('submit', async function(e) {
      e.preventDefault();
      const data = getFormData(appForm);
      const id = data.id;
      delete data.id;

      const url = id ? '/api/applications/' + id + '/' : '/api/applications/';
      const method = id ? 'PATCH' : 'POST';

      try {
        await apiRequest(url, { method, body: data });
        closeModal();
        toast(id ? 'Application updated' : 'Application saved');
        window.location.reload();
      } catch (err) {
        showMessage($('#application-message'), err.message);
      }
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

  function buildAppOptions(selectedId) {
    const apps = window.APPLICATIONS || [];
    return apps.map(function(a) {
      const sel = a.id == selectedId ? 'selected' : '';
      return `<option value="${a.id}" ${sel}>${a.label}</option>`;
    }).join('');
  }

  function openInterviewModal(btn) {
    const d = btn ? btn.dataset : {};
    $('#small-modal-title').textContent = btn ? 'Edit interview' : 'Add interview';

    smallForm.innerHTML = `
      <label>Application
        <select name="application" required>${buildAppOptions(d.application || '')}</select>
      </label>
      <label>Round name<input name="round_name" type="text" required value="${d.round || ''}"></label>
      <label>Date<input name="interview_date" type="date" required value="${d.date || ''}"></label>
      <label>Time<input name="interview_time" type="time" value="${d.time || ''}"></label>
      <label>Mode
        <select name="mode">
          <option ${d.mode === 'Online' ? 'selected' : ''}>Online</option>
          <option ${d.mode === 'Offline' ? 'selected' : ''}>Offline</option>
        </select>
      </label>
      <label>Meeting link / location<input name="meeting_location" type="text" value="${d.location || ''}"></label>
      <label class="wide">Notes<textarea name="notes" rows="3">${d.notes || ''}</textarea></label>
      <input type="hidden" name="id" value="${d.id || ''}">
      <div class="form-actions wide">
        <button type="button" class="secondary-btn" id="small-cancel">Cancel</button>
        <button class="primary-btn" type="submit">Save</button>
      </div>
      <p class="form-message wide" id="small-message"></p>`;

    $('#small-cancel').onclick = closeSmallModal;
    smallModal.classList.remove('hidden');

    smallForm.onsubmit = async function(e) {
      e.preventDefault();
      const data = getFormData(smallForm);
      const id = data.id;
      delete data.id;
      const url = id ? '/api/interviews/' + id + '/' : '/api/interviews/';
      try {
        await apiRequest(url, { method: id ? 'PATCH' : 'POST', body: data });
        closeSmallModal();
        toast('Interview saved');
        window.location.reload();
      } catch (err) {
        showMessage($('#small-message'), err.message);
      }
    };
  }

  const addInterviewBtn = $('#add-interview-btn');
  if (addInterviewBtn) {
    addInterviewBtn.addEventListener('click', function() { openInterviewModal(null); });
  }

  document.querySelectorAll('.edit-interview-btn').forEach(function(btn) {
    btn.addEventListener('click', function() { openInterviewModal(btn); });
  });

  document.querySelectorAll('.delete-interview-btn').forEach(function(btn) {
    btn.addEventListener('click', async function() {
      if (!confirm('Delete this interview?')) return;
      try {
        await apiRequest('/api/interviews/' + btn.dataset.id + '/', { method: 'DELETE' });
        toast('Interview deleted');
        window.location.reload();
      } catch (err) {
        toast(err.message);
      }
    });
  });


  // ---- Follow-up modal ----

  function openFollowupModal(btn) {
    const d = btn ? btn.dataset : {};
    $('#small-modal-title').textContent = btn ? 'Edit follow-up' : 'Add follow-up';

    smallForm.innerHTML = `
      <label>Application
        <select name="application" required>${buildAppOptions(d.application || '')}</select>
      </label>
      <label>Follow-up date<input name="followup_date" type="date" required value="${d.date || ''}"></label>
      <label class="wide">Notes<textarea name="notes" rows="3">${d.notes || ''}</textarea></label>
      <label class="wide">
        <input type="checkbox" name="is_completed" style="width:auto" ${d.completed === 'true' ? 'checked' : ''}> Completed?
      </label>
      <input type="hidden" name="id" value="${d.id || ''}">
      <div class="form-actions wide">
        <button type="button" class="secondary-btn" id="small-cancel">Cancel</button>
        <button class="primary-btn" type="submit">Save</button>
      </div>
      <p class="form-message wide" id="small-message"></p>`;

    $('#small-cancel').onclick = closeSmallModal;
    smallModal.classList.remove('hidden');

    smallForm.onsubmit = async function(e) {
      e.preventDefault();
      const data = getFormData(smallForm);
      const id = data.id;
      delete data.id;
      data.is_completed = smallForm.elements.is_completed.checked;
      const url = id ? '/api/followups/' + id + '/' : '/api/followups/';
      try {
        await apiRequest(url, { method: id ? 'PATCH' : 'POST', body: data });
        closeSmallModal();
        toast('Follow-up saved');
        window.location.reload();
      } catch (err) {
        showMessage($('#small-message'), err.message);
      }
    };
  }

  const addFollowupBtn = $('#add-followup-btn');
  if (addFollowupBtn) {
    addFollowupBtn.addEventListener('click', function() { openFollowupModal(null); });
  }

  document.querySelectorAll('.edit-followup-btn').forEach(function(btn) {
    btn.addEventListener('click', function() { openFollowupModal(btn); });
  });

  document.querySelectorAll('.delete-followup-btn').forEach(function(btn) {
    btn.addEventListener('click', async function() {
      if (!confirm('Delete this follow-up?')) return;
      try {
        await apiRequest('/api/followups/' + btn.dataset.id + '/', { method: 'DELETE' });
        toast('Follow-up deleted');
        window.location.reload();
      } catch (err) {
        toast(err.message);
      }
    });
  });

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

})();
