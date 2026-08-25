import React, { useState, useEffect } from 'react';
import { Calendar, MapPin, Wallet, Sparkles } from 'lucide-react';
import { TripRequestPayload } from '../types/trip';

interface TripFormProps {
  onSubmit: (payload: TripRequestPayload) => void;
  loading: boolean;
}


const BUDGET_TIERS = [
  { id: 'low', name: 'Budget', range: '₹1,500 – ₹2,500 / day', defaultDaily: 2500 },
  { id: 'medium', name: 'Moderate', range: '₹3,500 – ₹5,000 / day', defaultDaily: 5000 },
  { id: 'high', name: 'Luxury', range: '₹8,000 – ₹12,000+ / day', defaultDaily: 12000 },
];

export const TripForm: React.FC<TripFormProps> = ({ onSubmit, loading }) => {
  const [destination, setDestination] = useState('Goa');
  
  const getTodayStr = () => {
    return new Date().toISOString().split('T')[0];
  };

  const getFutureStr = (daysAhead: number) => {
    const d = new Date();
    d.setDate(d.getDate() + daysAhead);
    return d.toISOString().split('T')[0];
  };

  const todayStr = getTodayStr();
  const max16DaysStr = getFutureStr(15); // 16 days live forecast window

  const [startDate, setStartDate] = useState(getFutureStr(1));
  const [endDate, setEndDate] = useState(getFutureStr(4));
  const [numDays, setNumDays] = useState(4);
  const [selectedTier, setSelectedTier] = useState('medium');
  const [isCustomBudget, setIsCustomBudget] = useState(false);
  const [customDailyBudget, setCustomDailyBudget] = useState(4000);

  // Recalculate duration when dates change
  useEffect(() => {
    if (startDate && endDate) {
      const s = new Date(startDate);
      const e = new Date(endDate);
      const diffTime = e.getTime() - s.getTime();
      const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24)) + 1;
      if (diffDays > 0 && diffDays <= 16) {
        setNumDays(diffDays);
      }
    }
  }, [startDate, endDate]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const payload: TripRequestPayload = {
      destination: destination.trim(),
      start_date: startDate,
      end_date: endDate,
      num_days: numDays,
      budget_tier: isCustomBudget ? 'custom' : selectedTier,
      target_daily_budget_inr: isCustomBudget
        ? customDailyBudget
        : BUDGET_TIERS.find((t) => t.id === selectedTier)?.defaultDaily || 5000,
    };
    onSubmit(payload);
  };

  return (
    <div className="glass-panel">
      <form onSubmit={handleSubmit}>
        <div className="form-grid">
          {/* Destination */}
          <div className="form-group">
            <label className="form-label">
              <MapPin className="w-3.5 h-3.5 text-amber-400" />
              Destination
            </label>
            <select
              className="form-select"
              value={destination}
              onChange={(e) => setDestination(e.target.value)}
              required
            >
              <option value="Goa">Goa (Beaches, Forts & Cafes)</option>
              <option value="Manali">Manali (Mountains & Valleys)</option>
              <option value="Jaipur">Jaipur (Forts & Royal Palaces)</option>
              <option value="Udaipur">Udaipur (Lakes & Cultural Shows)</option>
              <option value="Rishikesh">Rishikesh (Ganges & Wellness)</option>
            </select>
          </div>

          {/* Start Date */}
          <div className="form-group">
            <label className="form-label">
              <Calendar className="w-3.5 h-3.5 text-sky-400" />
              Start Date
            </label>
            <input
              type="date"
              className="form-input"
              value={startDate}
              min={todayStr}
              max={max16DaysStr}
              style={{ cursor: 'pointer' }}
              onClick={(e) => (e.target as HTMLInputElement).showPicker?.()}
              onChange={(e) => setStartDate(e.target.value)}
              required
            />
          </div>

          {/* End Date */}
          <div className="form-group">
            <label className="form-label">
              <Calendar className="w-3.5 h-3.5 text-sky-400" />
              End Date ({numDays} {numDays === 1 ? 'Day' : 'Days'})
            </label>
            <input
              type="date"
              className="form-input"
              value={endDate}
              min={startDate}
              max={max16DaysStr}
              style={{ cursor: 'pointer' }}
              onClick={(e) => (e.target as HTMLInputElement).showPicker?.()}
              onChange={(e) => setEndDate(e.target.value)}
              required
            />
          </div>
        </div>

        <p style={{ fontSize: '12px', color: 'var(--text-muted)', marginTop: '-8px', marginBottom: '16px' }}>
          * Real-time weather forecasts are available up to 16 days in advance.
        </p>

        {/* Budget Selection with Clean 1-Word Labels */}
        <div className="form-group" style={{ marginBottom: '20px' }}>
          <label className="form-label">
            <Wallet className="w-3.5 h-3.5 text-emerald-400" />
            Budget Target (Per Day Activities)
          </label>
          <div className="budget-tier-grid">
            {BUDGET_TIERS.map((tier) => (
              <div
                key={tier.id}
                className={`tier-card ${!isCustomBudget && selectedTier === tier.id ? 'selected' : ''}`}
                onClick={() => {
                  setIsCustomBudget(false);
                  setSelectedTier(tier.id);
                }}
              >
                <div className="tier-name">
                  <span>{tier.name}</span>
                  {!isCustomBudget && selectedTier === tier.id && <span style={{ color: 'var(--accent-amber)' }}>✓</span>}
                </div>
                <div className="tier-range">{tier.range}</div>
              </div>
            ))}
          </div>

          <div style={{ marginTop: '10px', display: 'flex', alignItems: 'center', gap: '12px' }}>
            <label style={{ fontSize: '13px', color: 'var(--text-secondary)', cursor: 'pointer', display: 'flex', alignItems: 'center', gap: '6px' }}>
              <input
                type="checkbox"
                checked={isCustomBudget}
                onChange={(e) => setIsCustomBudget(e.target.checked)}
              />
              Or specify exact custom budget:
            </label>
            {isCustomBudget && (
              <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--text-secondary)' }}>₹</span>
                <input
                  type="number"
                  step="500"
                  min="500"
                  max="30000"
                  value={customDailyBudget}
                  onChange={(e) => setCustomDailyBudget(parseInt(e.target.value, 10) || 1000)}
                  className="form-input"
                  style={{ width: '120px', padding: '6px 10px' }}
                />
                <span style={{ fontSize: '12px', color: 'var(--text-muted)' }}>/ day</span>
              </div>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button type="submit" className="btn-primary" disabled={loading}>
            <Sparkles className="w-4 h-4" />
            {loading ? 'Curating Your Itinerary…' : 'Generate Itinerary'}
          </button>
        </div>
      </form>
    </div>
  );
};

