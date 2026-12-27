document.addEventListener('input', event => {
  if (!event.target.matches('[data-attendance-search]')) return;
  const query = event.target.value.trim().toLocaleLowerCase();
  const rows = [...document.querySelectorAll('[data-attendee-row]')];
  let visibleCount = 0;
  for (const row of rows) {
    row.hidden = !row.textContent.toLocaleLowerCase().includes(query);
    if (!row.hidden) visibleCount += 1;
  }
  const emptyState = document.querySelector('[data-attendance-no-results]');
  if (emptyState) emptyState.hidden = visibleCount > 0;
});

document.addEventListener('click', event => {
  const selectAllButton = event.target.closest('[data-select-all-departments]');
  if (selectAllButton) {
    document.querySelectorAll('[data-department-options] input[name="departments"]').forEach(input => {
      if (!input.closest('label')?.hidden) input.checked = true;
    });
    return;
  }

  const clearDepartmentsButton = event.target.closest('[data-clear-departments]');
  if (clearDepartmentsButton) {
    document.querySelectorAll('[data-department-options] input[name="departments"]').forEach(input => { input.checked = false; });
    return;
  }

  const button = event.target.closest('[data-mark-visible-present]');
  if (!button) return;
  document.querySelectorAll('[data-attendee-row]:not([hidden]) select[name^="attendance_status_"]').forEach(select => {
    select.value = 'PRESENT';
  });
});

function initializeEventForm() {
  const branchSelect = document.querySelector('[data-event-branch]');
  if (!branchSelect) return;

  const regionalToggle = document.querySelector('[data-regional-toggle]');
  const regionalInput = document.querySelector('[data-regional-hidden]');
  const departmentInputs = [...document.querySelectorAll('[data-department-options] input[name="departments"]')];

  const updateBranchState = clearOutOfScopeDepartments => {
    const allBranches = branchSelect.value === '__all__';
    const branchId = branchSelect.value;
    if (regionalToggle) regionalToggle.checked = allBranches;
    if (regionalInput) regionalInput.disabled = !allBranches;

    for (const input of departmentInputs) {
      const option = input.closest('label') || input.closest('li') || input.parentElement;
      const visible = allBranches || !branchId || input.dataset.branchId === branchId;
      if (option) option.hidden = !visible;
      if (clearOutOfScopeDepartments && !visible) input.checked = false;
    }
  };

  branchSelect.addEventListener('change', () => updateBranchState(true));
  updateBranchState(false);

  const statusField = document.querySelector('[name="status"]');
  const capacityField = document.querySelector('[name="capacity"]');
  const capacityRequiredNote = document.querySelector('[data-capacity-required-note]');
  const updateCapacityRequirement = () => {
    const isCompleted = statusField?.value === 'COMPLETED';
    if (capacityField) capacityField.required = isCompleted;
    if (capacityRequiredNote) capacityRequiredNote.hidden = !isCompleted;
  };
  statusField?.addEventListener('change', updateCapacityRequirement);
  updateCapacityRequirement();
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', initializeEventForm, { once: true });
} else {
  initializeEventForm();
}