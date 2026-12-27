document.addEventListener('change', event => {
  if (event.target.matches('#id_branch')) {
    const eventSelect = document.querySelector('#id_event');
    if (eventSelect) eventSelect.value = '';
  }
  if (event.target.matches('#id_branch, #id_event')) {
    const branch = document.querySelector('[name="branch"]:checked')?.value || document.querySelector('#id_branch')?.value || 'all';
    const eventId = document.querySelector('#id_event')?.value || '';
    const url = `/attendance/records/new/?branch=${encodeURIComponent(branch)}&event=${encodeURIComponent(eventId)}`;
    if (window.htmx) htmx.ajax('GET', url, { target: '#attendance-record-workflow', swap: 'innerHTML' });
  }
  if (event.target.matches('[data-bulk-youth-select-all]')) {
    document.querySelectorAll('[data-bulk-youth]').forEach(checkbox => {
      checkbox.checked = event.target.checked;
    });
  }
  if (event.target.matches('[data-bulk-youth], [data-bulk-youth-select-all]')) {
    const selected = [...document.querySelectorAll('[data-bulk-youth]:checked')];
    const count = document.querySelector('[data-bulk-youth-count]');
    const save = document.querySelector('[data-bulk-save]');
    if (count) count.textContent = `${selected.length} selected`;
    if (save) save.disabled = selected.length === 0;
  }
});
