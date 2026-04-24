import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function IntegrationPage({ showToast }) {
  const [provider, setProvider] = useState('');
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [settings, setSettings] = useState({});
  const [apiKeys, setApiKeys] = useState([]);
  const [newKeyName, setNewKeyName] = useState('');

  useEffect(() => {
    loadSettings();
    loadApiKeys();
  }, []);

  const loadSettings = async () => {
    try {
      const data = await apiRequest('/admin/settings/');
      const map = {};
      data.forEach(s => { map[s.key] = s.value; });
      setSettings(map);
      setProvider(map.llm_provider || 'simulation');
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const loadApiKeys = async () => {
    try {
      const data = await apiRequest('/admin/tools/api-keys');
      setApiKeys(Array.isArray(data) ? data : []);
    } catch { }
  };

  const updateSetting = async (key, value) => {
    try {
      await apiRequest(`/admin/settings/${key}`, { method: 'PUT', body: JSON.stringify({ value }) });
      setSettings(prev => ({ ...prev, [key]: value }));
      showToast?.(`${key} updated`, 'success');
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const testConnection = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const data = await apiRequest('/admin/settings/test-llm', { method: 'POST' });
      setTestResult(data);
      showToast?.(data.status === 'ok' ? 'Connection successful!' : 'Connection failed', data.status === 'ok' ? 'success' : 'error');
    } catch (e) {
      setTestResult({ status: 'error', error: e.message });
      showToast?.(e.message, 'error');
    } finally {
      setTesting(false);
    }
  };

  const generateKey = async () => {
    if (!newKeyName.trim()) { showToast?.('Enter a key name', 'error'); return; }
    try {
      const data = await apiRequest('/admin/tools/api-keys/generate', {
        method: 'POST',
        body: JSON.stringify({ name: newKeyName.trim() }),
      });
      showToast?.('API key generated — copy it now!', 'success');
      setNewKeyName('');
      alert(`Your new API key:\n\n${data.key}\n\nCopy it now — it won't be shown again.`);
      loadApiKeys();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const revokeKey = async (id) => {
    if (!confirm('Revoke this API key?')) return;
    try {
      await apiRequest(`/admin/tools/api-keys/${id}`, { method: 'DELETE' });
      showToast?.('Key revoked', 'success');
      loadApiKeys();
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const providers = [
    { id: 'simulation', label: 'Simulation', icon: 'fa-flask' },
    { id: 'huggingface', label: 'HuggingFace', icon: 'fa-brain' },
    { id: 'deepseek', label: 'DeepSeek', icon: 'fa-bolt' },
    { id: 'openai', label: 'OpenAI', icon: 'fa-robot' },
    { id: 'ollama', label: 'Ollama', icon: 'fa-server' },
  ];

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">LLM Integration</h1>
      </div>
      <div className="page-body">
        {/* Provider Selector */}
        <div className="card mb-6">
          <div className="card-header">
            <span className="card-title"><i className="fas fa-cogs" style={{ color: 'var(--brand-primary)' }}></i> LLM Provider</span>
          </div>
          <div className="card-body">
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))', gap: 10 }}>
              {providers.map(p => (
                <button key={p.id}
                  className={`prompt-mode-btn ${provider === p.id ? 'active' : ''}`}
                  onClick={() => { setProvider(p.id); updateSetting('llm_provider', p.id); }}
                  style={{ textAlign: 'center', padding: 16 }}
                >
                  <i className={`fas ${p.icon}`} style={{ fontSize: 20, color: 'var(--brand-primary)', display: 'block', marginBottom: 6 }}></i>
                  <span style={{ fontWeight: 700, fontSize: 13 }}>{p.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Provider-specific Config */}
        <div className="grid-2 mb-6">
          <div className="card">
            <div className="card-header">
              <span className="card-title"><i className="fas fa-key" style={{ color: 'var(--yellow)' }}></i> Credentials</span>
            </div>
            <div className="card-body">
              {provider === 'deepseek' && (
                <CredField label="DeepSeek API Key" settingKey="deepseek_api_key" value={settings.deepseek_api_key || ''} onSave={updateSetting} />
              )}
              {provider === 'huggingface' && (
                <CredField label="HuggingFace Token" settingKey="huggingface_api_key" value={settings.huggingface_api_key || ''} onSave={updateSetting} />
              )}
              {provider === 'openai' && (
                <CredField label="OpenAI API Key" settingKey="openai_api_key" value={settings.openai_api_key || ''} onSave={updateSetting} />
              )}
              {provider === 'ollama' && (
                <>
                  <CredField label="Ollama URL" settingKey="ollama_url" value={settings.ollama_url || ''} onSave={updateSetting} />
                  <CredField label="Ollama Model" settingKey="ollama_model" value={settings.ollama_model || ''} onSave={updateSetting} />
                </>
              )}
              {provider === 'simulation' && (
                <div className="text-sm text-muted" style={{ padding: 16 }}>
                  <i className="fas fa-info-circle"></i> Simulation mode requires no credentials. Responses are generated locally.
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <span className="card-title"><i className="fas fa-stethoscope" style={{ color: 'var(--green)' }}></i> Connection Test</span>
            </div>
            <div className="card-body">
              <button className="btn btn-primary mb-4" onClick={testConnection} disabled={testing} style={{ width: '100%' }}>
                {testing ? <><div className="loading-spinner" style={{ width: 14, height: 14, borderWidth: 2 }}></div> Testing...</> : <><i className="fas fa-play"></i> Test Connection</>}
              </button>
              {testResult && (
                <div style={{ padding: 12, borderRadius: 8, background: testResult.status === 'ok' ? 'var(--green-light)' : 'var(--red-light)', fontSize: 13 }}>
                  <div style={{ fontWeight: 700, marginBottom: 4, color: testResult.status === 'ok' ? '#065f46' : '#991b1b' }}>
                    {testResult.status === 'ok' ? '✓ Connected' : '✗ Failed'} — {testResult.duration_ms}ms
                  </div>
                  {testResult.preview && <div style={{ color: 'var(--text-secondary)' }}>{testResult.preview.substring(0, 200)}</div>}
                  {testResult.error && <div style={{ color: '#991b1b' }}>{testResult.error}</div>}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* API Keys */}
        <div className="card">
          <div className="card-header">
            <span className="card-title"><i className="fas fa-shield-alt" style={{ color: 'var(--purple)' }}></i> API Keys</span>
          </div>
          <div className="card-body">
            <div className="flex gap-2 mb-4">
              <input className="form-input" placeholder="Key name (e.g. Production)" value={newKeyName} onChange={e => setNewKeyName(e.target.value)} />
              <button className="btn btn-primary" onClick={generateKey}><i className="fas fa-plus"></i> Generate</button>
            </div>
            {apiKeys.length > 0 && (
              <div className="table-wrapper">
                <table>
                  <thead><tr><th>Name</th><th>Prefix</th><th>Status</th><th style={{ textAlign: 'right' }}>Actions</th></tr></thead>
                  <tbody>
                    {apiKeys.map(key => (
                      <tr key={key.id}>
                        <td style={{ fontWeight: 600 }}>{key.name}</td>
                        <td className="font-mono text-sm">{key.key_prefix}...</td>
                        <td><span className={`badge ${key.is_active ? 'badge-green' : 'badge-red'}`}>{key.is_active ? 'Active' : 'Revoked'}</span></td>
                        <td style={{ textAlign: 'right' }}>
                          <button className="btn btn-sm btn-danger" onClick={() => revokeKey(key.id)}><i className="fas fa-ban"></i> Revoke</button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}

function CredField({ label, settingKey, value, onSave }) {
  const [val, setVal] = useState(value);
  useEffect(() => setVal(value), [value]);
  return (
    <div className="form-group">
      <label className="form-label">{label}</label>
      <div className="flex gap-2">
        <input type="password" className="form-input font-mono" value={val} onChange={e => setVal(e.target.value)} />
        <button className="btn btn-sm btn-primary" onClick={() => onSave(settingKey, val)}><i className="fas fa-save"></i></button>
      </div>
    </div>
  );
}
