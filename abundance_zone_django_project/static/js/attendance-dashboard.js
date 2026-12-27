function renderAttendanceTrend(root = document) {
  const canvas = root.querySelector('#attendanceTrendChart');
  const dataNode = root.querySelector('#attendance-trend-data');
  if (!canvas || !dataNode || !window.Chart) return;
  const data = JSON.parse(dataNode.textContent);
  const existing = Chart.getChart(canvas);
  if (existing) existing.destroy();
  new Chart(canvas, {
    type: 'line',
    data: {
      labels: data.map(row => row.date.slice(5)),
      datasets: [
        { label: 'Attended', data: data.map(row => row.attended), borderColor: '#059669', backgroundColor: 'rgba(5,150,105,.10)', fill: true, tension: .3 },
        { label: 'Eligible records', data: data.map(row => row.eligible), borderColor: '#64748b', borderDash: [4, 4], tension: .25 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: 'bottom' } },
      scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
    },
  });
}

document.addEventListener('DOMContentLoaded', () => renderAttendanceTrend());
document.body.addEventListener('htmx:afterSettle', event => {
  renderAttendanceTrend(document);
});

document.addEventListener('change', event => {
  if (event.target.matches('[data-attendance-select-all]')) {
    document.querySelectorAll('input[name="records"]').forEach(checkbox => {
      checkbox.checked = event.target.checked;
    });
  }
  if (event.target.matches('[name="records"], [data-attendance-select-all]')) {
    const checkedCount = [...document.querySelectorAll('[name="records"]:checked')]
      .filter(checkbox => checkbox.getClientRects().length > 0).length;
    const counter = document.querySelector('[data-attendance-selected-count]');
    const submit = document.querySelector('[data-attendance-bulk-submit]');
    if (counter) counter.textContent = `${checkedCount} selected`;
    if (submit) submit.disabled = checkedCount === 0;
  }
  if (event.target.matches('[data-bulk-record-select-all]')) {
    document.querySelectorAll('[data-bulk-record-user]').forEach(checkbox => {
      checkbox.checked = event.target.checked;
    });
  }
  if (event.target.matches('select[name="status"]')) {
    const defaultStatus = event.target.value;
    if (defaultStatus) {
      document.querySelectorAll('select[name^="attendance_status_"]').forEach(select => {
        select.value = defaultStatus;
      });
    }
  }
  if (event.target.matches('[data-bulk-record-user], [data-bulk-record-select-all]')) {
    const checkedCount = document.querySelectorAll('[data-bulk-record-user]:checked').length;
    const counter = document.querySelector('[data-bulk-record-count]');
    const submit = document.querySelector('[data-bulk-record-submit]');
    if (counter) counter.textContent = `${checkedCount} selected`;
    if (submit) submit.disabled = checkedCount === 0;
  }
});