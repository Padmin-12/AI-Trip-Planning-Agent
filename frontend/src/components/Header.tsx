import React from 'react';
import { Compass } from 'lucide-react';


export const Header: React.FC = () => {
  return (
    <header className="app-header">
      <div className="brand">
        <div className="brand-icon">
          <Compass className="w-6 h-6 text-amber-400" />
        </div>
        <div className="brand-title">
          <h1>AI Trip Planning Agent</h1>
          <p>Weather-Aware • Arithmetic Budget Guarantee • LangGraph Multi-Pass Reflection</p>
        </div>
      </div>
      <div className="badge-status">
        <span className="pulse-dot"></span>
        <span>LangGraph Agent Active</span>
      </div>
    </header>
  );
};
