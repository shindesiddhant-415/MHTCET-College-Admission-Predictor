/**
 * API Service for communicating with FastAPI Backend.
 * Enforces strict 3-state semantics:
 *   - mode: 'live'        -> Verified response from FastAPI + ML model
 *   - mode: 'demo'        -> Explicit user-activated sample demo data
 *   - mode: 'unavailable' -> Backend unreachable or failed (never masks errors as live data)
 */

const BASE_URL = import.meta.env.VITE_API_URL || '';

export const DEMO_OVERVIEW = {
  mode: 'demo',
  total_records: 282544,
  total_colleges: 403,
  total_branches: 126,
  total_categories: 99,
  best_model_name: 'HistGradientBoosting (Residual Delta)',
  validation_mae: 10.1617,
  competitive_tier_val_mae: 2.0547,
  validation_rmse: 15.4439,
  validation_r2: 0.6342,
  test_mae: 9.574,
  test_rmse: 13.8977,
  test_r2: 0.6345,
  uncertainty_80pct_interval: 16.3193,
  forecast_year: '2027-28',
  recommendation_margin: 2.05,
  year_distribution: {
    '2023-24': 57026,
    '2024-25': 69567,
    '2025-26': 76302,
    '2026-27': 79649
  }
};

export const DEMO_FILTERS = {
  mode: 'demo',
  categories: [
    'GOPENS', 'LOPENS', 'GOBCS', 'LOBCS', 'GOPENH', 'LOPENH', 'GOPENO', 'LOPENO',
    'GSCS', 'LSCS', 'GSTS', 'LSTS', 'GVJS', 'GNT1S', 'GNT2S', 'GNT3S', 'EWS', 'TFWS'
  ],
  pools: [
    'All Eligible Pools',
    'State Level',
    'Home University Seats Allotted to Home University Candidates',
    'Other Than Home University Seats Allotted to Other Than Home University Candidates'
  ],
  branches: [
    'Computer Engineering',
    'Computer Science and Engineering',
    'Information Technology',
    'Artificial Intelligence and Data Science',
    'Artificial Intelligence and Machine Learning',
    'Electronics and Telecommunication Engg',
    'Mechanical Engineering',
    'Civil Engineering',
    'Electrical Engineering'
  ],
  regions: ['Pune', 'Mumbai', 'Nagpur', 'Nashik', 'Chhatrapati Sambhajinagar', 'Amravati', 'Kolhapur', 'Sangli'],
  universities: [
    'Not Specified (State/All)',
    'Autonomous Institute',
    'Savitribai Phule Pune University',
    'Mumbai University',
    'Rashtrasant Tukadoji Maharaj Nagpur University',
    'Dr. Babasaheb Ambedkar Marathwada University'
  ],
  colleges: [
    { institute_code: 16006, institute_name: 'COEP Technological University', region: 'Pune', home_university: 'Autonomous Institute', is_womens_college: false },
    { institute_code: 3012, institute_name: 'Veermata Jijabai Technological Institute(VJTI), Matunga, Mumbai', region: 'Mumbai', home_university: 'Autonomous Institute', is_womens_college: false },
    { institute_code: 6271, institute_name: 'Pune Institute of Computer Technology', region: 'Pune', home_university: 'Savitribai Phule Pune University', is_womens_college: false },
    { institute_code: 6146, institute_name: 'MIT Academy of Engineering,Alandi, Pune', region: 'Pune', home_university: 'Autonomous Institute', is_womens_college: false }
  ]
};

export const DEMO_PERFORMANCE = {
  mode: 'demo',
  metadata: {
    best_model_name: 'HistGradientBoosting (Residual Delta)',
    selection_split: '2025-26 Validation Set (Strict Anti-Leakage)',
    validation_mae: 10.1617,
    competitive_tier_val_mae: 2.0547,
    test_mae: 9.574,
    test_rmse: 13.8977,
    test_r2: 0.6345,
    uncertainty_80pct_interval: 16.3193,
    recommendation_margin: 2.05,
    forecast_year: '2027-28',
    total_training_records: 128112
  },
  leaderboard: [
    { Model: 'HistGradientBoosting (Residual Delta)', Val_MAE_2025: 10.1617, MAE: 9.574, MSE: 193.1458, RMSE: 13.8977, R2: 0.6345, 'Training Time (s)': 5.905, 'Prediction Time (s)': 0.2701 },
    { Model: 'HistGradientBoosting Regressor', Val_MAE_2025: 9.6869, MAE: 10.1215, MSE: 207.1295, RMSE: 14.392, R2: 0.6081, 'Training Time (s)': 8.66, 'Prediction Time (s)': 1.4974 },
    { Model: 'Random Forest Regressor', Val_MAE_2025: 10.7647, MAE: 10.526, MSE: 219.6626, RMSE: 14.821, R2: 0.5844, 'Training Time (s)': 20.837, 'Prediction Time (s)': 0.8991 },
    { Model: 'Ridge Regression (SGD/L2)', Val_MAE_2025: 10.087, MAE: 10.6322, MSE: 214.1535, RMSE: 14.634, R2: 0.5948, 'Training Time (s)': 1.562, 'Prediction Time (s)': 0.8137 },
    { Model: 'Decision Tree Regressor', Val_MAE_2025: 11.6002, MAE: 11.0087, MSE: 253.467, RMSE: 15.9206, R2: 0.5204, 'Training Time (s)': 1.982, 'Prediction Time (s)': 0.4917 },
    { Model: 'Previous-Year Baseline', Val_MAE_2025: 10.4597, MAE: 11.4056, MSE: 313.7872, RMSE: 17.714, R2: 0.4063, 'Training Time (s)': 0.0, 'Prediction Time (s)': 0.0012 }
  ],
  error_breakdowns: null,
  plots: {}
};

