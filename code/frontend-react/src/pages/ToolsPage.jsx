import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function ToolsPage({ showToast }) {
  const [tools, setTools] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editTool, setEditTool] = useState(null);
  const [form, setForm] = useState({ name: '', description: '', url: '', method: 'GET', headers: '{}', parameters: '{}', sample_json_template: '' });

  const loadTools = async () => {
    try {
      const data = await apiRequest('/admin/tools/');
      setTools(Array.isArray(data) ? data : []);
    } catch (e) {
      showToast?.(e.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadTools(); }, []);

  const openAdd = () => {
    setEditTool(null);
    setForm({ name: '', description: '', url: '', method: 'GET', headers: '{}', parameters: '{}', sample_json_template: '' });
    setShowModal(true);
  };

  const openEdit = (tool) => {
    setEditTool(tool);
    setForm({
      name: tool.name,
      description: tool.description,
      url: tool.url,
      method: tool.method || 'GET',
      headers: JSON.stringify(tool.headers || {}, null, 2),
      parameters: JSON.stringify(tool.parameters || {}, null, 2),
      sample_json_template: tool.sample_json_template || '',
    });
    setShowModal(true);
  };

  const saveTool = async () => {
    try {
      const payload = {
        name: form.name,
        description: form.description,
        url: form.url,
        method: form.method,
        headers: JSON.parse(form.headers || '{}'),
        parameters: JSON.parse(form.parameters || '{}'),
        sample_json_template: form.sample_json_template || null,
      };
      if (editTool) {
        await apiRequest(`/admin/tools/${editTool.id}`, { method: 'PUT', body: JSON.stringify(payload) });
        showToast?.('Tool updated', 'success');
      } else {
        await apiRequest('/admin/tools/', { method: 'POST', body: JSON.stringify(payload) });
        showToast?.('Tool created', 'success');
      }
      setShowModal(false);
      loadTools();
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  const deleteTool = async (id) => {
    if (!confirm('Delete this tool?')) return;
    try {
      await apiRequest(`/admin/tools/${id}`, { method: 'DELETE' });
      showToast?.('Tool deleted', 'success');
      setTools(prev => prev.filter(t => t.id !== id));
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  const testTool = async (id) => {
    try {
      const data = await apiRequest(`/admin/tools/${id}/test`, { method: 'POST' });
      showToast?.(`Test: HTTP ${data.status_code || '?'} in ${data.latency_ms || '?'}ms`, data.status_code < 400 ? 'success' : 'error');
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  const updateField = (key, val) => setForm(prev => ({ ...prev, [key]: val }));

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">External Tools</h1>
        <button className="btn btn-primary" onClick={openAdd}><i className="fas fa-plus"></i> Add Tool</button>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading tools...</span></div>
        ) : tools.length === 0 ? (
          <div className="empty-state">
            <i className="fas fa-plug"></i>
            <h3>No tools registered</h3>
            <p>Register external APIs for the RAG pipeline to use</p>
          </div>
        ) : (
          <div className="card">
            <div className="card-body" style={{ padding: 0 }}>
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr><th>Name</th><th>Method</th><th>URL</th><th>Status</th><th style={{ textAlign: 'right' }}>Actions</th></tr>
                  </thead>
                  <tbody>
                    {tools.map(tool => (
                      <tr key={tool.id}>
                        <td style={{ fontWeight: 600 }}>{tool.name}</td>
                        <td><span className="badge badge-blue">{tool.method}</span></td>
                        <td className="text-sm text-muted font-mono" style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{tool.url}</td>
                        <td><span className={`badge ${tool.is_active ? 'badge-green' : 'badge-red'}`}>{tool.is_active ? 'Active' : 'Inactive'}</span></td>
                        <td style={{ textAlign: 'right' }}>
                          <div className="flex gap-2" style={{ justifyContent: 'flex-end' }}>
                            <button className="btn btn-sm btn-secondary" onClick={() => testTool(tool.id)}><i className="fas fa-play"></i></button>
                            <button className="btn btn-sm btn-secondary" onClick={() => openEdit(tool)}><i className="fas fa-edit"></i></button>
                            <button className="btn btn-sm btn-danger" onClick={() => deleteTool(tool.id)}><i className="fas fa-trash"></i></button>
                          </div>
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
              <h3 className="modal-title">{editTool ? 'Edit Tool' : 'Add Tool'}</h3>
              <button className="modal-close" onClick={() => setShowModal(false)}><i className="fas fa-times"></i></button>
            </div>
            <div className="modal-body">
              <div className="form-group">
                <label className="form-label">Name</label>
                <input className="form-input" value={form.name} onChange={e => updateField('name', e.target.value)} placeholder="Weather API" />
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <input className="form-input" value={form.description} onChange={e => updateField('description', e.target.value)} placeholder="Get current weather for a city" />
              </div>
              <div className="form-group">
                <label className="form-label">URL</label>
                <input className="form-input font-mono" value={form.url} onChange={e => updateField('url', e.target.value)} placeholder="https://api.example.com/{city}" />
              </div>
              <div className="form-group">
                <label className="form-label">Method</label>
                <select className="form-select" value={form.method} onChange={e => updateField('method', e.target.value)}>
                  <option>GET</option><option>POST</option><option>PUT</option><option>DELETE</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Headers (JSON)</label>
                <textarea className="form-textarea font-mono" value={form.headers} onChange={e => updateField('headers', e.target.value)} rows="2"></textarea>
              </div>
              <div className="form-group">
                <label className="form-label">Parameters (JSON)</label>
                <textarea className="form-textarea font-mono" value={form.parameters} onChange={e => updateField('parameters', e.target.value)} rows="2"></textarea>
              </div>
              {(form.method === 'POST' || form.method === 'PUT') && (
                <div className="form-group">
                  <label className="form-label">JSON Template</label>
                  <textarea className="form-textarea font-mono" value={form.sample_json_template} onChange={e => updateField('sample_json_template', e.target.value)} rows="3" placeholder='{"query": "{{message}}"}'></textarea>
                </div>
              )}
            </div>
            <div className="modal-footer">
              <button className="btn btn-secondary" onClick={() => setShowModal(false)}>Cancel</button>
              <button className="btn btn-primary" onClick={saveTool}><i className="fas fa-save"></i> Save</button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
