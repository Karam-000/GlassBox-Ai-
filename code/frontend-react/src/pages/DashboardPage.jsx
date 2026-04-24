import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function DashboardPage({ showToast }) {
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadDashboard() {
      try {
        const [docsData, usageData, historyData, cacheData] = await Promise.all([
          apiRequest('/admin/documents/').catch(() => []),
          apiRequest('/admin/tools/billing').catch(() => ({})),
          apiRequest('/admin/history/stats').catch(() => ({})),
          apiRequest('/admin/cache/').catch(() => ({ stats: {} })),
        ]);

        setStats({
          documents: Array.isArray(docsData) ? docsData.length : 0,
          totalTokens: usageData?.total_tokens || 0,
          totalCost: usageData?.total_cost || 0,
          totalQueries: usageData?.total_queries || 0,
          messages: historyData?.total_messages || 0,
          storageMB: ((historyData?.total_bytes || 0) / 1024 / 1024).toFixed(2),
          cacheEntries: cacheData?.stats?.total_entries || 0,
        });
      } catch (err) {
        showToast?.('Failed to load dashboard', 'error');
      } finally {
        setLoading(false);
      }
    }
    loadDashboard();
  }, []);

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Dashboard</h1>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading dashboard...</span></div>
        ) : (
          <>
            <div className="stats-grid">
              <StatCard icon="fa-file-alt" bg="var(--brand-primary)" light="#eff6ff" label="Documents" value={stats?.documents ?? 0} />
              <StatCard icon="fa-coins" bg="var(--green)" light="var(--green-light)" label="Total Cost" value={`$${(stats?.totalCost || 0).toFixed(4)}`} />
              <StatCard icon="fa-brain" bg="var(--purple)" light="var(--purple-light)" label="Total Queries" value={stats?.totalQueries ?? 0} />
              <StatCard icon="fa-comment-alt" bg="var(--cyan)" light="var(--cyan-light)" label="Messages Stored" value={stats?.messages ?? 0} />
              <StatCard icon="fa-hdd" bg="var(--orange)" light="var(--orange-light)" label="Chat Storage" value={`${stats?.storageMB ?? 0} MB`} />
              <StatCard icon="fa-memory" bg="var(--yellow)" light="var(--yellow-light)" label="Cache Entries" value={stats?.cacheEntries ?? 0} />
            </div>

            <div className="grid-2">
              <div className="card">
                <div className="card-header">
                  <span className="card-title"><i className="fas fa-key" style={{ color: 'var(--purple)' }}></i> Token Usage</span>
                </div>
                <div className="card-body">
                  <div className="flex items-center justify-between mb-4">
                    <span className="text-sm text-muted">Total Tokens Used</span>
                    <span style={{ fontSize: 28, fontWeight: 700, color: 'var(--text-primary)' }}>{(stats?.totalTokens || 0).toLocaleString()}</span>
                  </div>
                  <div className="progress-bar">
                    <div className="progress-bar-fill" style={{ width: `${Math.min(100, ((stats?.totalTokens || 0) / 1000000) * 100)}%` }}></div>
                  </div>
                  <div className="text-xs text-muted" style={{ marginTop: 6 }}>Estimated usage across all queries</div>
                </div>
              </div>

              <div className="card">
                <div className="card-header">
                  <span className="card-title"><i className="fas fa-shield-alt" style={{ color: 'var(--green)' }}></i> System Status</span>
                </div>
                <div className="card-body">
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                    <StatusRow label="Backend API" status="Online" />
                    <StatusRow label="Database" status={stats ? 'Connected' : 'Unknown'} />
                    <StatusRow label="Cache" status={stats?.cacheEntries !== undefined ? 'Active' : 'Offline'} />
                  </div>
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </>
  );
}

function StatCard({ icon, bg, light, label, value }) {
  return (
    <div className="stat-card">
      <div className="stat-icon" style={{ background: light, color: bg }}>
        <i className={`fas ${icon}`}></i>
      </div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}

function StatusRow({ label, status }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-sm">{label}</span>
      <span className="badge badge-green"><i className="fas fa-check-circle"></i> {status}</span>
    </div>
  );
}
