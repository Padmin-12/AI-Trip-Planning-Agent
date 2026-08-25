import React from 'react';
import { Compass, Sparkles } from 'lucide-react';

export const Header: React.FC = () => {
  return (
    <header className="app-header">
      <div className="brand">
        <div className="brand-icon">
          <Compass className="w-5 h-5 text-emerald-400" />
        </div>
        <div className="brand-title">
          <h1>AI Trip Planner</h1>
          <p>Personalized itineraries tailored to live forecasts & your budget</p>
        </div>
      </div>
      <div className="badge-status">
        <Sparkles className="w-3.5 h-3.5 text-amber-400" />
        <span>Smart Travel Assistant</span>
      </div>
    </header>
  );
};

