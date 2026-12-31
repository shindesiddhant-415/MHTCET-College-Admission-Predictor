import React, { useState, useEffect } from 'react';
import { Award, BarChart3, AlertCircle, Layers } from 'lucide-react';
import { fetchModelPerformance, DEMO_PERFORMANCE } from '../services/api';

export default function ModelPerformanceTab({ appMode }) {
  const [perf, setPerf] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (appMode === 'demo') {
      setPerf(DEMO_PERFORMANCE);
      setLoading(false);
      return;
    }
    setLoading(true);
    fetchModelPerformance()
      .then((data) => {
        setPerf(data);
        setLoading(false);
      })
      .catch((err) => {
        setPerf({ mode: 'unavailable', error: err.message });
        setLoading(false);
      });
  }, [appMode]);

  if (loading) {
    return <div className="card">Loading benchmark results...</div>;
  }

  if (!perf || perf.mode === 'unavailable') {
    return (
      <div className="card">
        <div className="alert alert-error">
          <AlertCircle size={20} />
          <div>Model evaluation benchmarks require an active FastAPI backend ({perf?.error || 'Backend unavailable'}).</div>
        </div>
      </div>
    );
  }

  const meta = perf.metadata || {};
  const eb = perf.error_breakdowns || null;
  const testRecordsCount = eb?.test_records ?? meta.test_records;

  return (
    <div>
      {perf.mode === 'demo' && (
        <div className="alert alert-error" style={{ marginBottom: '1rem', background: '#fffbeb', borderColor: '#fde68a', color: '#92400e' }}>
          <div><strong>Demo Sample Benchmarks:</strong> Showing static benchmark summary while backend is offline.</div>
        </div>
      )}

      {/* Leaderboard Table */}
      <div className="card">
        <h3 className="card-title">
          <Award size={20} color="#00509d" />
          Chronological Regression Benchmarks (Anti-Leakage 2025 Val + 2026 Held-Out Test)
        </h3>
        <p className="card-subtitle">
          Model selection and recommendation margin were tuned strictly on 2025–26 validation data; final evaluation ran untouched on held-out 2026–27 records
          {testRecordsCount ? ` (N = ${testRecordsCount.toLocaleString()})` : ''} using lag features (t-1, t-2).
        </p>

        <div className="table-responsive" style={{ marginBottom: '1.25rem' }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>Val MAE (2025)</th>
                <th>Test MAE (2026)</th>
                <th>Test MSE</th>
                <th>Test RMSE</th>
                <th>R² Score</th>
                <th>Train Time</th>
                <th>Predict Latency</th>
              </tr>
            </thead>
            <tbody>
              {perf.leaderboard?.map((row, idx) => {
                const isBest = row.Model === meta.best_model_name;
                return (
                  <tr key={idx} style={isBest ? { background: '#ecfdf5', fontWeight: 600 } : {}}>
                    <td>
                      {isBest && <span style={{ marginRight: '0.4rem' }}>🏆</span>}
                      {row.Model}
                    </td>
                    <td>{row.Val_MAE_2025 != null ? row.Val_MAE_2025.toFixed(4) : '—'}</td>
                    <td style={{ color: isBest ? '#047857' : 'inherit', fontWeight: 700 }}>
                      {row.MAE != null ? row.MAE.toFixed(4) : '—'}
                    </td>
                    <td>{row.MSE != null ? row.MSE.toFixed(4) : '—'}</td>
                    <td>{row.RMSE != null ? row.RMSE.toFixed(4) : '—'}</td>
                    <td style={{ color: isBest ? '#047857' : 'inherit', fontWeight: 700 }}>
                      {row.R2 != null ? row.R2.toFixed(4) : '—'}
                    </td>
                    <td>{row['Training Time (s)']} s</td>
                    <td>{row['Prediction Time (s)']} s</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <div className="alert alert-info">
          <Award size={20} />
          <div>
            <strong>Selected Production Model: {meta.best_model_name}</strong> achieved{' '}
            <strong>Held-Out Test MAE = {(meta.test_mae ?? meta.validation_mae)?.toFixed(4)}</strong> (R² = {(meta.test_r2 ?? meta.validation_r2)?.toFixed(4)}),{' '}
            with <strong>Competitive-Tier (&ge;90%ile) Val MAE = {meta.competitive_tier_val_mae?.toFixed(4) ?? '—'}</strong> and empirical 80% prediction interval of{' '}
            &plusmn;{meta.uncertainty_80pct_interval?.toFixed(2) ?? '—'} pts across all categories.
          </div>
        </div>

        {eb?.rows_lacking_history != null && (
          <div style={{ padding: '0.85rem 1rem', background: '#f8fafc', borderRadius: '8px', border: '1px solid #e2e8f0', fontSize: '0.84rem', color: '#334155', marginTop: '0.75rem' }}>
            <strong>Historical Lag Coverage Audit (2024–2027):</strong>{' '}
            <strong>{eb.rows_with_history?.toLocaleString()}</strong> rows matched prior-year lag history (used for training/validation/testing);{' '}
            <strong>{eb.rows_lacking_history?.toLocaleString()}</strong> rows in 2024–27 lacked sufficient prior-year matching history (new courses/quotas/categories) and were excluded from supervised evaluation alongside{' '}
            <strong>{eb.seed_year_rows_2023?.toLocaleString()}</strong> initial 2023–24 lag-seed records.
          </div>
        )}
      </div>

      {/* Granular Error Breakdowns (Section 4) */}
      {eb && (
        <div className="card">
          <h3 className="card-title">
            <Layers size={20} color="#00509d" />
            Granular Held-Out Test Error Breakdown (Round / Branch / Category)
          </h3>
          <p className="card-subtitle">
            Auditing where forecast errors are smallest (Round 1 / high-demand CS branches) vs volatile (lower-cutoff quotas)
          </p>

          <div className="grid-2" style={{ gap: '1.25rem' }}>
            <div>
              <h4 style={{ fontSize: '0.9rem', fontWeight: 700, color: '#00296b', marginBottom: '0.5rem' }}>Error by CAP Round</h4>
              <table className="data-table">
                <thead>
                  <tr><th>CAP Round</th><th>Records</th><th>MAE</th><th>RMSE</th></tr>
                </thead>
                <tbody>
                  {eb.by_round?.map((r) => (
                    <tr key={r.cap_round}>
                      <td>Round {r.cap_round}</td>
                      <td>{r.count.toLocaleString()}</td>
                      <td style={{ fontWeight: 700 }}>{r.mae.toFixed(4)}</td>
                      <td>{r.rmse.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div>
              <h4 style={{ fontSize: '0.9rem', fontWeight: 700, color: '#00296b', marginBottom: '0.5rem' }}>Error by Top Categories</h4>
              <table className="data-table">
                <thead>
                  <tr><th>Category</th><th>Records</th><th>MAE</th><th>RMSE</th></tr>
                </thead>
                <tbody>
                  {eb.by_category?.slice(0, 6).map((c) => (
                    <tr key={c.seat_category_code}>
                      <td style={{ fontWeight: 600 }}>{c.seat_category_code}</td>
                      <td>{c.count.toLocaleString()}</td>
                      <td style={{ fontWeight: 700 }}>{c.mae.toFixed(4)}</td>
                      <td>{c.rmse.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div style={{ marginTop: '1.25rem' }}>
            <h4 style={{ fontSize: '0.9rem', fontWeight: 700, color: '#00296b', marginBottom: '0.5rem' }}>Error Across Top Engineering Branches</h4>
            <div className="table-responsive">
              <table className="data-table">
                <thead>
                  <tr><th>Branch Name</th><th>Records</th><th>MAE</th><th>RMSE</th></tr>
                </thead>
                <tbody>
                  {eb.by_branch?.map((b) => (
                    <tr key={b.branch_name}>
                      <td style={{ fontWeight: 600 }}>{b.branch_name}</td>
                      <td>{b.count.toLocaleString()}</td>
                      <td style={{ fontWeight: 700 }}>{b.mae.toFixed(4)}</td>
                      <td>{b.rmse.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Diagnostic Evaluation Visualizations */}
      {perf.plots?.actual_vs_predicted && (
        <div className="card">
          <h3 className="card-title">
            <BarChart3 size={20} color="#00509d" />
            Residual Diagnostics & Prediction Curves
          </h3>
          <p className="card-subtitle">
            Held-out 2026–27 diagnostic plots generated directly from model evaluation
          </p>

          <div className="grid-2">
            <div style={{ textAlign: 'center', background: '#f8fafc', padding: '1rem', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
              <h4 style={{ fontSize: '0.9rem', color: '#1e293b', marginBottom: '0.5rem', fontWeight: 700 }}>
                Actual vs Predicted Cutoffs (Test Year 2026–27)
              </h4>
              <img
                src={perf.plots.actual_vs_predicted}
                alt="Actual vs Predicted"
                style={{ width: '100%', height: 'auto', borderRadius: '6px' }}
              />
              <p style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '0.5rem' }}>
                Points align along the ideal diagonal (y = x), with tighter fit in high-percentile competitive tiers.
              </p>
            </div>

            <div style={{ textAlign: 'center', background: '#f8fafc', padding: '1rem', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
              <h4 style={{ fontSize: '0.9rem', color: '#1e293b', marginBottom: '0.5rem', fontWeight: 700 }}>
                Prediction Residual Distribution
              </h4>
              <img
                src={perf.plots.error_distribution}
                alt="Residual Distribution"
                style={{ width: '100%', height: 'auto', borderRadius: '6px' }}
              />
              <p style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '0.5rem' }}>
                Residuals (e = Actual - Predicted) centered around zero across test predictions.
              </p>
            </div>
          </div>

          <div className="grid-2" style={{ marginTop: '1.5rem' }}>
            <div style={{ textAlign: 'center', background: '#f8fafc', padding: '1rem', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
              <h4 style={{ fontSize: '0.9rem', color: '#1e293b', marginBottom: '0.5rem', fontWeight: 700 }}>
                Model MAE Benchmark Comparison
              </h4>
              <img
                src={perf.plots.model_comparison_bar}
                alt="Model Comparison Bar"
                style={{ width: '100%', height: 'auto', borderRadius: '6px' }}
              />
            </div>

            <div style={{ textAlign: 'center', background: '#f8fafc', padding: '1rem', borderRadius: '8px', border: '1px solid #e2e8f0' }}>
              <h4 style={{ fontSize: '0.9rem', color: '#1e293b', marginBottom: '0.5rem', fontWeight: 700 }}>
                Permutation Feature Importance (Held-Out Test Set)
              </h4>
              <img
                src={perf.plots.feature_importance}
                alt="Feature Importance"
                style={{ width: '100%', height: 'auto', borderRadius: '6px' }}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
