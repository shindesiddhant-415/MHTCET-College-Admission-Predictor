import React, { useState, useEffect } from 'react';
import { Scale, Search, AlertCircle } from 'lucide-react';
import { fetchComparison } from '../services/api';

export default function CollegeComparisonTab({ filters, appMode }) {
  const [selectedColleges, setSelectedColleges] = useState([
    'COEP Technological University',
    'Veermata Jijabai Technological Institute(VJTI), Matunga, Mumbai',
    'Pune Institute of Computer Technology'
  ]);
  const [collegeSearch, setCollegeSearch] = useState('');
  const [selectedBranch, setSelectedBranch] = useState('Computer Engineering');
  const [selectedCategory, setSelectedCategory] = useState('GOPENS');
  const [compData, setCompData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (appMode === 'live' && selectedColleges.length >= 2) {
      loadComparison();
    }
  }, [selectedColleges, selectedBranch, selectedCategory, appMode]);

  const loadComparison = async () => {
    setLoading(true);
    try {
      const data = await fetchComparison(selectedColleges, selectedBranch, selectedCategory);
      setCompData(data);
    } catch (e) {
      setCompData({ mode: 'unavailable', error: e.message });
    } finally {
      setLoading(false);
    }
  };

  const toggleCollege = (colName) => {
    if (selectedColleges.includes(colName)) {
      if (selectedColleges.length > 2) {
        setSelectedColleges(selectedColleges.filter((c) => c !== colName));
      }
    } else {
      setSelectedColleges([...selectedColleges, colName]);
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

  return (
    <div>
      <div className="card">
        <h3 className="card-title">
          <Scale size={20} color="#00509d" />
          Head-to-Head College & Seat Matrix Comparison
        </h3>
        <p className="card-subtitle">
          Compare official closing cutoffs and choice-code level sanctioned intake side by side
        </p>

        {/* Filter Selection */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem', marginBottom: '1.5rem' }}>
          <div>
            <label className="form-label">Branch / Discipline</label>
            <select
              className="form-select"
              value={selectedBranch}
              onChange={(e) => setSelectedBranch(e.target.value)}
            >
              {(filters?.branches || ['Computer Engineering']).map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>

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
            <label className="form-label">Select Colleges to Compare ({selectedColleges.length} active)</label>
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
              {filteredColleges.map((c, idx) => {
                const colName = typeof c === 'string' ? c : c?.institute_name || '';
                const colCode = typeof c === 'string' ? '' : String(c?.institute_code || '').padStart(5, '0');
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
        </div>

        {appMode === 'checking' ? (
          <div className="alert alert-info">
            <AlertCircle size={20} />
            <div>Connecting to prediction server for comparison &amp; seat matrix data...</div>
          </div>
        ) : appMode !== 'live' ? (
          <div className="alert alert-error">
            <AlertCircle size={20} />
            <div>Live Backend Unavailable: Side-by-side seat matrix and cutoff comparisons require the active FastAPI server.</div>
          </div>
        ) : loading ? (
          <div>Loading comparison matrix...</div>
        ) : compData?.mode === 'unavailable' ? (
          <div className="alert alert-error">
            <AlertCircle size={20} />
            <div>Comparison service error ({compData.error}). Please retry.</div>
          </div>
        ) : (
          <div>
            {/* Cutoff Comparison Matrix */}
            <h4 style={{ color: '#00296b', marginBottom: '0.75rem', fontWeight: 700 }}>
              1. Official Closing Cutoffs ({selectedBranch} - {selectedCategory} - CAP Round 1, Stage I)
            </h4>
            <div className="table-responsive" style={{ marginBottom: '2rem' }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Academic Year</th>
                    <th>Choice Code</th>
                    <th>Institute</th>
                    <th>Closing Percentile</th>
                  </tr>
                </thead>
                <tbody>
                  {compData?.cutoffs?.length > 0 ? compData.cutoffs.map((row, idx) => (
                    <tr key={`${row.course_code}-${idx}`}>
                      <td style={{ fontWeight: 600 }}>{row.academic_year}</td>
                      <td style={{ fontFamily: 'monospace', fontSize: '0.82rem' }}>{row.course_code || '—'}</td>
                      <td>{row.institute_name}</td>
                      <td style={{ fontWeight: 700, color: '#00509d' }}>
                        {typeof row.cutoff_percentile === 'number' ? `${row.cutoff_percentile.toFixed(4)}%` : row.cutoff_percentile}
                      </td>
                    </tr>
                  )) : (
                    <tr>
                      <td colSpan="4" style={{ textAlign: 'center', color: '#64748b', padding: '1rem' }}>
                        No cutoff records found for {selectedBranch} ({selectedCategory}) across the selected colleges. Note: COEP offers "Computer Science and Engineering" instead of "Computer Engineering".
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>

            {/* Seat Intake Breakdown */}
            <h4 style={{ color: '#00296b', marginBottom: '0.75rem', fontWeight: 700 }}>
              2. Approved Seat Matrix & Intake Distribution (2026–27 Choice Code Level)
            </h4>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Choice Code</th>
                    <th>Institute</th>
                    <th>Total Intake</th>
                    <th>CAP Seats</th>
                    <th>EWS</th>
                    <th>TFWS</th>
                    <th>Minority</th>
                    <th>All India (JEE)</th>
                    <th>Institute Quota</th>
                  </tr>
                </thead>
                <tbody>
                  {compData?.intake?.length > 0 ? compData.intake.map((row, idx) => (
                    <tr key={`${row.course_code}-${idx}`}>
                      <td style={{ fontFamily: 'monospace', fontWeight: 700 }}>{row.course_code || '—'}</td>
                      <td style={{ fontWeight: 600 }}>{row.institute_name}</td>
                      <td style={{ fontWeight: 700 }}>{row.total_intake}</td>
                      <td style={{ color: '#10b981', fontWeight: 600 }}>{row.state_seats}</td>
                      <td>{row.ews_seats ?? '—'}</td>
                      <td>{row.tfws_seats ?? '—'}</td>
                      <td>{row.minority_seats}</td>
                      <td style={{ color: '#00509d' }}>{row.all_india_seats}</td>
                      <td>{row.institute_seats}</td>
                    </tr>
                  )) : (
                    <tr>
                      <td colSpan="9" style={{ textAlign: 'center', color: '#64748b', padding: '1rem' }}>
                        No seat intake records available for "{selectedBranch}" in the selected colleges.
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
