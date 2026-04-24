import { useState, useEffect, useRef } from 'react';
import { apiRequest } from '../api/client';

const PROMPT_MODES = [
  { id: 'friendly', icon: 'fa-smile', title: 'Friendly', desc: 'Conversational and helpful' },
  { id: 'strict', icon: 'fa-gavel', title: 'Strict', desc: 'Data-only, no hallucination' },
  { id: 'analysis', icon: 'fa-chart-bar', title: 'Analysis', desc: 'Deep analytical responses' },
];

const PIPELINE_STEPS = [
  { id: 'query', icon: 'fa-search', label: 'Query', color: 'var(--brand-primary)', bg: '#eff6ff' },
  { id: 'cache', icon: 'fa-memory', label: 'Cache', color: 'var(--yellow)', bg: 'var(--yellow-light)' },
  { id: 'retrieval', icon: 'fa-database', label: 'Retrieval', color: 'var(--purple)', bg: 'var(--purple-light)' },
  { id: 'tools', icon: 'fa-plug', label: 'Tools', color: 'var(--orange)', bg: 'var(--orange-light)' },
  { id: 'context', icon: 'fa-layer-group', label: 'Context', color: 'var(--cyan)', bg: 'var(--cyan-light)' },
  { id: 'llm', icon: 'fa-brain', label: 'LLM', color: 'var(--green)', bg: 'var(--green-light)' },
];

