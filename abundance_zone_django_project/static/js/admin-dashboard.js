class AdminDashboardCharts {
  static chartDefaults = {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 350 },
    resizeDelay: 100,
    plugins: {
      legend: { position: 'bottom', labels: { usePointStyle: true, boxWidth: 7, color: '#64748b', padding: 18 } },
      tooltip: { backgroundColor: '#101828', padding: 12, cornerRadius: 10, displayColors: true },
    },
    scales: {
      x: { grid: { display: false }, border: { display: false }, ticks: { color: '#94a3b8', maxRotation: 0, autoSkip: true } },
      y: { beginAtZero: true, grid: { color: '#eef2f6' }, border: { display: false }, ticks: { color: '#94a3b8', precision: 0 } },
    },
  };

  static readData(id) {
    const node = document.getElementById(id);
    if (!node) return [];
    try { return JSON.parse(node.textContent || '[]'); } catch { return []; }
  }

  static draw(canvasId, type, labels, datasets, options = {}) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === 'undefined') return;
    Chart.getChart(canvas)?.destroy();
    new Chart(canvas, {
      type,
      data: { labels, datasets },
      options: { ...structuredClone(this.chartDefaults), ...options },
    });
  }

  static render() {
    if (!document.getElementById('youthGrowthChart')) return;
    const youth = this.readData('youth-data');
    const revenue = this.readData('revenue-data');
    const attendance = this.readData('attendance-data');
    const events = this.readData('event-data');

    this.draw('youthGrowthChart', 'line', youth.map(row => row.month), [{
      label: 'New registrations', data: youth.map(row => row.count), borderColor: '#059669', backgroundColor: 'rgba(5,150,105,.10)',
      fill: true, tension: .35, pointRadius: 3, pointHoverRadius: 5,
    }]);
    this.draw('revenueChart', 'bar', revenue.map(row => row.month), [{
      label: 'Revenue', data: revenue.map(row => row.total), backgroundColor: '#38bdf8', hoverBackgroundColor: '#0284c7', borderRadius: 6, maxBarThickness: 36,
    }], { scales: { ...structuredClone(this.chartDefaults.scales), y: { ...structuredClone(this.chartDefaults.scales.y), ticks: { ...structuredClone(this.chartDefaults.scales.y.ticks), callback: value => Number(value).toLocaleString() } } } });
    this.draw('attendanceChart', 'line', attendance.map(row => row.date), [
      { label: 'Present', data: attendance.map(row => row.present), borderColor: '#059669', tension: .35, pointRadius: 2 },
      { label: 'Absent', data: attendance.map(row => row.absent), borderColor: '#f97316', tension: .35, pointRadius: 2 },
    ]);
    this.draw('eventChart', 'doughnut', events.map(row => row.event_type.replaceAll('_', ' ').toLowerCase()), [{
      data: events.map(row => row.count), backgroundColor: ['#059669', '#0ea5e9', '#8b5cf6', '#f59e0b', '#ef4444', '#64748b', '#ec4899'], borderWidth: 0, hoverOffset: 5,
    }], { cutout: '68%', scales: {} });
  }
}

document.addEventListener('DOMContentLoaded', () => AdminDashboardCharts.render());
document.addEventListener('htmx:afterSwap', event => {
  if (event.target.id === 'dashboard-data' || event.target.querySelector?.('#youthGrowthChart')) AdminDashboardCharts.render();
});
