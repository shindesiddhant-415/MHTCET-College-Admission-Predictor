import React, { useState, useEffect, Component } from 'react';
import Navbar from './components/Navbar';
import OverviewTab from './components/OverviewTab';
import RecommendationsTab from './components/RecommendationsTab';
import CutoffTrendsTab from './components/CutoffTrendsTab';
import ModelPerformanceTab from './components/ModelPerformanceTab';
import CollegeComparisonTab from './components/CollegeComparisonTab';
import DatasetInfoTab from './components/DatasetInfoTab';
import {
  fetchOverview,
  fetchFilters,
  checkBackendHealth,
  DEMO_OVERVIEW,
  DEMO_FILTERS
} from './services/api';
import { Wifi, WifiOff, AlertTriangle, RefreshCw, Loader } from 'lucide-react';

// Error Boundary to prevent any blank white screen
class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, error };
  }

  componentDidCatch(error, errorInfo) {
    console.error('ErrorBoundary caught:', error, errorInfo);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div style={{ padding: '2rem', maxWidth: '700px', margin: '3rem auto', fontFamily: 'system-ui, sans-serif' }}>
          <div style={{ background: '#fef2f2', border: '1px solid #fecaca', borderRadius: '12px', padding: '1.5rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', color: '#b91c1c', marginBottom: '1rem' }}>
              <AlertTriangle size={28} />
              <h2 style={{ margin: 0, fontSize: '1.3rem' }}>Application Render Notice</h2>
            </div>
            <p style={{ color: '#7f1d1d', marginBottom: '1rem', lineHeight: 1.6 }}>
              A UI component encountered an issue during rendering:
            </p>
            <pre style={{ background: '#ffffff', padding: '1rem', borderRadius: '8px', border: '1px solid #fee2e2', color: '#991b1b', fontSize: '0.85rem', overflowX: 'auto' }}>
              {this.state.error?.message || String(this.state.error)}
            </pre>
            <div style={{ marginTop: '1.5rem' }}>
              <button
                onClick={() => window.location.reload()}
                style={{ background: '#00509d', color: '#fff', border: 'none', padding: '0.6rem 1.2rem', borderRadius: '8px', cursor: 'pointer', fontWeight: 600 }}
              >
                Reload Dashboard
              </button>
            </div>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  const [activeTab, setActiveTab] = useState(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      return params.get('tab') || 'recommend';
    } catch {
      return 'recommend';
    }
  });

  const handleTabChange = (tab) => {
    setActiveTab(tab);
    try {
      const url = new URL(window.location);
      url.searchParams.set('tab', tab);
      window.history.replaceState({}, '', url);
    } catch {}
  };

  // Explicit 4-state semantics: 'checking' | 'live' | 'demo' | 'unavailable'
  const [overview, setOverview] = useState(null);
  const [filters, setFilters] = useState(null);
  const [backendStatus, setBackendStatus] = useState('checking');
  const [demoMode, setDemoMode] = useState(false);
  const [checking, setChecking] = useState(true);
  const [wakeSeconds, setWakeSeconds] = useState(0);
  const [lastLatencyMs, setLastLatencyMs] = useState(null);

  const refreshBackendStatus = async () => {
    setChecking(true);
    const t0 = performance.now();
    const health = await checkBackendHealth();
    if (health.online) {
      try {
        const [ovData, fltData] = await Promise.all([
          fetchOverview(),
          fetchFilters()
        ]);
        const elapsedMs = Math.round(performance.now() - t0);
        if (ovData?.mode === 'live' && fltData?.mode === 'live') {
          setOverview(ovData);
          setFilters(fltData);
          setBackendStatus('live');
          setDemoMode(false);
          setLastLatencyMs(elapsedMs);
        } else {
          setBackendStatus('unavailable');
        }
      } catch (err) {
        console.error('Data reload error:', err);
        setBackendStatus('unavailable');
      }
    } else {
      setBackendStatus('unavailable');
    }
    setChecking(false);
  };

  const enableDemoMode = () => {
    setDemoMode(true);
    setOverview(DEMO_OVERVIEW);
    setFilters(DEMO_FILTERS);
  };

  useEffect(() => {
    refreshBackendStatus();
    const interval = setInterval(refreshBackendStatus, 25000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (backendStatus !== 'checking') return;
    const timer = setInterval(() => {
      setWakeSeconds((s) => s + 1);
    }, 1000);
    return () => clearInterval(timer);
  }, [backendStatus]);

  const appMode =
    backendStatus === 'live'
      ? 'live'
      : demoMode
      ? 'demo'
      : backendStatus === 'checking'
      ? 'checking'
      : 'unavailable';

  return (
    <ErrorBoundary>
      <div className="app-container">
        {/* Strict Status Banner with Cold-Start Loading State */}
        <div
          style={{
            background:
              appMode === 'live'
                ? '#064e3b'
                : appMode === 'checking'
                ? '#1e3a8a'
                : appMode === 'demo'
                ? '#78350f'
                : '#7f1d1d',
            color: '#ffffff',
            padding: '0.45rem 1.25rem',
            fontSize: '0.78rem',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.5rem',
            borderBottom: '1px solid rgba(255,255,255,0.1)'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            {appMode === 'live' ? (
              <>
                <Wifi size={14} color="#34d399" />
                <span>
                  <strong>LIVE MODEL CONNECTED:</strong> Serving verified official CET data &amp; {overview?.best_model_name || 'ML Regressor'}
                  {lastLatencyMs !== null ? ` (${lastLatencyMs} ms)` : ''}
                </span>
              </>
            ) : appMode === 'checking' ? (
              <>
                <Loader size={14} className="spin" color="#93c5fd" />
                <span>
                  <strong>CONNECTING TO ML BACKEND ({wakeSeconds}s):</strong> Loading official cutoff dataset; initial cloud wake-up may take 30–90 seconds.
                </span>
              </>
            ) : appMode === 'demo' ? (
              <>
                <AlertTriangle size={14} color="#fbbf24" />
                <span>
                  <strong>DEMO MODE (SAMPLE DATA ONLY):</strong> Backend offline; displayed values are illustrative samples, not live model predictions.
                </span>
              </>
            ) : (
              <>
                <WifiOff size={14} color="#fca5a5" />
                <span>
                  <strong>LIVE SERVICE UNAVAILABLE:</strong> Backend offline or still waking up. Retry connection or preview Sample Demo Mode.
                </span>
              </>
            )}
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', flexWrap: 'wrap' }}>
            {(appMode === 'unavailable' || appMode === 'checking') && (
              <button
                type="button"
                onClick={enableDemoMode}
                style={{
                  background: 'rgba(251, 191, 36, 0.2)',
                  border: '1px solid rgba(251, 191, 36, 0.6)',
                  color: '#fef3c7',
                  padding: '0.15rem 0.6rem',
                  borderRadius: '4px',
                  fontSize: '0.72rem',
                  cursor: 'pointer',
                  fontWeight: 600
                }}
              >
                Use Sample Demo Mode
              </button>
            )}
            <button
              type="button"
              onClick={refreshBackendStatus}
              disabled={checking}
              style={{
                background: 'transparent',
                border: '1px solid rgba(255,255,255,0.35)',
                color: '#ffffff',
                padding: '0.15rem 0.6rem',
                borderRadius: '4px',
                fontSize: '0.72rem',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '0.3rem'
              }}
            >
              <RefreshCw size={11} className={checking ? 'spin' : ''} />
              {checking ? 'Checking...' : 'Retry Live Connection'}
            </button>
          </div>
        </div>

        <Navbar activeTab={activeTab} setActiveTab={handleTabChange} />

        <main className="main-content">
          {appMode === 'checking' && activeTab !== 'recommend' && (
            <div className="card" style={{ marginBottom: '1rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', color: '#1e3a8a' }}>
                <Loader size={20} className="spin" />
                <div>
                  <strong>Waking up prediction server ({wakeSeconds}s)...</strong> Initial cloud wake-up can take up to 90 seconds; repeat visits load rapidly.
                </div>
              </div>
            </div>
          )}

          {activeTab === 'overview' && (
            <OverviewTab
              overview={overview}
              setActiveTab={handleTabChange}
              appMode={appMode}
              onRetry={refreshBackendStatus}
              onEnableDemo={enableDemoMode}
            />
          )}
          {activeTab === 'recommend' && (
            <RecommendationsTab
              filters={filters}
              appMode={appMode}
              wakeSeconds={wakeSeconds}
              onRetry={refreshBackendStatus}
              onEnableDemo={enableDemoMode}
            />
          )}
          {activeTab === 'trends' && (
            <CutoffTrendsTab filters={filters} appMode={appMode} />
          )}
          {activeTab === 'performance' && (
            <ModelPerformanceTab appMode={appMode} />
          )}
          {activeTab === 'compare' && (
            <CollegeComparisonTab filters={filters} appMode={appMode} />
          )}
          {activeTab === 'dataset' && (
            <DatasetInfoTab appMode={appMode} />
          )}
        </main>

        <footer className="footer">
          <p>
            🎓 <strong>MHT-CET College Admission Predictor &amp; Recommender</strong> | Official State CET Cell Cutoffs &amp; Seat Matrices (2023–2027)
          </p>
          <div style={{ marginTop: '0.45rem', display: 'flex', justifyContent: 'center', gap: '1rem', flexWrap: 'wrap', fontSize: '0.78rem' }}>
            <button
              type="button"
              className="footer-link-btn"
              onClick={() => handleTabChange('performance')}
            >
              Technical Model Benchmarks
            </button>
            <span>•</span>
            <button
              type="button"
              className="footer-link-btn"
              onClick={() => handleTabChange('overview')}
            >
              Dataset Overview
            </button>
            <span>•</span>
            <button
              type="button"
              className="footer-link-btn"
              onClick={() => handleTabChange('dataset')}
            >
              Source Audit &amp; Ethics
            </button>
          </div>
        </footer>
      </div>
    </ErrorBoundary>
  );
}
