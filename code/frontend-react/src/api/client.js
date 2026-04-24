/**
 * GlassBox AI — Core API Client
 * Centralized HTTP request wrapper with auth token injection,
 * automatic 401 redirect, and utility helpers.
 */

const API_BASE_URL = window.location.hostname === 'localhost'
  ? 'http://127.0.0.1:8000'
  : `${window.location.protocol}//${window.location.hostname}:8000`;

// ── Auth Token ────────────────────────────────
export function getStoredToken() {
  return localStorage.getItem('authToken') || sessionStorage.getItem('authToken');
}

export function setStoredToken(token) {
  localStorage.setItem('authToken', token);
}

export function clearStoredToken() {
  localStorage.removeItem('authToken');
  sessionStorage.removeItem('authToken');
  localStorage.removeItem('rememberMe');
}

// ── API Request Wrapper ───────────────────────
export async function apiRequest(url, options = {}) {
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  const token = getStoredToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // Don't set Content-Type for FormData (file uploads)
  if (options.body instanceof FormData) {
    delete headers['Content-Type'];
  }

  const fetchOptions = {
    ...options,
    headers,
    credentials: 'include',
  };

  const response = await fetch(`${API_BASE_URL}${url}`, fetchOptions);

  if (!response.ok) {
    if (response.status === 401) {
      const isLoginPage = window.location.pathname === '/' || window.location.pathname === '/login';
      if (!isLoginPage) {
        clearStoredToken();
        window.location.href = '/';
      }
      throw new Error('Session expired');
    }
    const data = await response.json().catch(() => ({}));
    throw new Error(data.detail || `Request failed (${response.status})`);
  }

  return response.json();
}

// ── Helpers ────────────────────────────────────
export function escapeHtml(text) {
  if (!text) return '';
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

export function formatDate(dateStr) {
  if (!dateStr) return '—';
  return new Date(dateStr).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric',
  });
}

export function formatBytes(bytes) {
  if (!bytes || bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

export { API_BASE_URL };
