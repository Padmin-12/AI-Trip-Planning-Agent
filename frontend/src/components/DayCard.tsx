import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Sun, CloudRain, Clock } from 'lucide-react';
import { DayPlan, DayCostBreakdown } from '../types/trip';

interface DayCardProps {
  day: DayPlan;
  costInfo?: DayCostBreakdown;
  index: number;
}

export const DayCard: React.FC<DayCardProps> = ({ day, costInfo, index }) => {
  const [expanded, setExpanded] = useState(true);

  const weatherStr = day.weather_note?.toLowerCase() || '';
  const isRainy =
    weatherStr.includes('rain') ||
    weatherStr.includes('storm') ||
    weatherStr.includes('drizzle') ||
    (weatherStr.match(/(\d+)\s*%/) && parseInt(weatherStr.match(/(\d+)\s*%/)?.[1] || '0', 10) >= 50);

  const dayTotal = costInfo?.total_inr || 0;
  const ceiling = costInfo?.budget_ceiling_inr || 5000;
  const isOver = costInfo?.over_budget || dayTotal > ceiling;

  const totalDuration = costInfo?.items?.reduce((sum, i) => sum + (i.duration_hrs ?? 2), 0) ?? (day.activities.length * 2);

  return (
    <div className="day-card" style={{ animationDelay: `${index * 70}ms` }}>
      <div className="day-header" onClick={() => setExpanded(!expanded)}>
        <div className="day-left-meta">
          <div className="day-badge">Day {String(day.day).padStart(2, '0')}</div>
          <div className="day-date-text">{day.date_note || day.date || `Day ${day.day}`}</div>
          <div className={`day-weather-badge ${isRainy ? 'bad' : 'good'}`}>
            {isRainy ? <CloudRain className="w-3.5 h-3.5" /> : <Sun className="w-3.5 h-3.5" />}
            <span>{day.weather_note || 'Fair Weather'}</span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '12px', color: 'var(--text-muted)' }}>
            <Clock className="w-3.5 h-3.5" />
            {totalDuration} hrs
          </span>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '13px', color: isOver ? 'var(--accent-rose)' : 'var(--text-secondary)' }}>
            ₹{dayTotal.toLocaleString('en-IN')} / ₹{ceiling}
          </span>
          {expanded ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
        </div>
      </div>

      {expanded && (
        <div className="day-content">
          <div className="activities-list">
            {day.activities.map((actName, idx) => {
              const item = costInfo?.items?.find((i) => i.name === actName);
              const cost = item?.cost_inr ?? 0;
              const isIndoor = item?.indoor ?? false;
              const duration = item?.duration_hrs ?? 2;

              return (
                <div key={idx} className="activity-item">
                  <div className="activity-info">
                    <span style={{ color: 'var(--accent-amber)', fontSize: '12px' }}>▸</span>
                    <span className="activity-name">{actName}</span>
                    <span className={isIndoor ? 'tag-indoor' : 'tag-outdoor'}>
                      {isIndoor ? 'Indoor' : 'Outdoor'}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '4px', fontSize: '11px', color: 'var(--text-muted)' }}>
                      <Clock className="w-3 h-3" />
                      {duration} hrs
                    </span>
                  </div>

                  <div className="activity-cost">
                    ₹{cost.toLocaleString('en-IN')}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="day-footer">
            <span style={{ color: 'var(--text-secondary)' }}>
              {day.activities.length} experiences • {totalDuration} hrs planned
            </span>
            <span style={{ color: isOver ? 'var(--accent-rose)' : 'var(--accent-teal)', fontWeight: 600 }}>
              {isOver ? `⚠ Over daily limit by ₹${dayTotal - ceiling}` : `✓ Within budget`}
            </span>
          </div>
        </div>
      )}
    </div>
  );
};

