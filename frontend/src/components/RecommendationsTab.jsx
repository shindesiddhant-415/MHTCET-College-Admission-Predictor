import React, { useState } from 'react';
import {
  Target,
  Download,
  Sparkles,
  ShieldCheck,
  AlertCircle,
  CheckCircle2,
  Search
} from 'lucide-react';
import { fetchRecommendations } from '../services/api';

export default function RecommendationsTab({ filters, appMode, wakeSeconds, onRetry, onEnableDemo }) {
  const [percentile, setPercentile] = useState('96.30');
  const [category, setCategory] = useState('GOPENS');
  const [pool, setPool] = useState('State Level');
  const [capRound, setCapRound] = useState(1);
  const [gender, setGender] = useState('All');
  const [homeUniversity, setHomeUniversity] = useState('Not Specified (State/All)');
  const [isEws, setIsEws] = useState(false);
  const [isTfws, setIsTfws] = useState(false);
  const [isPwd, setIsPwd] = useState(false);
  const [isDefence, setIsDefence] = useState(false);
  const [includeMinority, setIncludeMinority] = useState(false);

  const [branchSearch, setBranchSearch] = useState('');
  const [selectedBranches, setSelectedBranches] = useState([
    'Computer Engineering',
    'Computer Science and Engineering',
    'Information Technology',
    'Artificial Intelligence and Data Science',
    'Artificial Intelligence and Machine Learning'
  ]);
  const [selectedRegions, setSelectedRegions] = useState([]);
  const [topN, setTopN] = useState(30);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);
  const [groupFilter, setGroupFilter] = useState('ALL');

  // Clear stale results immediately whenever any user input changes
  const clearStale = () => {
    if (results !== null) setResults(null);
    if (error !== null) setError(null);
  };

  const toggleBranch = (b) => {
    clearStale();
    if (selectedBranches.includes(b)) {
      setSelectedBranches(selectedBranches.filter((x) => x !== b));
    } else {
      setSelectedBranches([...selectedBranches, b]);
    }
  };

  const toggleRegion = (r) => {
    clearStale();
    if (selectedRegions.includes(r)) {
      setSelectedRegions(selectedRegions.filter((x) => x !== r));
    } else {
      setSelectedRegions([...selectedRegions, r]);
    }
  };

  const handleRecommend = async (e) => {
    if (e) e.preventDefault();
    const parsedPct = parseFloat(percentile);
    if (Number.isNaN(parsedPct) || parsedPct < 0 || parsedPct > 100) {
      setError('MHT-CET percentile must be a valid number between 0.0000000 and 100.0000000.');
      setResults(null);
      return;
    }
    setError(null);
    setLoading(true);
    setGroupFilter('ALL');

    try {
      const data = await fetchRecommendations(
        {
          student_percentile: parsedPct,
          seat_category: category,
          seat_pool: pool,
          preferred_branches: selectedBranches.length > 0 ? selectedBranches : null,
          preferred_regions: selectedRegions.length > 0 ? selectedRegions : null,
          cap_round: parseInt(capRound, 10),
          top_n: parseInt(topN, 10),
          gender,
          home_university: homeUniversity,
          is_ews: isEws,
          is_tfws: isTfws,
          is_pwd: isPwd,
          is_defence: isDefence,
          include_minority: includeMinority
        },
        appMode === 'demo'
      );

      if (data.status === 'unavailable' || data.mode === 'unavailable') {
        setError(data.message || 'Live backend is currently unavailable.');
        setResults(null);
      } else if (data.status === 'error') {
        setError(data.message || 'Invalid eligibility combination.');
        setResults(null);
      } else {
        setResults(data);
      }
    } catch (err) {
      setError(err.message || 'Failed to generate recommendations.');
      setResults(null);
    } finally {
      setLoading(false);
    }
  };

  const downloadCSV = () => {
    if (!results || !results.recommendations) return;
    const recs = results.recommendations;
    const headers = [
      'Suitability Group',
      'Choice Code',
      'Institute Name',
      'Branch Name',
      'City/Region',
      'Predicted Cutoff 2027',
      'Student Percentile',
      'Percentile Gap',
      '2026 Official Cutoff',
      'Total Intake',
      'Recommendation Explanation'
    ];
    const rows = recs.map((r) => [
      r.suitability_group,
      `"${r.course_code || ''}"`,
      `"${r.institute_name}"`,
      `"${r.branch_name}"`,
      r.region,
      r.predicted_cutoff,
      r.student_percentile,
      r.percentile_gap > 0 ? `+${r.percentile_gap}` : r.percentile_gap,
      r.history_2026,
      r.total_intake ?? '',
      `"${r.explanation}"`
    ]);
    const csvContent = 'data:text/csv;charset=utf-8,' + [headers.join(','), ...rows.map((e) => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement('a');
    link.setAttribute('href', encodedUri);
    link.setAttribute('download', `mht_cet_shortlist_${percentile}_${category}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const allBranches = filters?.branches || [];
  const filteredBranches = branchSearch.trim()
    ? allBranches.filter((b) => b.toLowerCase().includes(branchSearch.toLowerCase()))
    : allBranches.slice(0, 18);

  const filteredRecs = results?.recommendations
    ? results.recommendations.filter((r) => (groupFilter === 'ALL' ? true : r.suitability_group === groupFilter))
    : [];

  const aboveCount = results?.recommendations?.filter((r) => r.suitability_group === 'Above Forecast').length || 0;
  const nearCount = results?.recommendations?.filter((r) => r.suitability_group === 'Near Forecast').length || 0;
  const belowCount = results?.recommendations?.filter((r) => r.suitability_group === 'Below Forecast').length || 0;
  const activeMargin = results?.margin ?? 2.05;

  return (
    <div>
      {appMode === 'checking' && (
        <div className="alert alert-info" style={{ marginBottom: '1rem' }}>
          <AlertCircle size={18} />
          <div>
            <strong>Waking up prediction backend ({wakeSeconds ?? 0}s)...</strong> Official CET data and model artifacts load on initial cloud wake-up (typically 30–90s on free-tier hosting; repeat visits load rapidly).
          </div>
        </div>
      )}
      <div className="grid-2">
        {/* Left Column: Form Controls */}
        <div className="card">
          <h3 className="card-title">
            <Target size={20} color="#00509d" />
            Candidate Admission Profile
          </h3>
          <p className="card-subtitle">
            Enter your exact MHT-CET score and CET Cell eligibility profile for official choice-code recommendations
          </p>

          <form onSubmit={handleRecommend}>
            <div className="form-group">
              <label className="form-label">
                MHT-CET PCM Percentile (accepts up to 7 decimals, e.g., 96.5594281)
              </label>
              <input
                type="number"
                step="any"
                min="0"
                max="100"
                className="form-input"
                value={percentile}
                onChange={(e) => {
                  clearStale();
                  setPercentile(e.target.value);
                }}
                required
              />
            </div>

            <div className="grid-2" style={{ gap: '1rem', marginBottom: '1rem' }}>
              <div>
                <label className="form-label">Seat Category Code</label>
                <select
                  className="form-select"
                  value={category}
                  onChange={(e) => {
                    clearStale();
                    setCategory(e.target.value);
                  }}
                >
                  {(filters?.categories || ['GOPENS']).map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="form-label">Seat Reservation Pool</label>
                <select
                  className="form-select"
                  value={pool}
                  onChange={(e) => {
                    clearStale();
                    setPool(e.target.value);
                  }}
                >
                  {(filters?.pools || ['All Eligible Pools', 'State Level']).map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Gender & Home University Eligibility Controls */}
            <div className="grid-2" style={{ gap: '1rem', marginBottom: '1rem' }}>
              <div>
                <label className="form-label">Candidate Gender Eligibility</label>
                <select
                  className="form-select"
                  value={gender}
                  onChange={(e) => {
                    clearStale();
                    setGender(e.target.value);
                  }}
                >
                  <option value="All">All / Co-ed & Women's</option>
                  <option value="Male">Male (Excludes Women-Only & Ladies Seats)</option>
                  <option value="Female">Female (Includes Women-Only & Ladies Seats)</option>
                </select>
              </div>

              <div>
                <label className="form-label">Home University (For H / O Quotas)</label>
                <select
                  className="form-select"
                  value={homeUniversity}
                  onChange={(e) => {
                    clearStale();
                    setHomeUniversity(e.target.value);
                  }}
                >
                  {(filters?.universities || ['Not Specified (State/All)']).map((u) => (
                    <option key={u} value={u}>{u}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Special Eligibility Flags */}
            <div className="form-group">
              <label className="form-label">Special Quota Eligibility Flags</label>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.85rem', fontSize: '0.82rem', color: '#334155' }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={isEws} onChange={(e) => { clearStale(); setIsEws(e.target.checked); }} />
                  EWS Eligible
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={isTfws} onChange={(e) => { clearStale(); setIsTfws(e.target.checked); }} />
                  TFWS Eligible
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={isPwd} onChange={(e) => { clearStale(); setIsPwd(e.target.checked); }} />
                  PwD Eligible
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={isDefence} onChange={(e) => { clearStale(); setIsDefence(e.target.checked); }} />
                  Defence Eligible
                </label>
                <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', cursor: 'pointer' }}>
                  <input type="checkbox" checked={includeMinority} onChange={(e) => { clearStale(); setIncludeMinority(e.target.checked); }} />
                  Include Minority Seats
                </label>
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Target CAP Round</label>
              <div style={{ display: 'flex', gap: '0.5rem' }}>
                {[1, 2, 3, 4].map((r) => (
                  <button
                    key={r}
                    type="button"
                    className={`btn ${capRound === r ? 'btn-primary' : 'btn-outline'}`}
                    style={{ flex: 1, padding: '0.45rem' }}
                    onClick={() => {
                      clearStale();
                      setCapRound(r);
                    }}
                  >
                    Round {r}
                  </button>
                ))}
              </div>
            </div>

            <div className="form-group">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                <label className="form-label" style={{ marginBottom: 0 }}>
                  Preferred Branches ({selectedBranches.length} selected)
                </label>
                {selectedBranches.length > 0 && (
                  <button
                    type="button"
                    onClick={() => { clearStale(); setSelectedBranches([]); }}
                    style={{ background: 'none', border: 'none', color: '#00509d', fontSize: '0.75rem', cursor: 'pointer', fontWeight: 600 }}
                  >
                    Clear All
                  </button>
                )}
              </div>
              <div style={{ position: 'relative', marginBottom: '0.5rem' }}>
                <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: '#64748b' }} />
                <input
                  type="text"
                  className="form-input"
                  placeholder={`Search across all ${allBranches.length} official branches...`}
                  value={branchSearch}
                  onChange={(e) => setBranchSearch(e.target.value)}
                  style={{ paddingLeft: '2rem', fontSize: '0.8rem', paddingTop: '0.4rem', paddingBottom: '0.4rem' }}
                />
              </div>
              <div className="chip-container" style={{ maxHeight: '130px', overflowY: 'auto' }}>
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

            <div className="form-group">
              <label className="form-label">
                Preferred Region / City ({selectedRegions.length === 0 ? 'All Maharashtra' : `${selectedRegions.length} selected`})
              </label>
              <div className="chip-container" style={{ maxHeight: '100px', overflowY: 'auto' }}>
                {(filters?.regions || []).map((r) => (
                  <button
                    key={r}
                    type="button"
                    className={`chip ${selectedRegions.includes(r) ? 'selected' : ''}`}
                    onClick={() => toggleRegion(r)}
                  >
                    {r}
                  </button>
                ))}
              </div>
            </div>

            <div className="form-group">
              <label className="form-label">Balanced Shortlist Size: {topN} options</label>
              <input
                type="range"
                min="10"
                max="60"
                step="5"
                value={topN}
                onChange={(e) => {
                  clearStale();
                  setTopN(e.target.value);
                }}
                style={{ width: '100%' }}
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              style={{ width: '100%', padding: '0.75rem' }}
              disabled={loading}
            >
              <Sparkles size={18} />
              {loading ? 'Evaluating Cutoffs...' : 'Generate Official Choice-Code Shortlist'}
            </button>
          </form>
        </div>

        {/* Right Column: Arithmetic Grouping Rules & Validation / Error Alerts */}
        <div>
          <div className="card">
            <h3 className="card-title">
              <ShieldCheck size={20} color="#10b981" />
              Forecast Comparison Bands
            </h3>
            <p className="card-subtitle">
              Grouped strictly by signed arithmetic gap (Gap = Score &minus; Forecast) around validation reference band M = {activeMargin.toFixed(2)} pts. These bands are error-scaled comparisons, not calibrated admission probabilities.
            </p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', fontSize: '0.9rem' }}>
              <div style={{ padding: '0.75rem', background: '#ecfdf5', borderRadius: '8px', border: '1px solid #a7f3d0' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#065f46', fontWeight: 700, marginBottom: '0.2rem' }}>
                  <span className="badge badge-safer">ABOVE FORECAST</span>
                  <span>Gap &gt; +{activeMargin.toFixed(2)}</span>
                </div>
                <p style={{ color: '#047857', fontSize: '0.825rem' }}>
                  Your percentile is more than {activeMargin.toFixed(2)} points above the forecasted closing cutoff.
                </p>
              </div>

              <div style={{ padding: '0.75rem', background: '#fffbeb', borderRadius: '8px', border: '1px solid #fde68a' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#92400e', fontWeight: 700, marginBottom: '0.2rem' }}>
                  <span className="badge badge-moderate">NEAR FORECAST</span>
                  <span>-{activeMargin.toFixed(2)} &le; Gap &le; +{activeMargin.toFixed(2)}</span>
                </div>
                <p style={{ color: '#b45309', fontSize: '0.825rem' }}>
                  Your percentile is within &plusmn;{activeMargin.toFixed(2)} points of the forecasted cutoff.
                </p>
              </div>

              <div style={{ padding: '0.75rem', background: '#fef2f2', borderRadius: '8px', border: '1px solid #fecaca' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', color: '#991b1b', fontWeight: 700, marginBottom: '0.2rem' }}>
                  <span className="badge badge-reach">BELOW FORECAST</span>
                  <span>Gap &lt; -{activeMargin.toFixed(2)}</span>
                </div>
                <p style={{ color: '#b91c1c', fontSize: '0.825rem' }}>
                  The forecasted closing cutoff exceeds your percentile by more than {activeMargin.toFixed(2)} points.
                </p>
              </div>

              <div style={{ padding: '0.65rem 0.75rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '0.78rem', color: '#475569' }}>
                <strong>Unconfirmed Future Offerings:</strong> 2027–28 forecasts reflect documented 2026–27 choice codes and remain unconfirmed until official CAP 2027–28 seat matrix publication.
              </div>
            </div>
          </div>

          {error && (
            <div className="alert alert-error" style={{ flexDirection: 'column', alignItems: 'flex-start', gap: '0.6rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontWeight: 700 }}>
                <AlertCircle size={20} />
                <span>Action Required / Validation Notice</span>
              </div>
              <div>{error}</div>
              {appMode === 'unavailable' && (
                <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.25rem' }}>
                  <button type="button" className="btn btn-primary" onClick={onRetry}>Retry Live Backend</button>
                  <button type="button" className="btn btn-outline" onClick={onEnableDemo}>Preview Demo Samples</button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Results View */}
      {results && results.status === 'success' && (
        <div className="card">
          {results.mode === 'demo' && (
            <div className="alert alert-error" style={{ marginBottom: '1rem', background: '#fffbeb', borderColor: '#fde68a', color: '#92400e' }}>
              <div><strong>Demo Mode Results:</strong> Illustrative sample rows only. Connect FastAPI backend for live predictions over all 403 colleges.</div>
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', marginBottom: '1rem' }}>
            <div>
              <h3 className="card-title">
                <CheckCircle2 size={20} color="#10b981" />
                Personalized Shortlist ({filteredRecs.length} displayed of {results.total_matches ?? filteredRecs.length} eligible matches)
              </h3>
              <p className="card-subtitle" style={{ marginBottom: 0 }}>
                CAP Round {results.cap_round} | Category: <strong>{results.seat_category}</strong> | Pool: <strong>{results.seat_pool}</strong>
                {results.tier_counts ? ` | Total Eligible: Above Forecast ${results.tier_counts['Above Forecast'] ?? 0}, Near Forecast ${results.tier_counts['Near Forecast'] ?? 0}, Below Forecast ${results.tier_counts['Below Forecast'] ?? 0}` : ''}
              </p>
            </div>

            <button className="btn btn-outline" onClick={downloadCSV}>
              <Download size={16} />
              Export Shortlist (CSV)
            </button>
          </div>

          {/* Group Filter Tabs */}
          <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '1.25rem', flexWrap: 'wrap' }}>
            <button className={`chip ${groupFilter === 'ALL' ? 'selected' : ''}`} onClick={() => setGroupFilter('ALL')}>
              All Shortlisted ({results.recommendations.length})
            </button>
            <button className={`chip ${groupFilter === 'Above Forecast' ? 'selected' : ''}`} onClick={() => setGroupFilter('Above Forecast')}>
              Above Forecast ({aboveCount})
            </button>
            <button className={`chip ${groupFilter === 'Near Forecast' ? 'selected' : ''}`} onClick={() => setGroupFilter('Near Forecast')}>
              Near Forecast ({nearCount})
            </button>
            <button className={`chip ${groupFilter === 'Below Forecast' ? 'selected' : ''}`} onClick={() => setGroupFilter('Below Forecast')}>
              Below Forecast ({belowCount})
            </button>
          </div>

          {filteredRecs.length === 0 ? (
            <div className="alert alert-info">
              No colleges matched all active filters ({category} / {pool} / selected branches & regions). Try broadening branches or selecting All Eligible Pools.
            </div>
          ) : (
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Suitability</th>
                    <th>Choice Code</th>
                    <th>Engineering College</th>
                    <th>Official Branch</th>
                    <th>Region</th>
                    <th>Predicted (2027)</th>
                    <th>Percentile Gap</th>
                    <th>2026 Official</th>
                    <th>Intake</th>
                    <th>Rationale</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredRecs.map((r, idx) => {
                    const badgeClass =
                      r.suitability_group === 'Above Forecast'
                        ? 'badge-safer'
                        : r.suitability_group === 'Near Forecast'
                        ? 'badge-moderate'
                        : 'badge-reach';
                    const gapFormatted = r.percentile_gap > 0 ? `+${r.percentile_gap.toFixed(4)}%` : `${r.percentile_gap.toFixed(4)}%`;
                    const gapColor = r.percentile_gap > 0 ? '#10b981' : r.percentile_gap === 0 ? '#64748b' : '#ef4444';

                    return (
                      <tr key={`${r.course_code}-${idx}`}>
                        <td>
                          <span className={`badge ${badgeClass}`}>
                            {r.suitability_group}
                          </span>
                        </td>
                        <td style={{ fontFamily: 'monospace', fontWeight: 700, fontSize: '0.82rem' }}>{r.course_code}</td>
                        <td style={{ fontWeight: 600 }}>{r.institute_name}</td>
                        <td>{r.branch_name}</td>
                        <td>{r.region}</td>
                        <td style={{ fontWeight: 700, color: '#00296b' }}>
                          {r.predicted_cutoff?.toFixed(4)}%
                          <div style={{ fontSize: '0.68rem', fontWeight: 500, color: '#64748b' }}>Unconfirmed 2027-28</div>
                        </td>
                        <td style={{ fontWeight: 700, color: gapColor }}>{gapFormatted}</td>
                        <td style={{ color: '#475569', fontWeight: 600 }}>{r.history_2026?.toFixed(4)}%</td>
                        <td>{r.total_intake || '—'}</td>
                        <td style={{ fontSize: '0.8rem', color: '#475569' }}>{r.explanation}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
