import { useState, useEffect } from 'react';
import { apiRequest } from '../api/client';

export default function DatabasePage({ showToast }) {
  const [tables, setTables] = useState([]);
  const [selectedTable, setSelectedTable] = useState(null);
  const [rows, setRows] = useState([]);
  const [columns, setColumns] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingRows, setLoadingRows] = useState(false);

  useEffect(() => {
    apiRequest('/admin/database/tables')
      .then(data => setTables(Array.isArray(data) ? data : []))
      .catch(e => showToast?.(e.message, 'error'))
      .finally(() => setLoading(false));
  }, []);

  const loadTable = async (name) => {
    setSelectedTable(name);
    setLoadingRows(true);
    try {
      const data = await apiRequest(`/admin/database/tables/${name}/rows`);
      const rowsData = data.rows || data || [];
      setRows(rowsData);
      if (rowsData.length > 0) {
        setColumns(Object.keys(rowsData[0]));
      } else {
        setColumns([]);
      }
    } catch (e) { showToast?.(e.message, 'error'); }
    finally { setLoadingRows(false); }
  };

  const deleteRow = async (pk) => {
    if (!confirm('Delete this record?')) return;
    try {
      await apiRequest(`/admin/database/tables/${selectedTable}/rows/${pk}`, { method: 'DELETE' });
      showToast?.('Record deleted', 'success');
      loadTable(selectedTable);
    } catch (e) { showToast?.(e.message, 'error'); }
  };

  return (
    <>
      <div className="page-header">
        <h1 className="page-title">Database Explorer</h1>
        {selectedTable && <span className="badge badge-blue"><i className="fas fa-table"></i> {selectedTable}</span>}
      </div>
      <div className="page-body">
        {loading ? (
          <div className="loading-container"><div className="loading-spinner"></div><span>Loading tables...</span></div>
        ) : (
          <div style={{ display: 'flex', gap: 24 }}>
            {/* Table List */}
            <div style={{ minWidth: 200 }}>
              <div className="card">
                <div className="card-header"><span className="card-title">Tables</span></div>
                <div className="card-body" style={{ padding: 8 }}>
                  {tables.map(t => (
                    <button
                      key={t.name || t}
                      className={`sidebar-link ${selectedTable === (t.name || t) ? 'active' : ''}`}
                      onClick={() => loadTable(t.name || t)}
                      style={{ width: '100%', background: 'none' }}
                    >
                      <i className="fas fa-table"></i>
                      <span className="sidebar-link-text">{t.name || t}</span>
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Table Data */}
            <div style={{ flex: 1, minWidth: 0 }}>
              {!selectedTable ? (
                <div className="empty-state">
                  <i className="fas fa-database"></i>
                  <h3>Select a table</h3>
                  <p>Choose a table from the sidebar to explore its records</p>
                </div>
              ) : loadingRows ? (
                <div className="loading-container"><div className="loading-spinner"></div><span>Loading records...</span></div>
              ) : rows.length === 0 ? (
                <div className="empty-state">
                  <i className="fas fa-inbox"></i>
                  <h3>Empty table</h3>
                  <p>{selectedTable} has no records</p>
                </div>
              ) : (
                <div className="card">
                  <div className="card-header">
                    <span className="card-title">{selectedTable}</span>
                    <span className="badge badge-blue">{rows.length} records</span>
                  </div>
                  <div className="card-body" style={{ padding: 0 }}>
                    <div className="table-wrapper" style={{ maxHeight: 500, overflowY: 'auto' }}>
                      <table>
                        <thead>
                          <tr>
                            {columns.map(col => <th key={col}>{col}</th>)}
                            <th style={{ textAlign: 'right' }}>Actions</th>
                          </tr>
                        </thead>
                        <tbody>
                          {rows.map((row, i) => (
                            <tr key={i}>
                              {columns.map(col => (
                                <td key={col} className="text-sm" style={{ maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                                  {typeof row[col] === 'object' ? JSON.stringify(row[col]) : String(row[col] ?? '')}
                                </td>
                              ))}
                              <td style={{ textAlign: 'right' }}>
                                <button className="btn btn-sm btn-danger" onClick={() => deleteRow(row.id || row[columns[0]])}>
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
            </div>
          </div>
        )}
      </div>
    </>
  );
}
