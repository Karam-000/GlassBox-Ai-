import { useState, useEffect, useRef } from 'react';
import { apiRequest, formatDate } from '../api/client';

export default function DocumentsPage({ showToast }) {
  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const fileInput = useRef(null);

  const loadDocs = async () => {
    try {
      const data = await apiRequest('/admin/documents/');
      setDocs(Array.isArray(data) ? data : []);
    } catch (e) {
      showToast?.(e.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadDocs(); }, []);

  const handleUpload = async () => {
    const files = fileInput.current?.files;
    if (!files?.length) { showToast?.('Select files first', 'error'); return; }

    setUploading(true);
    const formData = new FormData();
    for (const file of files) formData.append('files', file);

    try {
      await apiRequest('/admin/documents/', {
        method: 'POST',
        body: formData,
      });
      showToast?.(`${files.length} file(s) uploaded`, 'success');
      fileInput.current.value = '';
      loadDocs();
    } catch (e) {
      showToast?.(e.message, 'error');
    } finally {
      setUploading(false);
    }
  };

  const deleteDoc = async (id) => {
    if (!confirm('Delete this document and all embeddings?')) return;
    try {
      await apiRequest(`/admin/documents/${id}`, { method: 'DELETE' });
      showToast?.('Document deleted', 'success');
      setDocs(prev => prev.filter(d => d.id !== id));
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  const reprocessDoc = async (id) => {
    try {
      await apiRequest(`/admin/documents/${id}/reprocess`, { method: 'POST' });
      showToast?.('Reprocessing started', 'success');
    } catch (e) {
      showToast?.(e.message, 'error');
    }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Documents</h1>
        <div className="flex gap-2">
          <input type="file" ref={fileInput} multiple accept=".pdf,.doc,.docx,.txt" style={{ display: 'none' }} />
          <button className="btn btn-secondary" onClick={() => fileInput.current?.click()}>
            <i className="fas fa-paperclip"></i> Select Files
          </button>
          <button className="btn btn-primary" onClick={handleUpload} disabled={uploading}>
            {uploading ? <div className="loading-spinner" style={{ width: 14, height: 14, borderWidth: 2 }}></div> : <><i className="fas fa-upload"></i> Upload</>}
          </button>
        </div>
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading documents...</span></div>
        ) : docs.length === 0 ? (
          <div className="empty-state">
            <i className="fas fa-folder-open"></i>
            <h3>No documents yet</h3>
            <p>Upload PDF, DOC, DOCX, or TXT files to build your knowledge base</p>
          </div>
        ) : (
          <div className="card">
            <div className="card-body" style={{ padding: 0 }}>
              <div className="table-wrapper">
                <table>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Uploaded</th>
                      <th style={{ textAlign: 'right' }}>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {docs.map(doc => (
                      <tr key={doc.id}>
                        <td>
                          <div className="flex items-center gap-2">
                            <i className="fas fa-file-alt" style={{ color: 'var(--brand-primary)' }}></i>
                            <span style={{ fontWeight: 600 }}>{doc.title}</span>
                          </div>
                        </td>
                        <td className="text-muted text-sm">{formatDate(doc.created_at)}</td>
                        <td style={{ textAlign: 'right' }}>
                          <div className="flex gap-2" style={{ justifyContent: 'flex-end' }}>
                            <button className="btn btn-sm btn-secondary" onClick={() => reprocessDoc(doc.id)}>
                              <i className="fas fa-sync-alt"></i> Reprocess
                            </button>
                            <button className="btn btn-sm btn-danger" onClick={() => deleteDoc(doc.id)}>
                              <i className="fas fa-trash"></i>
                            </button>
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
      </div>
    </>
  );
}
