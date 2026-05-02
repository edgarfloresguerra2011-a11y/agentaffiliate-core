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

// ─── Dashboard Data Loading ───
async function loadDashboardData() {
  try {
    // 1. Fetch Agents
    const agents = await apiCall('/agents');
    const agentCount = agents.length;
    animateCounter('stat-agents', agentCount);
    
    // 2. Fetch Developer Stats (Balance)
    const dev = await apiCall('/auth/me');
    const balanceNum = parseFloat(dev.wallet_balance_cents / 100);
    animateCounter('stat-revenue', balanceNum, '$');

    // 3. Populate Tables
    populateAgentsTable(agents);
    const conversions = await apiCall('/conversions');
    populateConversionsTable(conversions);
    const logs = await apiCall('/audit');
    populateActivityFeed(logs);

    renderRevenueChart();
  } catch (e) {
    console.error("Failed to load dashboard data", e);
  }
}

function animateCounter(elementId, targetValue, prefix = '', suffix = '') {
  const element = document.getElementById(elementId);
  if (!element) return;
  const duration = 1500;
  const startTime = Date.now();
  const startValue = 0;
  const numericTarget = parseFloat(targetValue.toString().replace(/[^0-9.]/g, ''));
  function update() {
    const elapsed = Date.now() - startTime;
    const progress = Math.min(elapsed / duration, 1);
    const eased = 1 - Math.pow(1 - progress, 3);
    const current = startValue + (numericTarget - startValue) * eased;
    element.textContent = prefix + (current.toLocaleString(undefined, {minimumFractionDigits: (targetValue % 1 === 0 ? 0 : 2), maximumFractionDigits: 2})) + suffix;
    if (progress < 1) requestAnimationFrame(update);
    else element.textContent = prefix + targetValue.toLocaleString() + suffix;
  }
  requestAnimationFrame(update);
}

function populateAgentsTable(agents) {
  const tbody = document.querySelector('#page-agents .data-table tbody');
  if (!tbody) return;
  tbody.innerHTML = '';
  agents.forEach(agent => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><strong>${agent.name}</strong></td>
      <td>${agent.agent_type}</td>
      <td><span class="badge ${agent.status.toLowerCase()}">● ${agent.status}</span></td>
      <td>${agent.quality_score.toFixed(2)}</td>
      <td>${agent.total_conversions}</td>
      <td>$${agent.daily_budget || '0'}</td>
      <td><button class="btn btn-secondary" style="font-size:12px;padding:5px 12px">Manage</button></td>
    `;
    tbody.appendChild(tr);
  });
}

function populateConversionsTable(conversions) {
  const tbody = document.querySelector('#page-conversions .data-table tbody');
  if (!tbody) return;
  tbody.innerHTML = '';
  conversions.forEach(conv => {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><code style="font-size:12px">${conv.id.substring(0, 8)}</code></td>
      <td>Agent</td> <!-- Needs expansion -->
      <td>Campaign</td> <!-- Needs expansion -->
      <td>$${(conv.amount_cents / 100).toFixed(2)}</td>
      <td>$${(conv.payout_amount_cents / 100).toFixed(2)}</td>
      <td><span class="badge ${conv.status.toLowerCase()}">${conv.status}</span></td>
      <td>${new Date(conv.conversion_timestamp).toLocaleDateString()}</td>
    `;
    tbody.appendChild(tr);
  });
}

function populateActivityFeed(logs) {
  const feed = document.getElementById('activity-feed');
  if (!feed) return;
  feed.innerHTML = '';
  logs.slice(0, 5).forEach(log => {
    const item = document.createElement('div');
    item.className = 'activity-item';
    const dotColor = log.severity === 'critical' ? 'red' : (log.severity === 'warning' ? 'amber' : 'green');
    item.innerHTML = `
      <div class="activity-dot ${dotColor}"></div>
      <div>
        <div class="activity-text"><strong>${log.action.replace('_', ' ')}</strong> — ${JSON.stringify(log.details)}</div>
        <div class="activity-time">${new Date(log.timestamp).toLocaleTimeString()}</div>
      </div>
    `;
    feed.appendChild(item);
  });
}

// ─── Initialize ───
document.addEventListener('DOMContentLoaded', () => {
  if (!authToken && !window.location.pathname.includes('login')) {
    // showNotification('Please login to continue', 'warning');
    // window.location.href = '/login.html'; 
  }
  
  loadDashboardData();

  // Animate stat counters (will be updated by loadDashboardData)
  setTimeout(() => {
    // animateCounter('stat-agents', '3');
    // animateCounter('stat-revenue', '2,847', '$');
    animateCounter('stat-clicks', '14.2K');
    animateCounter('stat-cvr', '4.2%');
  }, 200);
});
