import React, { useState } from 'react';
import { Header } from './components/Header';
import { TripForm } from './components/TripForm';
import { AgentVisualizer } from './components/AgentVisualizer';
import { BudgetSummary } from './components/BudgetSummary';
import { DayCard } from './components/DayCard';
import { CorrectionBadges } from './components/CorrectionBadges';
import { WeatherDrawer } from './components/WeatherDrawer';
import { planTrip, adjustBudget } from './services/api';
import { TripPlanResponse, TripRequestPayload, BudgetAdjustPayload } from './types/trip';
import { Copy, Check, Sparkles, AlertCircle } from 'lucide-react';

export const App: React.FC = () => {
  const [loading, setLoading] = useState<boolean>(false);
  const [adjusting, setAdjusting] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<string>('');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [tripResult, setTripResult] = useState<TripPlanResponse | null>(null);
  const [copied, setCopied] = useState<boolean>(false);

  const handlePlanTrip = async (payload: TripRequestPayload) => {
    setLoading(true);
    setErrorMessage(null);
    setStatusMessage('Connecting to LangGraph agent: fetching weather, querying places, planning, and running arithmetic check…');
    setTripResult(null);

    try {
      const data = await planTrip(payload);
      setTripResult(data);
      setStatusMessage(`Trip #${data.trip_id || 'new'} generated successfully! Guaranteed within budget ceiling.`);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to generate itinerary. Please try again.');
      setStatusMessage('');
    } finally {
      setLoading(false);
    }
  };

  const handleAdjustBudget = async (delta: number) => {
    if (!tripResult) return;
    setAdjusting(true);
    setErrorMessage(null);
    setStatusMessage(`Adjusting itinerary budget by ${delta > 0 ? '+' : ''}₹${delta}… Agent is re-balancing activities…`);

    try {
      const payload: BudgetAdjustPayload = {
        destination: tripResult.itinerary.destination,
        num_days: tripResult.itinerary.num_days,
        start_date: tripResult.itinerary.start_date,
        end_date: tripResult.itinerary.end_date,
        itinerary: tripResult.itinerary,
        current_daily_budget_inr: tripResult.daily_budget_ceiling_inr,
        adjustment_delta_inr: delta,
        weather_data: tripResult.weather_data,
      };

      const res = await adjustBudget(payload);
      setTripResult({
        ...tripResult,
        itinerary: res.itinerary,
        cost_summary: res.cost_summary,
        daily_budget_ceiling_inr: res.daily_budget_ceiling_inr,
        validation_issues_still_present: res.validation_issues_still_present || [],
      });
      setStatusMessage(`Itinerary adjusted to new budget ceiling of ₹${res.daily_budget_ceiling_inr}/day.`);
    } catch (err: any) {
      setErrorMessage(err.message || 'Failed to adjust budget.');
    } finally {
      setAdjusting(false);
    }
  };

  const handleCopySummary = () => {
    if (!tripResult) return;
    const { itinerary, cost_summary } = tripResult;
    let text = `🧭 ${itinerary.destination} Trip Plan (${itinerary.num_days} Days)\n`;
    text += `Total Budget: ₹${cost_summary.total_cost_inr} / ₹${cost_summary.total_budget_ceiling_inr}\n\n`;

    itinerary.days.forEach((day) => {
      text += `📅 Day ${day.day} (${day.date_note || day.date || ''}) - ${day.weather_note}\n`;
      day.activities.forEach((act) => {
        text += `  • ${act}\n`;
      });
      text += `\n`;
    });

    navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="app-container">
      <Header />

      <TripForm onSubmit={handlePlanTrip} loading={loading || adjusting} />

      <AgentVisualizer loading={loading || adjusting} completed={!!tripResult && !loading && !adjusting} />

      {/* Status or Error Notice */}
      {statusMessage && !errorMessage && (
        <div style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: 'var(--accent-teal)', marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '6px' }}>
          <Sparkles className="w-4 h-4" />
          <span>{statusMessage}</span>
        </div>
      )}

      {errorMessage && (
        <div style={{ padding: '12px 16px', background: 'var(--accent-rose-glow)', border: '1px solid rgba(244, 63, 94, 0.4)', borderRadius: 'var(--radius-sm)', color: 'var(--accent-rose)', marginBottom: '20px', display: 'flex', alignItems: 'center', gap: '8px', fontFamily: 'var(--font-mono)', fontSize: '13px' }}>
          <AlertCircle className="w-4 h-4" />
          <span>{errorMessage}</span>
        </div>
      )}

      {/* Itinerary Results */}
      {tripResult && (
        <div style={{ marginTop: '16px' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px' }}>
            <h2 style={{ fontSize: '18px', fontWeight: 700, fontFamily: 'var(--font-mono)', letterSpacing: '-0.01em' }}>
              📍 {tripResult.itinerary.destination.toUpperCase()} ITINERARY
            </h2>

            <button
              onClick={handleCopySummary}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '6px 12px',
                background: 'var(--bg-card)',
                border: '1px solid var(--border-color)',
                borderRadius: 'var(--radius-sm)',
                color: 'var(--text-primary)',
                fontFamily: 'var(--font-mono)',
                fontSize: '12px',
                cursor: 'pointer',
              }}
            >
              {copied ? <Check className="w-3.5 h-3.5 text-teal-400" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copied ? 'Copied!' : 'Copy Summary'}</span>
            </button>
          </div>

          <CorrectionBadges
            validationIssuesFixed={tripResult.validation_issues_found_and_fixed}
            critiqueIssuesFixed={tripResult.critique_issues_found_and_fixed}
            remainingIssues={tripResult.validation_issues_still_present}
          />

          <WeatherDrawer weatherData={tripResult.weather_data} />

          <BudgetSummary
            costSummary={tripResult.cost_summary}
            dailyCeiling={tripResult.daily_budget_ceiling_inr}
            onAdjustBudget={handleAdjustBudget}
            adjusting={adjusting}
          />

          <div style={{ marginTop: '20px' }}>
            {tripResult.itinerary.days.map((day, idx) => (
              <DayCard
                key={day.day}
                day={day}
                index={idx}
                costInfo={tripResult.cost_summary.days.find((d) => d.day === day.day)}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
