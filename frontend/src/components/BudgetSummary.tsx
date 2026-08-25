import React from 'react';
import { Wallet, ArrowUpRight, ArrowDownRight } from 'lucide-react';
import { CostSummary } from '../types/trip';


interface BudgetSummaryProps {
  costSummary: CostSummary;
  dailyCeiling: number;
  onAdjustBudget: (delta: number) => void;
  adjusting: boolean;
}

export const BudgetSummary: React.FC<BudgetSummaryProps> = ({
  costSummary,
  dailyCeiling,
  onAdjustBudget,
  adjusting,
}) => {
  const isUnder = costSummary.total_cost_inr <= costSummary.total_budget_ceiling_inr;

  return (
    <div className="budget-summary-card">
      <div className="budget-stats-row">
        {/* Total Cost */}
        <div className="stat-box">
          <div className="stat-label">Total Estimated Cost</div>
          <div className="stat-value">₹{costSummary.total_cost_inr.toLocaleString('en-IN')}</div>
        </div>

        {/* Total Ceiling */}
        <div className="stat-box">
          <div className="stat-label">Budget Limit ({costSummary.days.length} Days)</div>
          <div className="stat-value">₹{costSummary.total_budget_ceiling_inr.toLocaleString('en-IN')}</div>
        </div>

        {/* Daily Average */}
        <div className="stat-box">
          <div className="stat-label">Avg Daily Spend</div>
          <div className="stat-value">
            ₹{costSummary.daily_average_cost_inr.toLocaleString('en-IN')}{' '}
            <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>/ ₹{dailyCeiling}</span>
          </div>
        </div>

        {/* Savings / Balance */}
        <div className="stat-box">
          <div className="stat-label">{isUnder ? 'Unused Budget' : 'Budget Exceeded By'}</div>
          <div className={`stat-value ${isUnder ? 'highlight' : ''}`} style={{ color: isUnder ? 'var(--accent-teal)' : 'var(--accent-rose)' }}>
            {isUnder ? `₹${costSummary.overall_savings_inr.toLocaleString('en-IN')}` : `+₹${(costSummary.total_cost_inr - costSummary.total_budget_ceiling_inr).toLocaleString('en-IN')}`}
          </div>
        </div>
      </div>

      {/* Full Trip Category Breakdown */}
      {(costSummary.total_stay_cost_inr || costSummary.total_activities_cost_inr) && (
        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
          gap: '8px',
          margin: '14px 0',
          padding: '10px 14px',
          background: 'rgba(255, 255, 255, 0.03)',
          borderRadius: '8px',
          border: '1px solid rgba(255, 255, 255, 0.06)',
          fontFamily: 'var(--font-mono)',
          fontSize: '12px',
        }}>
          <div style={{ color: 'var(--text-secondary)' }}>
            🏨 Stay: <strong style={{ color: 'var(--text-primary)' }}>₹{(costSummary.total_stay_cost_inr || 0).toLocaleString('en-IN')}</strong>
          </div>
          <div style={{ color: 'var(--text-secondary)' }}>
            🍽️ Meals: <strong style={{ color: 'var(--text-primary)' }}>₹{(costSummary.total_food_cost_inr || 0).toLocaleString('en-IN')}</strong>
          </div>
          <div style={{ color: 'var(--text-secondary)' }}>
            🚗 Travel: <strong style={{ color: 'var(--text-primary)' }}>₹{(costSummary.total_transport_cost_inr || 0).toLocaleString('en-IN')}</strong>
          </div>
          <div style={{ color: 'var(--text-secondary)' }}>
            🎟️ Activities: <strong style={{ color: 'var(--accent-amber)' }}>₹{(costSummary.total_activities_cost_inr || 0).toLocaleString('en-IN')}</strong>
          </div>
        </div>
      )}

      {/* Dynamic Budget Adjustment Section */}
      <div className="adjuster-section">
        <div className="adjuster-label">
          <Wallet className="w-4 h-4 text-emerald-400" />
          <span>Quick Budget Fine-Tuning:</span>
        </div>

        <div className="adjust-btn-group">
          <button
            className="adjust-btn"
            disabled={adjusting}
            onClick={() => onAdjustBudget(-1000)}
            title="Lower budget ceiling by ₹1,000/day"
          >
            <ArrowDownRight className="w-3.5 h-3.5 text-rose-400" />
            -₹1,000
          </button>

          <button
            className="adjust-btn"
            disabled={adjusting}
            onClick={() => onAdjustBudget(-500)}
            title="Lower budget ceiling by ₹500/day"
          >
            <ArrowDownRight className="w-3.5 h-3.5 text-rose-400" />
            -₹500
          </button>

          <button
            className="adjust-btn"
            disabled={adjusting}
            onClick={() => onAdjustBudget(500)}
            title="Increase budget ceiling by ₹500/day"
          >
            <ArrowUpRight className="w-3.5 h-3.5 text-emerald-400" />
            +₹500
          </button>

          <button
            className="adjust-btn"
            disabled={adjusting}
            onClick={() => onAdjustBudget(1000)}
            title="Increase budget ceiling by ₹1,000/day"
          >
            <ArrowUpRight className="w-3.5 h-3.5 text-emerald-400" />
            +₹1,000
          </button>

          <button
            className="adjust-btn"
            disabled={adjusting}
            onClick={() => onAdjustBudget(2000)}
            title="Increase budget ceiling by ₹2,000/day"
          >
            <ArrowUpRight className="w-3.5 h-3.5 text-emerald-400" />
            +₹2,000
          </button>
        </div>
      </div>
    </div>
  );
};

