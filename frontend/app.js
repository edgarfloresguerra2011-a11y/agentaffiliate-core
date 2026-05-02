/**
 * AgentAffiliate — Dashboard Application Logic
 * Handles page navigation, chart rendering, modals, and API communication.
 */

// ─── Configuration ───
const API_BASE = '/api/v1';
let authToken = localStorage.getItem('aa_token') || '';

// ─── Page Navigation ───
function showPage(pageId) {
  // Hide all pages
  document.querySelectorAll('.page-section').forEach(el => {
    el.classList.remove('active');
  });

  // Deactivate all sidebar links
  document.querySelectorAll('.sidebar-link').forEach(el => {
    el.classList.remove('active');
  });

  // Show target page with animation
  const target = document.getElementById(`page-${pageId}`);
  if (target) {
    target.classList.add('active', 'animate-in');
    // Remove animation class after it plays to allow re-triggering
    setTimeout(() => target.classList.remove('animate-in'), 400);
  }

  // Activate sidebar link
  const link = document.querySelector(`.sidebar-link[data-page="${pageId}"]`);
  if (link) link.classList.add('active');
}

// ─── Modals ───
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (modal) modal.classList.add('show');
}

function closeModals() {
  document.querySelectorAll('.modal-overlay').forEach(el => {
    el.classList.remove('show');
  });
}

// Close modal on overlay click
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) {
    closeModals();
  }
});

// Close modal on Escape key
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') closeModals();
});

// ─── Revenue Chart ───
function renderRevenueChart() {
  const container = document.getElementById('revenue-chart');
  if (!container) return;

  // Simulated 30-day revenue data
  const data = [
    45, 62, 38, 71, 55, 82, 93, 67, 78, 54,
    91, 85, 72, 68, 95, 88, 102, 76, 84, 110,
    97, 63, 79, 105, 92, 88, 115, 98, 107, 120
  ];

  const maxValue = Math.max(...data);
  container.innerHTML = '';

  data.forEach((value, index) => {
    const bar = document.createElement('div');
    bar.className = 'chart-bar';
    const height = (value / maxValue) * 250;
    bar.style.height = `${height}px`;
    bar.style.animationDelay = `${index * 30}ms`;

    // Tooltip on hover
    bar.title = `Day ${index + 1}: $${value}`;

    container.appendChild(bar);
  });

  // Animate bars in
  const bars = container.querySelectorAll('.chart-bar');
  bars.forEach((bar, i) => {
    bar.style.height = '0px';
    setTimeout(() => {
      const targetHeight = (data[i] / maxValue) * 250;
      bar.style.height = `${targetHeight}px`;
    }, i * 25 + 100);
  });
}

// ─── API Helpers ───
async function apiCall(endpoint, method = 'GET', body = null) {
  const headers = {
    'Content-Type': 'application/json',
  };

  if (authToken) {
    headers['Authorization'] = `Bearer ${authToken}`;
  }

  const options = { method, headers };
  if (body) options.body = JSON.stringify(body);

  try {
    const response = await fetch(`${API_BASE}${endpoint}`, options);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || 'API request failed');
    }

    return data;
  } catch (error) {
    console.error(`API Error: ${error.message}`);
    showNotification(error.message, 'error');
    throw error;
  }
}

// ─── Payout Request ───
async function requestPayout() {
  const amount = document.getElementById('payout-amount')?.value;
  const method = document.getElementById('payout-method')?.value?.toLowerCase();
  const destination = document.getElementById('payout-dest')?.value;
  const mfaCode = document.getElementById('payout-mfa')?.value;

  if (!amount || !destination || !mfaCode) {
    showNotification('Please fill all fields including MFA code', 'error');
    return;
  }

  if (mfaCode.length !== 6) {
    showNotification('MFA code must be 6 digits', 'error');
    return;
  }

  try {
    const result = await apiCall('/payouts/request', 'POST', {
      amount_cents: Math.round(parseFloat(amount) * 100),
      method: method,
      destination: destination,
      mfa_code: mfaCode
    });

    showNotification(`Payout queued: ${result.payout_id}`, 'success');
    // Clear form
    document.getElementById('payout-amount').value = '';
    document.getElementById('payout-dest').value = '';
    document.getElementById('payout-mfa').value = '';
  } catch (e) {
    // Error already shown by apiCall
  }
}

// ─── Notifications ───
function showNotification(message, type = 'info') {
  const notification = document.createElement('div');
  notification.style.cssText = `
    position: fixed;
    top: 24px;
    right: 24px;
    padding: 14px 20px;
    border-radius: 12px;
    font-size: 14px;
    font-weight: 500;
    z-index: 1000;
    animation: fadeIn 0.3s ease;
    max-width: 400px;
    backdrop-filter: blur(10px);
    font-family: var(--font-main);
  `;

  if (type === 'success') {
    notification.style.background = 'rgba(16, 185, 129, 0.15)';
    notification.style.border = '1px solid rgba(16, 185, 129, 0.3)';
    notification.style.color = '#34d399';
    notification.textContent = '✅ ' + message;
  } else if (type === 'error') {
    notification.style.background = 'rgba(239, 68, 68, 0.15)';
    notification.style.border = '1px solid rgba(239, 68, 68, 0.3)';
    notification.style.color = '#f87171';
    notification.textContent = '❌ ' + message;
  } else {
    notification.style.background = 'rgba(99, 102, 241, 0.15)';
    notification.style.border = '1px solid rgba(99, 102, 241, 0.3)';
    notification.style.color = '#a5b4fc';
    notification.textContent = 'ℹ️ ' + message;
  }

  document.body.appendChild(notification);
  setTimeout(() => {
    notification.style.animation = 'fadeIn 0.3s ease reverse';
    setTimeout(() => notification.remove(), 300);
  }, 4000);
}

// ─── Animated Counter ───
function animateCounter(elementId, targetValue, prefix = '', suffix = '') {
  const element = document.getElementById(elementId);
  if (!element) return;

  const duration = 1500;
  const startTime = Date.now();
  const startValue = 0;

  // Extract numeric value
  const numericTarget = parseFloat(targetValue.toString().replace(/[^0-9.]/g, ''));

  function update() {
    const elapsed = Date.now() - startTime;
    const progress = Math.min(elapsed / duration, 1);
    // Ease out cubic
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = Math.round(startValue + (numericTarget - startValue) * eased);

    element.textContent = prefix + current.toLocaleString() + suffix;

    if (progress < 1) {
      requestAnimationFrame(update);
    } else {
      element.textContent = prefix + targetValue;
    }
  }

  requestAnimationFrame(update);
}

// ─── Initialize ───
document.addEventListener('DOMContentLoaded', () => {
  renderRevenueChart();

  // Animate stat counters
  setTimeout(() => {
    animateCounter('stat-agents', '3');
    animateCounter('stat-revenue', '2,847', '$');
    animateCounter('stat-clicks', '14.2K');
    animateCounter('stat-cvr', '4.2%');
  }, 200);
});
