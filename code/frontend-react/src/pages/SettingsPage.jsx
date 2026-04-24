import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function SettingsPage({ showToast }) {
  const [settings, setSettings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [values, setValues] = useState({});

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      const data = await apiRequest('/admin/settings/');
      setSettings(data);
      const map = {};
      data.forEach(s => { map[s.key] = s.value; });
      setValues(map);
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoading(false); }
  };

  const saveSetting = async (key) => {
    try {
      await apiRequest(`/admin/settings/${key}`, {
        method: 'PUT',
        body: JSON.stringify({ value: String(values[key]) }),
      });
      showToast?.(`${key} updated`, 'success');
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  const updateValue = (key, val) => {
    setValues(prev => ({ ...prev, [key]: val }));
  };

  // Group settings by category
  const groups = {
    'RAG Pipeline': ['chunk_size', 'chunk_overlap', 'max_retrieved_chunks', 'min_similarity_score'],
    'Cache': ['semantic_cache_min_similarity'],
    'LLM Configuration': ['llm_provider', 'llm_temperature', 'llm_max_tokens', 'prompt_mode'],
    'Storage': ['max_chat_history_storage_mb'],
    'Credentials': ['deepseek_api_key', 'huggingface_api_key', 'openai_api_key', 'ollama_url', 'ollama_model'],
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Settings</h1>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading settings...</span></div>
        ) : (
          Object.entries(groups).map(([group, keys]) => {
            const groupSettings = settings.filter(s => keys.includes(s.key));
            if (groupSettings.length === 0) return null;
            return (
              <div className="card mb-6" key={group}>
                <div className="card-header">
                  <span className="card-title">
                    <i className={`fas ${group === 'RAG Pipeline' ? 'fa-brain' : group === 'Cache' ? 'fa-memory' : group === 'LLM Configuration' ? 'fa-cogs' : group === 'Credentials' ? 'fa-key' : 'fa-hdd'}`}
                      style={{ color: 'var(--brand-primary)' }}></i>
                    {group}
                  </span>
                </div>
                <div className="card-body">
                  {groupSettings.map(s => (
                    <SettingRow
                      key={s.key}
                      setting={s}
                      value={values[s.key] ?? s.value}
                      onChange={val => updateValue(s.key, val)}
                      onSave={() => saveSetting(s.key)}
                    />
                  ))}
                </div>
              </div>
            );
          })
        )}
      </div>
    </>
  );
}

function SettingRow({ setting, value, onChange, onSave }) {
  const isRange = setting.value_type === 'float' && (
    setting.key.includes('similarity') || setting.key.includes('temperature')
  );
  const isSelect = setting.key === 'llm_provider' || setting.key === 'prompt_mode';
  const isSecret = setting.key.includes('api_key');

  return (
    <div className="form-group" style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: 16, alignItems: 'center' }}>
      <div>
        <div style={{ fontWeight: 600, fontSize: 13, color: 'var(--text-primary)' }}>{setting.key}</div>
        <div className="form-hint">{setting.description}</div>
      </div>
      <div>
        {isSelect && setting.key === 'llm_provider' ? (
          <select className="form-select" value={value} onChange={e => onChange(e.target.value)}>
            <option value="simulation">Simulation</option>
            <option value="huggingface">HuggingFace</option>
            <option value="deepseek">DeepSeek</option>
            <option value="openai">OpenAI</option>
            <option value="ollama">Ollama</option>
          </select>
        ) : isSelect && setting.key === 'prompt_mode' ? (
          <select className="form-select" value={value} onChange={e => onChange(e.target.value)}>
            <option value="friendly">Friendly</option>
            <option value="strict">Strict</option>
            <option value="analysis">Analysis</option>
          </select>
        ) : isRange ? (
          <div className="flex items-center gap-2">
            <input
              type="range" className="form-range"
              min="0" max="1" step="0.01"
              value={value}
              onChange={e => onChange(e.target.value)}
              style={{ flex: 1 }}
            />
            <span className="font-mono text-sm" style={{ minWidth: 40, textAlign: 'right' }}>{parseFloat(value).toFixed(2)}</span>
          </div>
        ) : (
          <input
            type={isSecret ? 'password' : setting.value_type === 'int' ? 'number' : 'text'}
            className="form-input"
            value={value}
            onChange={e => onChange(e.target.value)}
          />
        )}
      </div>
      <button className="btn btn-sm btn-primary" onClick={onSave}><i className="fas fa-save"></i></button>
    </div>
  );
}
