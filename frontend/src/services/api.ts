import { TripPlanResponse, TripRequestPayload, BudgetAdjustPayload } from '../types/trip';

// Allow overriding via environment variable or default to relative path / current host
const API_BASE = (import.meta as any).env?.VITE_API_BASE || '';


export async function planTrip(payload: TripRequestPayload): Promise<TripPlanResponse> {
  const response = await fetch(`${API_BASE}/plan-trip`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    const errorMsg = data.error?.message || `Request failed with status ${response.status}`;
    throw new Error(errorMsg);
  }
  return data;
}

export async function adjustBudget(payload: BudgetAdjustPayload): Promise<{
  success: boolean;
  itinerary: any;
  cost_summary: any;
  daily_budget_ceiling_inr: number;
  adjustment_delta_inr: number;
  validation_issues_still_present: string[];
}> {
  const response = await fetch(`${API_BASE}/adjust-budget`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok || !data.success) {
    const errorMsg = data.error?.message || `Budget adjustment failed`;
    throw new Error(errorMsg);
  }
  return data;
}

export async function getTripById(tripId: number): Promise<any> {
  const response = await fetch(`${API_BASE}/trips/${tripId}`);
  const data = await response.json();
  if (!response.ok || !data.success) {
    throw new Error(data.error?.message || 'Trip not found');
  }
  return data;
}
