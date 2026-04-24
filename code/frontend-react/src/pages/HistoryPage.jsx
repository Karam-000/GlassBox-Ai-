import { useState, useEffect } from 'react';
import { apiRequest, formatBytes } from '../api/client';

export default function HistoryPage({ showToast }) {
  const [stats, setStats] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    try {
      const [statsData, historyData] = await Promise.all([
        apiRequest('/admin/history/stats').catch(() => ({})),
        apiRequest('/admin/history/').catch(() => []),
      ]);
      setStats(statsData);
      setConversations(Array.isArray(historyData) ? historyData : []);
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, []);

  const clearAll = async () => {
    if (!confirm('Delete ALL chat history? This cannot be undone.')) return;
    try {
      await apiRequest('/admin/history/', { method: 'DELETE' });
      showToast?.('History cleared', 'success');
      load();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const deleteConvo = async (convId) => {
    try {
      await apiRequest(`/admin/history/${convId}`, { method: 'DELETE' });
      showToast?.('Conversation deleted', 'success');
      setConversations(prev => prev.filter(c => c.conversation_id !== convId));
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Chat History</h1>
        <button className="btn btn-danger" onClick={clearAll}><i className="fas fa-trash-alt"></i> Clear All</button>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading history...</span></div>
        ) : (
          <>
            <div className="stats-grid mb-6">
              <div className="stat-card">
                <div className="stat-icon" style={{ background: '#eff6ff', color: 'var(--brand-primary)' }}><i className="fas fa-comment-alt"></i></div>
                <div className="stat-label">Total Messages</div>
                <div className="stat-value">{stats?.total_messages || 0}</div>
              </div>
              <div className="stat-card">
                <div className="stat-icon" style={{ background: 'var(--green-light)', color: 'var(--green)' }}><i className="fas fa-hdd"></i></div>
                <div className="stat-label">Storage Used</div>
                <div className="stat-value">{formatBytes(stats?.total_bytes || 0)}</div>
              </div>
              <div className="stat-card">
                <div className="stat-icon" style={{ background: 'var(--purple-light)', color: 'var(--purple)' }}><i className="fas fa-comments"></i></div>
                <div className="stat-label">Conversations</div>
                <div className="stat-value">{conversations.length}</div>
              </div>
            </div>

            {conversations.length === 0 ? (
              <div className="empty-state">
                <i className="fas fa-history"></i>
                <h3>No history yet</h3>
                <p>Conversations will appear here after using the RAG pipeline</p>
              </div>
            ) : (
              <div className="card">
                <div className="card-body" style={{ padding: 0 }}>
                  <div className="table-wrapper">
                    <table>
                      <thead><tr><th>Conversation</th><th>Messages</th><th>Last Active</th><th style={{ textAlign: 'right' }}>Actions</th></tr></thead>
                      <tbody>
                        {conversations.map((c, i) => (
                          <tr key={i}>
                            <td className="font-mono text-sm" style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis' }}>
                              {c.conversation_id?.substring(0, 8)}...
                            </td>
                            <td><span className="badge badge-blue">{c.message_count || c.messages?.length || '?'}</span></td>
                            <td className="text-muted text-sm">{c.last_timestamp ? new Date(c.last_timestamp).toLocaleString() : '—'}</td>
                            <td style={{ textAlign: 'right' }}>
                              <button className="btn btn-sm btn-danger" onClick={() => deleteConvo(c.conversation_id)}>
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
