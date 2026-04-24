import { useState, useEffect } from 'react';
import { apiRequest, formatBytes } from '../api/client';

export default function CachePage({ showToast }) {
  const [cacheData, setCacheData] = useState(null);
  const [loading, setLoading] = useState(true);

  const loadCache = async () => {
    try {
      const data = await apiRequest('/admin/cache/');
      setCacheData(data);
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoading(false); }
  };

  useEffect(() => { loadCache(); }, []);

  const clearCache = async () => {
    if (!confirm('Clear ALL cached responses?')) return;
    try {
      await apiRequest('/admin/cache/', { method: 'DELETE' });
      showToast?.('Cache cleared', 'success');
      loadCache();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const deleteEntry = async (key) => {
    try {
      await apiRequest(`/admin/cache/${encodeURIComponent(key)}`, { method: 'DELETE' });
      showToast?.('Entry deleted', 'success');
      loadCache();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const stats = cacheData?.stats || {};
  const entries = cacheData?.entries || [];

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Semantic Cache</h1>
        <button className="btn btn-danger" onClick={clearCache}><i className="fas fa-trash-alt"></i> Clear All</button>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading cache...</span></div>
        ) : (
          <>
            <div className="stats-grid mb-6">
              <StatCard icon="fa-memory" bg="var(--brand-primary)" light="#eff6ff" label="Total Entries" value={stats.total_entries || 0} />
              <StatCard icon="fa-bolt" bg="var(--green)" light="var(--green-light)" label="Total Hits" value={stats.total_hits || 0} />
              <StatCard icon="fa-hdd" bg="var(--orange)" light="var(--orange-light)" label="Storage" value={formatBytes(stats.total_bytes || 0)} />
            </div>

            {entries.length === 0 ? (
              <div className="empty-state">
                <i className="fas fa-memory"></i>
                <h3>Cache is empty</h3>
                <p>Run RAG queries to populate the semantic cache</p>
              </div>
            ) : (
              <div className="card">
                <div className="card-body" style={{ padding: 0 }}>
                  <div className="table-wrapper">
                    <table>
                      <thead><tr><th>Query</th><th>Hits</th><th style={{ textAlign: 'right' }}>Actions</th></tr></thead>
                      <tbody>
                        {entries.map((entry, i) => (
                          <tr key={i}>
                            <td style={{ maxWidth: 400, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{entry.text || entry.key}</td>
                            <td><span className="badge badge-green">{entry.hits || 0}</span></td>
                            <td style={{ textAlign: 'right' }}>
                              <button className="btn btn-sm btn-danger" onClick={() => deleteEntry(entry.key)}>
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
