import { useState, useEffect } from 'react';
import { apiRequest, formatDate } from '../api/client';

export default function MemoryPage({ showToast }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [newContent, setNewContent] = useState('');
  const [newPinned, setNewPinned] = useState(false);

  const load = async () => {
    try {
      const res = await apiRequest('/admin/memory/');
      setData(res);
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const config = data?.config || { enabled: true, max_entries: 20, max_chars: 200 };
  const entries = data?.entries || [];
  const maxChars = config.max_chars || 200;

  const addMemory = async () => {
    const content = newContent.trim();
    if (content.length < 3) { showToast?.('Memory is too short', 'error'); return; }
    try {
      await apiRequest('/admin/memory/', {
        method: 'POST',
        body: JSON.stringify({ content, is_pinned: newPinned }),
      });
      setNewContent('');
      setNewPinned(false);
      showToast?.('Memory added', 'success');
      load();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const togglePin = async (entry) => {
    try {
      await apiRequest(`/admin/memory/${entry.id}`, {
        method: 'PUT',
        body: JSON.stringify({ is_pinned: !entry.is_pinned }),
      });
      load();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const deleteEntry = async (id) => {
    try {
      await apiRequest(`/admin/memory/${id}`, { method: 'DELETE' });
      showToast?.('Memory deleted', 'success');
      load();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const clearAll = async () => {
    if (!confirm('Delete ALL memories, including pinned ones?')) return;
    try {
      await apiRequest('/admin/memory/', { method: 'DELETE' });
      showToast?.('Memory cleared', 'success');
      load();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Model Memory</h1>
        <button className="btn btn-danger" onClick={clearAll} disabled={entries.length === 0}>
          <i className="fas fa-trash-alt"></i> Clear All
        </button>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading memory...</span></div>
        ) : (
          <>
            <div className="stats-grid mb-6">
              <StatCard icon="fa-lightbulb" bg="var(--brand-primary)" light="#eff6ff" label="Status"
                value={config.enabled ? 'Enabled' : 'Disabled'} />
              <StatCard icon="fa-layer-group" bg="var(--green)" light="var(--green-light)" label="Stored"
                value={`${entries.length} / ${config.max_entries}`} />
              <StatCard icon="fa-text-width" bg="var(--orange)" light="var(--orange-light)" label="Max Chars / Entry"
                value={maxChars} />
            </div>

            {!config.enabled && (
              <div className="card mb-6" style={{ borderLeft: '4px solid var(--orange)' }}>
                <div className="card-body" style={{ fontSize: 13.5, color: 'var(--text-secondary)' }}>
                  <i className="fas fa-info-circle" style={{ marginRight: 8, color: 'var(--orange)' }}></i>
                  Memory is currently <strong>disabled</strong>. The assistant won't read or write memories.
                  Enable it on the <strong>Settings</strong> page (<code>memory_enabled</code>).
                </div>
              </div>
            )}

            <div className="card mb-6">
              <div className="card-header"><h3 className="card-title">Add a Memory</h3></div>
              <div className="card-body">
                <textarea
                  className="form-input"
                  rows={2}
                  maxLength={maxChars}
                  placeholder="e.g. User prefers concise answers and works in the finance domain."
                  value={newContent}
                  onChange={(e) => setNewContent(e.target.value)}
                  style={{ resize: 'vertical', width: '100%' }}
                />
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 10 }}>
                  <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13.5, cursor: 'pointer' }}>
                    <input type="checkbox" checked={newPinned} onChange={(e) => setNewPinned(e.target.checked)} />
                    Pin (protect from auto-eviction)
                  </label>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                    <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{newContent.length}/{maxChars}</span>
                    <button className="btn btn-primary" onClick={addMemory}><i className="fas fa-plus"></i> Add</button>
                  </div>
                </div>
              </div>
            </div>

            {entries.length === 0 ? (
              <div className="empty-state">
                <i className="fas fa-lightbulb"></i>
                <h3>No memories yet</h3>
                <p>The assistant will save durable notes here as it learns, or add one above.</p>
              </div>
            ) : (
              <div className="card">
                <div className="card-body" style={{ padding: 0 }}>
                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>Memory</th><th>Origin</th><th>Saved</th>
                          <th style={{ textAlign: 'right' }}>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {entries.map((entry) => (
                          <tr key={entry.id}>
                            <td style={{ maxWidth: 480 }}>
                              {entry.is_pinned && <i className="fas fa-thumbtack" style={{ color: 'var(--brand-primary)', marginRight: 8 }} title="Pinned"></i>}
                              {entry.content}
                            </td>
                            <td>
                              <span className={`badge ${entry.origin === 'manual' ? 'badge-blue' : 'badge-green'}`}>
                                {entry.origin === 'manual' ? 'Manual' : 'Auto'}
                              </span>
                            </td>
                            <td style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{formatDate(entry.created_at)}</td>
                            <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                              <button className="btn btn-sm btn-secondary" onClick={() => togglePin(entry)} title={entry.is_pinned ? 'Unpin' : 'Pin'}>
                                <i className="fas fa-thumbtack"></i>
                              </button>
                              <button className="btn btn-sm btn-danger" onClick={() => deleteEntry(entry.id)} style={{ marginLeft: 6 }}>
                                <i className="fas fa-trash"></i>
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
          </>
        )}
      </div>
    </>
  );
}

function StatCard({ icon, bg, light, label, value }) {
  return (
    <div className="stat-card">
      <div className="stat-icon" style={{ background: light, color: bg }}><i className={`fas ${icon}`}></i></div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}
