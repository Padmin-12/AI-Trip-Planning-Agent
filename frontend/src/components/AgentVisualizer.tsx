import React from 'react';
import { Sparkles, Sun, MapPin } from 'lucide-react';

interface AgentVisualizerProps {
  loading: boolean;
  completed: boolean;
}

export const AgentVisualizer: React.FC<AgentVisualizerProps> = ({ loading }) => {
  if (!loading) return null;

  return (
    <div style={{
      margin: '24px 0',
      padding: '20px 24px',
      background: 'rgba(15, 23, 42, 0.65)',
      borderRadius: '16px',
      border: '1px solid rgba(255, 255, 255, 0.08)',
      backdropFilter: 'blur(12px)',
      display: 'flex',
      alignItems: 'center',
      gap: '16px',
      boxShadow: '0 8px 32px rgba(0, 0, 0, 0.25)',
    }}>
      <div style={{
        width: '42px',
        height: '42px',
        borderRadius: '12px',
        background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        boxShadow: '0 0 20px rgba(16, 185, 129, 0.35)',
        animation: 'pulse 2s infinite'
      }}>
        <Sparkles className="w-5 h-5 text-white" />
      </div>
      <div>
        <div style={{ fontWeight: 600, fontSize: '15px', color: '#f8fafc', display: 'flex', alignItems: 'center', gap: '8px' }}>
          Crafting Your Personalized Itinerary
          <span style={{ fontSize: '12px', color: '#10b981', fontWeight: 500 }}>• In Progress</span>
        </div>
        <div style={{ fontSize: '13px', color: '#94a3b8', marginTop: '2px', display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            <Sun className="w-3.5 h-3.5 text-amber-400" /> Checking live forecast
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
            <MapPin className="w-3.5 h-3.5 text-emerald-400" /> Balancing activities & budget
          </span>
        </div>
      </div>
    </div>
  );
};