export function getDemoRecommendations(payload) {
  const p = Number(payload?.student_percentile || 96.3);
  const margin = 2.05;
  const sampleRows = [
    { course_code: '0301224510', institute_name: 'Veermata Jijabai Technological Institute(VJTI), Matunga, Mumbai', branch_name: 'Computer Engineering', region: 'Mumbai', history_2026: 99.9923, predicted_cutoff: 99.99, total_intake: 60 },
    { course_code: '0627124510', institute_name: 'Pune Institute of Computer Technology', branch_name: 'Computer Engineering', region: 'Pune', history_2026: 99.7857, predicted_cutoff: 99.75, total_intake: 240 },
    { course_code: '0614624510', institute_name: 'MIT Academy of Engineering,Alandi, Pune', branch_name: 'Computer Engineering', region: 'Pune', history_2026: 96.5594, predicted_cutoff: 96.75, total_intake: 360 },
    { course_code: '0614624530E', institute_name: 'MIT Academy of Engineering,Alandi, Pune', branch_name: 'Computer Engineering', region: 'Pune', history_2026: 95.6936, predicted_cutoff: 95.85, total_intake: 120 }
  ];
  const recommendations = sampleRows.map((row) => {
    const gap = Math.round((p - row.predicted_cutoff) * 10000) / 10000;
    const suitability_group = gap > margin ? 'Above Forecast' : gap >= -margin ? 'Near Forecast' : 'Below Forecast';
    const signedGap = gap > 0 ? `+${gap.toFixed(4)}` : gap.toFixed(4);
    return {
      ...row,
      student_percentile: p,
      percentile_gap: gap,
      suitability_group,
      offering_status: 'Unconfirmed 2027-28 forecast (based on 2026-27 published choice)',
      explanation: `[DEMO SAMPLE] Choice ${row.course_code} (Unconfirmed 2027-28 forecast): ${p.toFixed(4)} − ${row.predicted_cutoff.toFixed(4)} = ${signedGap} pts (${suitability_group}; 2026 official: ${row.history_2026}%).`
    };
  });
  return {
    status: 'success',
    mode: 'demo',
    student_percentile: p,
    seat_category: payload?.seat_category || 'GOPENS',
    seat_pool: payload?.seat_pool || 'State Level',
    cap_round: payload?.cap_round || 1,
    margin,
    total_matches: recommendations.length,
    tier_counts: {
      'Above Forecast': recommendations.filter((r) => r.suitability_group === 'Above Forecast').length,
      'Near Forecast': recommendations.filter((r) => r.suitability_group === 'Near Forecast').length,
      'Below Forecast': recommendations.filter((r) => r.suitability_group === 'Below Forecast').length
    },
    recommendations
  };
}

export async function checkBackendHealth() {
  try {
    const res = await fetch(`${BASE_URL}/api/health`, { signal: AbortSignal.timeout(8000) });
    if (res.ok) {
      const data = await res.json();
      return { online: true, app: data.app };
    }
  } catch (e) {
    return { online: false, error: e.message };
  }
  return { online: false, error: 'Backend returned non-OK status' };
}

export async function fetchOverview() {
  try {
    const res = await fetch(`${BASE_URL}/api/overview`, { signal: AbortSignal.timeout(8000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}

export async function fetchFilters() {
  try {
    const res = await fetch(`${BASE_URL}/api/filters`, { signal: AbortSignal.timeout(8000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}

export async function fetchRecommendations(payload, useDemo = false) {
  if (useDemo) {
    return getDemoRecommendations(payload);
  }
  try {
    const res = await fetch(`${BASE_URL}/api/recommend`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(15000)
    });
    const data = await res.json().catch(() => null);
    if (res.ok && data) {
      return { ...data, mode: 'live' };
    }
    if (res.status === 400 && data?.detail) {
      return { status: 'error', mode: 'live', message: data.detail, recommendations: [] };
    }
    return {
      status: 'unavailable',
      mode: 'unavailable',
      message: data?.detail || `Prediction service unavailable (HTTP ${res.status}).`,
      recommendations: []
    };
  } catch (err) {
    return {
      status: 'unavailable',
      mode: 'unavailable',
      message: `Live ML backend is unreachable (${err.message}). Retry or enable Demo Mode.`,
      recommendations: []
    };
  }
}

export async function fetchTrends(institutes, branches, category) {
  try {
    const params = new URLSearchParams();
    if (category) params.append('category', category);
    if (institutes) institutes.forEach((i) => params.append('institutes', i));
    if (branches) branches.forEach((b) => params.append('branches', b));

    const res = await fetch(`${BASE_URL}/api/trends?${params.toString()}`, { signal: AbortSignal.timeout(10000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}

export async function fetchModelPerformance() {
  try {
    const res = await fetch(`${BASE_URL}/api/model-performance`, { signal: AbortSignal.timeout(10000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}

export async function fetchComparison(institutes, branch, category) {
  try {
    const params = new URLSearchParams();
    if (branch) params.append('branch', branch);
    if (category) params.append('category', category);
    if (institutes) institutes.forEach((i) => params.append('institutes', i));

    const res = await fetch(`${BASE_URL}/api/compare?${params.toString()}`, { signal: AbortSignal.timeout(10000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}

export async function fetchManifest() {
  try {
    const res = await fetch(`${BASE_URL}/api/manifest`, { signal: AbortSignal.timeout(10000) });
    if (res.ok) {
      const data = await res.json();
      return { ...data, mode: 'live' };
    }
    return { mode: 'unavailable', error: `HTTP ${res.status}` };
  } catch (err) {
    return { mode: 'unavailable', error: err.message || 'Network error' };
  }
}
