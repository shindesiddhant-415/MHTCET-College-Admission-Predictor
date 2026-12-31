import React, { useState, useEffect } from 'react';
import { TrendingUp, Search, AlertCircle } from 'lucide-react';
import { fetchTrends } from '../services/api';

export default function CutoffTrendsTab({ filters, appMode }) {
  const [selectedCategory, setSelectedCategory] = useState('GOPENS');
  const [collegeSearch, setCollegeSearch] = useState('');
  const [branchSearch, setBranchSearch] = useState('');
  const [selectedColleges, setSelectedColleges] = useState([
    'COEP Technological University',
    'Veermata Jijabai Technological Institute(VJTI), Matunga, Mumbai',
    'Pune Institute of Computer Technology'
  ]);
  const [selectedBranches, setSelectedBranches] = useState([
    'Computer Engineering',
    'Computer Science and Engineering',
    'Information Technology'
  ]);
  const [trends, setTrends] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (appMode === 'live') {
      loadTrends();
    }
  }, [selectedCategory, selectedColleges, selectedBranches, appMode]);

  const loadTrends = async () => {
    setLoading(true);
    try {
      const data = await fetchTrends(selectedColleges, selectedBranches, selectedCategory);
      setTrends(data);
    } catch (e) {
      setTrends({ mode: 'unavailable', error: e.message });
    } finally {
      setLoading(false);
    }
  };

  const toggleCollege = (c) => {
    if (selectedColleges.includes(c)) {
      if (selectedColleges.length > 1) {
        setSelectedColleges(selectedColleges.filter((x) => x !== c));
      }
    } else {
      setSelectedColleges([...selectedColleges, c]);
    }
  };

  const toggleBranch = (b) => {
    if (selectedBranches.includes(b)) {
      if (selectedBranches.length > 1) {
        setSelectedBranches(selectedBranches.filter((x) => x !== b));
      }
    } else {
      setSelectedBranches([...selectedBranches, b]);
    }
  };

  const allColleges = filters?.colleges || [];
  const filteredColleges = collegeSearch.trim()
    ? allColleges.filter((c) => {
        const name = (typeof c === 'string' ? c : c.institute_name || '').toLowerCase();
        const code = String(c.institute_code || '');
        const region = (c.region || '').toLowerCase();
        const q = collegeSearch.toLowerCase();
        return name.includes(q) || code.includes(q) || region.includes(q);
      })
    : allColleges.slice(0, 25);

  const allBranches = filters?.branches || [];
  const filteredBranches = branchSearch.trim()
    ? allBranches.filter((b) => b.toLowerCase().includes(branchSearch.toLowerCase()))
    : allBranches.slice(0, 18);

  return (
    <div>
      <div className="card">
        <h3 className="card-title">
          <TrendingUp size={20} color="#00509d" />
          Cutoff Analytics & Historical Progression
        </h3>
        <p className="card-subtitle">
          Inspect exact official CAP cutoffs across {allColleges.length || 403} Maharashtra engineering institutes and {allBranches.length || 126} branches
        </p>

        {/* Filter Controls */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
          <div>
            <label className="form-label">Seat Category</label>
            <select
              className="form-select"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
            >
              {(filters?.categories || ['GOPENS']).map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="form-label">Institutes ({selectedColleges.length} selected)</label>
            <div style={{ position: 'relative', marginBottom: '0.4rem' }}>
              <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#64748b' }} />
              <input
                type="text"
                className="form-input"
                placeholder="Search by code (e.g. 06146), college name, or city..."
                value={collegeSearch}
                onChange={(e) => setCollegeSearch(e.target.value)}
                style={{ paddingLeft: '2rem', fontSize: '0.78rem', paddingTop: '0.35rem', paddingBottom: '0.35rem' }}
              />
            </div>
            <div className="chip-container" style={{ maxHeight: '115px', overflowY: 'auto' }}>
              {filteredColleges.map((col, idx) => {
                const colName = typeof col === 'string' ? col : col?.institute_name || '';
                const colCode = typeof col === 'string' ? '' : String(col?.institute_code || '').padStart(5, '0');
                const colKey = colCode || colName || idx;
                if (!colName) return null;
                return (
                  <button
                    key={colKey}
                    type="button"
                    className={`chip ${selectedColleges.includes(colName) ? 'selected' : ''}`}
                    onClick={() => toggleCollege(colName)}
                  >
                    {colCode ? `${colCode} - ` : ''}{colName.slice(0, 42)}{colName.length > 42 ? '…' : ''}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className="form-label">Branches ({selectedBranches.length} selected)</label>
            <div style={{ position: 'relative', marginBottom: '0.4rem' }}>
              <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#64748b' }} />
              <input
                type="text"
                className="form-input"
                placeholder={`Search across all ${allBranches.length} branches...`}
                value={branchSearch}
                onChange={(e) => setBranchSearch(e.target.value)}
                style={{ paddingLeft: '2rem', fontSize: '0.78rem', paddingTop: '0.35rem', paddingBottom: '0.35rem' }}
              />
            </div>
            <div className="chip-container" style={{ maxHeight: '115px', overflowY: 'auto' }}>
              {filteredBranches.map((b) => (
                <button
                  key={b}
                  type="button"
                  className={`chip ${selectedBranches.includes(b) ? 'selected' : ''}`}
                  onClick={() => toggleBranch(b)}
                >
                  {b}
                </button>
              ))}
            </div>
          </div>
        </div>

        {appMode === 'checking' ? (
          <div className="alert alert-info">
            <AlertCircle size={20} />
            <div>Connecting to prediction server for historical trends...</div>
          </div>
        ) : appMode !== 'live' ? (
          <div className="alert alert-error">
            <AlertCircle size={20} />
            <div>Live Backend Unavailable: Historical trend queries require the active FastAPI server.</div>
          </div>
        ) : loading ? (
          <div>Loading verified trend analytics...</div>
        ) : trends?.mode === 'unavailable' ? (
          <div className="alert alert-error">
            <AlertCircle size={20} />
            <div>Unable to load historical trends ({trends.error}). Please retry.</div>
          </div>
        ) : (
          <div>
            <h4 style={{ color: '#00296b', marginBottom: '0.75rem', fontWeight: 700 }}>
              1. Year-over-Year Cutoff Trajectory (CAP Round I, Stage I - {selectedCategory})
            </h4>
            <div className="table-responsive" style={{ marginBottom: '2rem' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Academic Year</th>
                    <th>Institute</th>
                    <th>Branch</th>
                    <th>Closing Percentile</th>
                  </tr>
                </thead>
                <tbody>
                  {trends?.yearly_trends?.length > 0 ? trends.yearly_trends.map((t, idx) => (
                    <tr key={idx}>
                      <td style={{ fontWeight: 600 }}>{t.academic_year}</td>
                      <td>{t.institute_name}</td>
                      <td>{t.branch_name}</td>
                      <td style={{ fontWeight: 700, color: '#00509d' }}>
                        {typeof t.cutoff_percentile === 'number' ? `${t.cutoff_percentile.toFixed(4)}%` : t.cutoff_percentile}
                      </td>
                    </tr>
                  )) : (
                    <tr>
                      <td colSpan="4" style={{ textAlign: 'center', color: '#64748b', padding: '1rem' }}>
                        No Round 1 records found for the selected institute, branch, and category combination.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            <h4 style={{ color: '#00296b', marginBottom: '0.75rem', fontWeight: 700 }}>
              2. Round Relaxation Pattern (CAP Round 1 to Round 4)
            </h4>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>CAP Round</th>
                    <th>Institute</th>
                    <th>Mean Closing Percentile</th>
                  </tr>
                </thead>
                <tbody>
                  {trends?.round_progression?.length > 0 ? trends.round_progression.map((r, idx) => (
                    <tr key={idx}>
                      <td><span className="badge badge-primary">Round {r.cap_round}</span></td>
                      <td style={{ fontWeight: 600 }}>{r.institute_name}</td>
                      <td style={{ fontWeight: 700, color: '#10b981' }}>
                        {typeof r.cutoff_percentile === 'number' ? `${r.cutoff_percentile.toFixed(4)}%` : r.cutoff_percentile}
                      </td>
                    </tr>
                  )) : (
                    <tr>
                      <td colSpan="3" style={{ textAlign: 'center', color: '#64748b', padding: '1rem' }}>
                        No round progression records matched your current filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
