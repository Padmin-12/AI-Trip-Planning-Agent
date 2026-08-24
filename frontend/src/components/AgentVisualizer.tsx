import React from 'react';
import { CloudRain, Database, Cpu, Calculator, ShieldCheck, CheckCircle2 } from 'lucide-react';

interface AgentVisualizerProps {
  loading: boolean;
  completed: boolean;
}

const STEPS = [
  { id: 'weather', name: 'Open-Meteo Weather', icon: CloudRain },
  { id: 'retrieval', name: 'Place Retrieval', icon: Database },
  { id: 'planning', name: 'Gemini Planner', icon: Cpu },
  { id: 'guardrail', name: '₹ Arithmetic Check', icon: Calculator },
  { id: 'critique', name: 'AI Critique Pass', icon: ShieldCheck },
  { id: 'complete', name: 'Persist & Deliver', icon: CheckCircle2 },
];

export const AgentVisualizer: React.FC<AgentVisualizerProps> = ({ loading, completed }) => {
  if (!loading && !completed) return null;

  return (
    <div className="pipeline-container">
      {STEPS.map((step, idx) => {
        const Icon = step.icon;
        let stepClass = 'pipeline-step';
        if (completed) {
          stepClass += ' completed';
        } else if (loading) {
          // Simulate active state
          stepClass += idx === 2 || idx === 3 ? ' active' : ' completed';
        }

        return (
          <div key={step.id} className={stepClass}>
            <div className="step-circle">
              <Icon className="w-4 h-4" />
            </div>
            <span className="step-label">{step.name}</span>
          </div>
        );
      })}
    </div>
  );
};
