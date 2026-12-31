import React from 'react';
import {
  Target,
  TrendingUp,
  Scale,
  BookOpen,
  Cpu,
  LayoutDashboard
} from 'lucide-react';

export default function Navbar({ activeTab, setActiveTab }) {
  const primaryTabs = [
    { id: 'recommend', label: 'AI Predictor', icon: Target },
    { id: 'trends', label: 'Cutoff Trends', icon: TrendingUp },
    { id: 'compare', label: 'College Comparison', icon: Scale },
    { id: 'dataset', label: 'Dataset & Sources', icon: BookOpen }
  ];

  return (
    <header className="navbar">
      <div className="nav-content">
        <div
          className="brand"
          style={{ cursor: 'pointer' }}
          onClick={() => setActiveTab('recommend')}
        >
          <span className="brand-icon">🎓</span>
          <div>
            <div className="brand-title">MHT-CET Admission Predictor</div>
            <div className="brand-subtitle">Official CET Cell Cutoff & Seat Matrix Explorer</div>
          </div>
        </div>

        <nav className="nav-tabs" aria-label="Primary student tools">
          {primaryTabs.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                className={`nav-tab ${isActive ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                <Icon size={16} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="nav-secondary-links">
          <button
            type="button"
            className={`nav-secondary-link ${activeTab === 'overview' ? 'active' : ''}`}
            onClick={() => setActiveTab('overview')}
          >
            <LayoutDashboard size={14} />
            <span>Overview</span>
          </button>
          <button
            type="button"
            className={`nav-secondary-link ${activeTab === 'performance' ? 'active' : ''}`}
            onClick={() => setActiveTab('performance')}
          >
            <Cpu size={14} />
            <span>Technical Benchmarks</span>
          </button>
        </div>
      </div>
    </header>
  );
}
