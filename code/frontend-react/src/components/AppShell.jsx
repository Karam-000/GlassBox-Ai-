import { NavLink, Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import ToastContainer from './Toast';

const navItems = [
  { section: 'Overview' },
  { name: 'Dashboard', link: '/dashboard', icon: 'fa-chart-line' },
  { name: 'RAG Pipeline', link: '/rag', icon: 'fa-brain' },
  { section: 'Knowledge' },
  { name: 'Documents', link: '/documents', icon: 'fa-folder-open' },
  { name: 'Tools', link: '/tools', icon: 'fa-plug' },
  { section: 'System' },
  { name: 'Integration', link: '/integration', icon: 'fa-link' },
  { name: 'Users', link: '/users', icon: 'fa-users-cog' },
  { name: 'Database', link: '/database', icon: 'fa-database' },
  { name: 'Cache', link: '/cache', icon: 'fa-memory' },
  { name: 'History', link: '/history', icon: 'fa-history' },
  { name: 'Memory', link: '/memory', icon: 'fa-lightbulb' },
  { name: 'Settings', link: '/settings', icon: 'fa-sliders-h' },
];

export default function AppShell({ toasts }) {
  const { user, logout } = useAuth();
  const avatarLetter = (user?.full_name || user?.email || 'A')[0].toUpperCase();

  return (
    <>
      <ToastContainer toasts={toasts} />
      <div className="app-shell">
        <aside className="sidebar" id="sidebar">
          <div className="sidebar-brand">
            <div className="sidebar-brand-icon" style={{ background: 'none', boxShadow: 'none', overflow: 'hidden' }}>
              <img src="/logo.png" alt="GlassBox AI" style={{ width: '100%', height: '100%', objectFit: 'cover', borderRadius: 'var(--radius-md)' }} />
            </div>
            <span className="sidebar-brand-text">GlassBox AI</span>
          </div>
          <nav className="sidebar-nav">
            {navItems.map((item, i) => {
              if (item.section) {
                return <div key={`s-${i}`} className="sidebar-section-label">{item.section}</div>;
              }
              return (
                <NavLink
                  key={item.link}
                  to={item.link}
                  className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
                >
                  <i className={`fas ${item.icon}`}></i>
                  <span className="sidebar-link-text">{item.name}</span>
                </NavLink>
              );
            })}
          </nav>
          <div className="sidebar-footer">
            <div className="sidebar-user">
              <div className="sidebar-avatar">{avatarLetter}</div>
              <div className="sidebar-user-info">
                <div className="sidebar-user-name">{user?.full_name || 'Admin'}</div>
                <div className="sidebar-user-email">{user?.email || ''}</div>
              </div>
              <button className="sidebar-logout" onClick={logout} title="Sign out">
                <i className="fas fa-sign-out-alt"></i>
              </button>
            </div>
          </div>
        </aside>
        <div className="main-content">
          <Outlet />
        </div>
      </div>
    </>
  );
}
