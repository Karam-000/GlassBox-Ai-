import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { API_BASE_URL, setStoredToken, getStoredToken, apiRequest } from '../api/client';
import ToastContainer, { useToast } from '../components/Toast';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const { toasts, showToast } = useToast();

  useEffect(() => {
    if (user) { navigate('/dashboard', { replace: true }); return; }
    const token = getStoredToken();
    if (token) {
      apiRequest('/auth/me')
        .then(u => { setUser(u); navigate('/dashboard', { replace: true }); })
        .catch(() => {});
    }
  }, [user]);

  const handleLogin = async (e) => {
    e?.preventDefault();
    if (!email || !password) { showToast('Please enter email and password', 'error'); return; }

    setLoading(true);
    const formData = new URLSearchParams();
    formData.append('username', email.toLowerCase());
    formData.append('password', password);

    try {
      const res = await fetch(`${API_BASE_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: formData.toString(),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail || 'Login failed');
      }
      const data = await res.json();
      setStoredToken(data.access_token);
      showToast('Welcome back!', 'success');
      const me = await apiRequest('/auth/me');
      setUser(me);
      setTimeout(() => navigate('/dashboard', { replace: true }), 400);
    } catch (err) {
      showToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <ToastContainer toasts={toasts} />
      <div className="login-page" style={{ overflow: 'auto' }}>
        <div className="login-bg-orb"></div>
        <div className="login-bg-orb"></div>
        <div className="login-bg-orb"></div>

        <div className="login-card">
          <div className="login-brand">
            <div className="login-brand-icon" style={{ background: 'none', boxShadow: 'none', overflow: 'hidden', borderRadius: 'var(--radius-lg)' }}>
              <img src="/logo.png" alt="GlassBox AI" style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
            </div>
            <h1>GlassBox AI</h1>
            <p>Intelligent Knowledge Management</p>
          </div>

          <form onSubmit={handleLogin}>
            <div className="login-input-group">
              <label>Email</label>
              <div className="login-input-wrapper">
                <i className="fas fa-envelope"></i>
                <input
                  type="email"
                  className="login-input"
                  placeholder="admin@glassbox.ai"
                  autoComplete="email"
                  value={email}
                  onChange={e => setEmail(e.target.value)}
                  autoFocus
                />
              </div>
            </div>

            <div className="login-input-group">
              <label>Password</label>
              <div className="login-input-wrapper">
                <i className="fas fa-lock"></i>
                <input
                  type="password"
                  className="login-input"
                  placeholder="••••••••"
                  autoComplete="current-password"
                  value={password}
                  onChange={e => setPassword(e.target.value)}
                />
              </div>
            </div>

            <button className="login-btn" type="submit" disabled={loading}>
              {loading
                ? <div className="loading-spinner" style={{ width: 18, height: 18, borderWidth: 2 }}></div>
                : <>Sign In <i className="fas fa-arrow-right" style={{ marginLeft: 8, opacity: 0.7 }}></i></>}
            </button>
          </form>

          <div className="login-footer">
            <p>Protected by GlassBox Security · v2.0</p>
          </div>
        </div>
      </div>
    </>
  );
}
