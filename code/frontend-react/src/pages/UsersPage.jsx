import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function UsersPage({ showToast }) {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({ email: '', password: '', full_name: '', role: 'admin' });

  const loadUsers = async () => {
    try {
      const data = await apiRequest('/admin/users/');
      setUsers(Array.isArray(data) ? data : []);
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoading(false); }
  };

  useEffect(() => { loadUsers(); }, []);

  const createUser = async () => {
    if (!form.email || !form.password) { showToast?.('Email and password required', 'error'); return; }
    try {
      await apiRequest('/admin/users/', {
        method: 'POST',
        body: JSON.stringify(form),
      });
      showToast?.('User created', 'success');
      setShowModal(false);
      setForm({ email: '', password: '', full_name: '', role: 'admin' });
      loadUsers();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const resetPassword = async (userId) => {
    const newPw = prompt('Enter new password (min 6 chars):');
    if (!newPw || newPw.length < 6) { showToast?.('Password must be at least 6 characters', 'error'); return; }
    try {
      await apiRequest(`/admin/users/${userId}/reset-password`, {
        method: 'POST',
        body: JSON.stringify({ new_password: newPw }),
      });
      showToast?.('Password reset', 'success');
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">User Management</h1>
        <button className="btn btn-primary" onClick={() => setShowModal(true)}><i className="fas fa-user-plus"></i> Add User</button>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading users...</span></div>
        ) : (
          <div className="card">
            <div className="card-body" style={{ padding: 0 }}>
              <div className="table-wrapper">
                <table>
                  <thead><tr><th>Email</th><th>Name</th><th>Role</th><th>Status</th><th style={{ textAlign: 'right' }}>Actions</th></tr></thead>
                  <tbody>
                    {users.map(u => (
                      <tr key={u.id}>
                        <td style={{ fontWeight: 600 }}>{u.email}</td>
                        <td className="text-muted">{u.full_name || '—'}</td>
                        <td><span className="badge badge-purple">{u.role}</span></td>
                        <td><span className={`badge ${u.is_active ? 'badge-green' : 'badge-red'}`}>{u.is_active ? 'Active' : 'Inactive'}</span></td>
                        <td style={{ textAlign: 'right' }}>
                          <button className="btn btn-sm btn-secondary" onClick={() => resetPassword(u.id)}>
                            <i className="fas fa-key"></i> Reset Password
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {/* Modal */}
        <div className={`modal-overlay ${showModal ? 'open' : ''}`} onClick={e => e.target === e.currentTarget && setShowModal(false)}>
          <div className="modal">
            <div className="modal-header">
              <h3 className="modal-title">Create User</h3>
              <button className="modal-close" onClick={() => setShowModal(false)}><i className="fas fa-times"></i></button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label className="form-label">Email</label>
                <input className="form-input" type="email" value={form.email} onChange={e => setForm(prev => ({ ...prev, email: e.target.value }))} />
              </div>
              <div className="form-group">
                <label className="form-label">Full Name</label>
                <input className="form-input" value={form.full_name} onChange={e => setForm(prev => ({ ...prev, full_name: e.target.value }))} />
              </div>
              <div className="form-group">
                <label className="form-label">Password</label>
                <input className="form-input" type="password" value={form.password} onChange={e => setForm(prev => ({ ...prev, password: e.target.value }))} />
              </div>
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={createUser}><i className="fas fa-check"></i> Create</button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