export default function RagPage({ showToast }) {
  const [message, setMessage] = useState('');
  const [activeMode, setActiveMode] = useState('friendly');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [activeStep, setActiveStep] = useState(-1);
  const [visibleNodes, setVisibleNodes] = useState([]);

  // Load current prompt mode from backend
  useEffect(() => {
    apiRequest('/admin/settings/').then(settings => {
      const mode = settings.find(s => s.key === 'prompt_mode');
      if (mode) setActiveMode(mode.value);
    }).catch(() => {});
  }, []);

  const selectMode = async (modeId) => {
    setActiveMode(modeId);
    try {
      await apiRequest(`/admin/settings/prompt_mode`, {
        method: 'PUT',
        body: JSON.stringify({ value: modeId }),
      });
      showToast?.(`Prompt mode → ${modeId}`, 'success');
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  const animatePipeline = (data) => {
    const steps = PIPELINE_STEPS.length;
    setVisibleNodes([]);
    for (let i = 0; i < steps; i++) {
      setTimeout(() => {
        setActiveStep(i);
        setVisibleNodes(prev => [...prev, i]);
      }, i * 350);
    }
    setTimeout(() => setActiveStep(-1), steps * 350 + 500);
  };

  const sendMessage = async () => {
    if (!message.trim() || loading) return;
    setLoading(true);
    setResult(null);
    setVisibleNodes([]);
    setActiveStep(0);

    try {
      const data = await apiRequest('/admin/rag/', {
        method: 'POST',
        body: JSON.stringify({ message: message.trim() }),
      });
      setResult(data);
      animatePipeline(data);
      showToast?.(`Response in ${data.total_ms}ms`, 'success');
    } catch (e) {
      showToast?.(e.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">RAG Pipeline Simulator</h1>
      </div>
      <div className="page-body">
        {/* Prompt Mode Selector */}
        <div className="mb-6">
          <div className="text-sm text-muted mb-4" style={{ fontWeight: 600 }}>Prompt Personality</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
            {PROMPT_MODES.map(mode => (
              <button
                key={mode.id}
                className={`prompt-mode-btn ${activeMode === mode.id ? 'active' : ''}`}
                onClick={() => selectMode(mode.id)}
              >
                <div className="flex items-center gap-2 mb-4">
                  <i className={`fas ${mode.icon}`} style={{ color: 'var(--brand-primary)' }}></i>
                  <span style={{ fontWeight: 700, fontSize: 14 }}>{mode.title}</span>
                </div>
                <div className="text-xs text-muted">{mode.desc}</div>
              </button>
            ))}
          </div>
        </div>

        {/* Query Input */}
        <div className="card mb-6">
          <div className="card-header">
            <span className="card-title"><i className="fas fa-paper-plane" style={{ color: 'var(--brand-primary)' }}></i> Query</span>
          </div>
          <div className="card-body">
            <div className="flex gap-2">
              <input
                type="text"
                className="form-input"
                placeholder="Ask anything about your knowledge base..."
                value={message}
                onChange={e => setMessage(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && sendMessage()}
                disabled={loading}
              />
              <button className="btn btn-primary" onClick={sendMessage} disabled={loading} style={{ minWidth: 100 }}>
                {loading ? <div className="loading-spinner" style={{ width: 16, height: 16, borderWidth: 2 }}></div> : <><i className="fas fa-bolt"></i> Run</>}
              </button>
            </div>
          </div>
        </div>

        {/* Pipeline Visualization */}
        {(loading || result) && (
          <div className="card mb-6">
            <div className="card-header">
              <span className="card-title"><i className="fas fa-project-diagram" style={{ color: 'var(--purple)' }}></i> Pipeline Flow</span>
              {result && <span className="badge badge-green">{result.total_ms}ms</span>}
            </div>
            <div className="card-body">
              <div className="pipeline-flow">
                {PIPELINE_STEPS.map((step, i) => (
                  <div key={step.id} style={{ display: 'flex', alignItems: 'flex-start' }}>
                    <div className={`pipeline-node ${visibleNodes.includes(i) ? 'visible' : ''}`}>
                      <div className={`pipeline-icon ${activeStep === i ? 'active' : ''}`} style={{ background: step.bg, color: step.color }}>
                        <i className={`fas ${step.icon}`}></i>
                      </div>
                      <div className="pipeline-label">{step.label}</div>
                      <div className="pipeline-meta">
                        {result && step.id === 'retrieval' && `${result.retrieved_chunks?.length || 0} chunks`}
                        {result && step.id === 'tools' && `${result.tool_calls?.length || 0} calls`}
                        {result && step.id === 'llm' && `${result.llm_ms || 0}ms`}
                        {result && step.id === 'cache' && (result.from_cache ? '✓ Hit' : '✗ Miss')}
                      </div>
                    </div>
                    {i < PIPELINE_STEPS.length - 1 && (
                      <div className={`pipeline-arrow ${visibleNodes.includes(i) ? 'visible' : ''}`}>
                        <i className="fas fa-chevron-right"></i>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Results */}
        {result && (
          <div className="grid-2">
            {/* AI Response */}
            <div className="card">
              <div className="card-header">
                <span className="card-title"><i className="fas fa-robot" style={{ color: 'var(--green)' }}></i> AI Response</span>
                {result.from_cache && <span className="badge badge-yellow"><i className="fas fa-bolt"></i> Cached ({(result.cache_similarity * 100).toFixed(0)}%)</span>}
              </div>
              <div className="card-body">
                <div style={{ whiteSpace: 'pre-wrap', lineHeight: 1.7, fontSize: 14, color: 'var(--text-secondary)' }}
                  dangerouslySetInnerHTML={{ __html: formatResponse(result.ai_response) }} />
              </div>
            </div>

            {/* Retrieved Chunks */}
            <div className="card">
              <div className="card-header">
                <span className="card-title"><i className="fas fa-search" style={{ color: 'var(--purple)' }}></i> Retrieved Chunks</span>
                <span className="badge badge-blue">{result.retrieved_chunks?.length || 0}</span>
              </div>
              <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {result.retrieved_chunks?.length > 0 ? result.retrieved_chunks.map((chunk, i) => (
                  <div key={i} className="chunk-card">
                    <div className="chunk-header">
                      <span className="chunk-filename" title={chunk.filename}>{chunk.filename}</span>
                      <span className="chunk-score">{(chunk.score * 100).toFixed(1)}%</span>
                    </div>
                    <div className="chunk-content">{chunk.content}</div>
                  </div>
                )) : (
                  <div className="empty-state">
                    <i className="fas fa-folder-open"></i>
                    <h3>No chunks retrieved</h3>
                    <p>Upload documents to your knowledge base first</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Timing & Cost */}
        {result && (
          <div className="card mt-4">
            <div className="card-header">
              <span className="card-title"><i className="fas fa-tachometer-alt" style={{ color: 'var(--cyan)' }}></i> Performance</span>
            </div>
            <div className="card-body">
              <div className="stats-grid" style={{ marginBottom: 0 }}>
                <MiniStat label="Retrieval" value={`${result.retrieval_ms}ms`} />
                <MiniStat label="Tools" value={`${result.tools_ms}ms`} />
                <MiniStat label="Context" value={`${result.context_ms}ms`} />
                <MiniStat label="LLM" value={`${result.llm_ms}ms`} />
                <MiniStat label="Tokens" value={result.token_count} />
                <MiniStat label="Cost" value={`$${result.cost_usd?.toFixed(6)}`} />
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
}

function MiniStat({ label, value }) {
  return (
    <div style={{ textAlign: 'center' }}>
      <div className="text-xs text-muted" style={{ marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--text-primary)' }}>{value}</div>
    </div>
  );
}

function formatResponse(text) {
  if (!text) return '';
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\*(.*?)\*/g, '<em>$1</em>')
    .replace(/\n/g, '<br>');
}
