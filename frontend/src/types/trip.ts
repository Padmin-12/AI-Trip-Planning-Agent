export interface ActivityItem {
  name: string;
  cost_inr: number;
  duration_hrs?: number;
  indoor?: boolean;
}

export interface DayPlan {
  day: number;
  date?: string;
  date_note?: string;
  weather_note?: string;
  activities: string[];
}

export interface Itinerary {
  destination: string;
  num_days: number;
  start_date?: string;
  end_date?: string;
  days: DayPlan[];
  total_estimated_cost_inr?: number;
}

export interface DayCostBreakdown {
  day: number;
  date?: string;
  date_note?: string;
  weather_note?: string;
  items: ActivityItem[];
  stay_cost_inr?: number;
  food_cost_inr?: number;
  transport_cost_inr?: number;
  activities_cost_inr?: number;
  total_inr: number;
  budget_ceiling_inr: number;
  over_budget: boolean;
  savings_inr: number;
}

export interface CostSummary {
  days: DayCostBreakdown[];
  total_cost_inr: number;
  total_activities_cost_inr?: number;
  total_stay_cost_inr?: number;
  total_food_cost_inr?: number;
  total_transport_cost_inr?: number;
  total_budget_ceiling_inr: number;
  daily_average_cost_inr: number;
  is_within_budget: boolean;
  overall_savings_inr: number;
}


export interface WeatherDay {
  day_index: number;
  date: string;
  formatted_date: string;
  temp_max_c: number;
  temp_min_c: number;
  precipitation_prob_max: number;
  weathercode: number;
  condition: string;
  is_rainy: boolean;
}

export interface WeatherData {
  destination: string;
  start_date: string;
  end_date: string;
  num_days: number;
  is_live_forecast: boolean;
  forecast_summary: string;
  days: WeatherDay[];
}

export interface TripPlanResponse {
  success: boolean;
  trip_id?: number;
  itinerary: Itinerary;
  weather_data?: WeatherData;
  cost_summary: CostSummary;
  daily_budget_ceiling_inr: number;
  places_data?: any[];
  weather_used: boolean;
  validation_issues_found_and_fixed: string[];
  validation_issues_still_present: string[];
  critique_issues_found_and_fixed: string[];
}

export interface TripRequestPayload {
  destination: string;
  start_date?: string;
  end_date?: string;
  num_days?: number;
  budget_tier?: string;
  target_daily_budget_inr?: number;
  target_total_budget_inr?: number;
}

export interface BudgetAdjustPayload {
  destination: string;
  num_days: number;
  start_date?: string;
  end_date?: string;
  itinerary: Itinerary;
  current_daily_budget_inr: number;
  adjustment_delta_inr: number;
  weather_data?: WeatherData;
}
