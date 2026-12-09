const chartData = JSON.parse(document.getElementById('pr-chart-data').textContent);
const chartCanvas = document.getElementById('pr_chart');

if (chartData && chartData.x_axis && chartData.y_axis && chartData.x_axis.length > 0 && chartData.y_axis.length > 0) {
  new Chart(chartCanvas, {
    type: 'line',
    data: {
      labels: chartData.x_axis,
      datasets: [{
        label: chartData.y_label,
        data: chartData.y_axis,
        borderColor: '#c45cff',
        backgroundColor: 'rgba(196, 92, 255, 0.18)',
        borderWidth: 3,
        pointRadius: 5,
        pointHoverRadius: 8,
        tension: 0.2,
        fill: true
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: {
          title: {
            display: true,
            text: chartData.x_label || 'Date',
            color: '#a7a5b5'
          },
          ticks: { color: '#a7a5b5' },
          grid: { color: 'rgba(255, 255, 255, 0.08)' }
        },
        y: {
          beginAtZero: true,
          title: {
            display: true,
            text: chartData.y_label,
            color: '#a7a5b5'
          },
          ticks: { color: '#a7a5b5' },
          grid: { color: 'rgba(255, 255, 255, 0.1)' }
        }
      },
      plugins: {
        legend: { labels: { color: '#f7f5ff' } }
      }
    }
  });
}
else{
  document.getElementById('chartBox').hidden = true;
  document.getElementById('no-pr-message').hidden = false;
}