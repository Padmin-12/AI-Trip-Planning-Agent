import React, { useState } from 'react';
import { CloudSun, Info, Droplets } from 'lucide-react';
import { WeatherData } from '../types/trip';


interface WeatherDrawerProps {
  weatherData?: WeatherData;
}

export const WeatherDrawer: React.FC<WeatherDrawerProps> = ({ weatherData }) => {
  const [isOpen, setIsOpen] = useState(false);

  if (!weatherData) return null;

  return (
    <div style={{ marginBottom: '20px' }}>
      <div
        onClick={() => setIsOpen(!isOpen)}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '8px',
          padding: '8px 14px',
          background: 'var(--bg-card)',
          border: '1px solid var(--border-color)',
          borderRadius: 'var(--radius-sm)',
          cursor: 'pointer',
          fontFamily: 'var(--font-mono)',
          fontSize: '12px',
          color: 'var(--accent-blue)',
        }}
      >
        <CloudSun className="w-4 h-4" />
        <span>
          Weather Source: {weatherData.forecast_summary} ({weatherData.is_live_forecast ? '🟢 Live Open-Meteo' : '🟡 Seasonal Estimate'})
        </span>
        <span style={{ fontSize: '10px', color: 'var(--text-muted)' }}>{isOpen ? '▲ Hide' : '▼ View Details'}</span>
      </div>

      {isOpen && (
        <div
          style={{
            marginTop: '12px',
            padding: '16px',
            background: 'var(--bg-card)',
            border: '1px solid var(--border-color)',
            borderRadius: 'var(--radius-md)',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', marginBottom: '12px', fontSize: '12px', color: 'var(--text-secondary)' }}>
            <Info className="w-3.5 h-3.5" />
            <span>
              {weatherData.is_live_forecast
                ? 'Accurate daily forecast fetched directly for your trip calendar window.'
                : 'Note: Live Open-Meteo forecasts are available within 16 days of trip dates. Historical climate trends were used to sequence indoor/outdoor activities.'}
            </span>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))',
              gap: '10px',
            }}
          >
            {weatherData.days.map((day) => (
              <div
                key={day.day_index}
                style={{
                  padding: '10px',
                  background: 'var(--bg-dark)',
                  border: '1px solid rgba(255,255,255,0.05)',
                  borderRadius: 'var(--radius-sm)',
                  textAlign: 'center',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                <div style={{ fontSize: '11px', color: 'var(--text-secondary)' }}>{day.formatted_date}</div>
                <div style={{ fontSize: '13px', fontWeight: 600, margin: '4px 0', color: day.is_rainy ? 'var(--accent-rose)' : 'var(--text-primary)' }}>
                  {day.condition}
                </div>
                <div style={{ fontSize: '11px', color: 'var(--text-muted)' }}>
                  {day.temp_min_c}°C – {day.temp_max_c}°C
                </div>
                <div style={{ fontSize: '10px', color: 'var(--accent-blue)', marginTop: '4px', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '3px' }}>
                  <Droplets className="w-3 h-3" />
                  {day.precipitation_prob_max}% rain
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
