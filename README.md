# 🧭 AI Trip-Planning Agent

An intelligent travel planning agent that doesn't just ask an LLM to "make a good trip" — it feeds the model real calendar weather forecasts and concrete ₹ activity costs, checks its work with deterministic arithmetic before anything ships, and supports interactive budget re-balancing.

**Built for AI Agent Engineering | LangGraph + Google Gemini | FastAPI + React (TypeScript + Vite)**

**Live App:** https://ai-trip-planning-agent.onrender.com/app  
**Interactive API Docs:** https://ai-trip-planning-agent.onrender.com/docs  

> Free-tier hosting — first request after idle time takes 30–60s to wake up.

---

## 🚀 Quick Start

### 1. Backend (port 8000)
```bash
python -m venv venv && source venv/bin/activate  # on Windows: .\venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env   # add your free GEMINI_API_KEY from aistudio.google.com/apikey
uvicorn app.main:app --reload
# → API running at http://localhost:8000
```

### 2. Frontend Development (port 3000)
```bash
cd frontend
npm install
npm run dev
# → Vite dev server running at http://localhost:3000
```

### 3. Production Build
```bash
cd frontend && npm run build
# FastAPI serves the compiled React app directly at http://localhost:8000/app
```

### 4. Running Automated Tests
```bash
pytest tests/
```

---

## 🏗️ Architecture

```
AI-Trip-Planning-Agent/
├── app/
│   ├── main.py              ← FastAPI routes, lifespan, error normalization, static SPA serving
│   ├── graph.py             ← LangGraph state graph (6 nodes, cyclic reflection, delta re-planning)
│   ├── validation.py        ← Deterministic budget math, ceiling checks, trip cost aggregation
│   ├── schemas.py           ← Pydantic v2 schemas (TripRequest, Itinerary, BudgetAdjustRequest)
│   ├── weather.py           ← Open-Meteo client (16-day live window + seasonal fallback, WMO codes)
│   ├── db.py                ← SQLite persistence & trip retrieval
│   └── places_data.json     ← Destination catalog with INR costs, durations, indoor/outdoor flags
├── frontend/                ← Modern React 18 + TypeScript + Vite frontend
│   ├── src/
│   │   ├── components/      ← Header, TripForm, AgentVisualizer, BudgetSummary, DayCard, WeatherDrawer
│   │   ├── services/        ← Type-safe API client (planTrip, adjustBudget, getTrip)
│   │   ├── types/           ← TypeScript interfaces for contracts
│   │   ├── App.tsx          ← Interactive stateful application
│   │   └── index.css        ← Sleek dark glassmorphism design system
│   ├── package.json
│   └── vite.config.ts
├── tests/
│   └── test_backend.py      ← Pytest test suite for weather dates, budget validation, and API routes
├── requirements.txt
└── render.yaml
```

The request flows through a 6-node LangGraph pipeline:
`fetch_weather` ➔ `fetch_places` ➔ `plan_itinerary` ➔ `validate_itinerary` ➔ `critique_itinerary` ➔ `save_and_respond`.

Two correction stages can trigger bounded refinement passes (`MAX_REFINEMENT_ATTEMPTS = 1`), guaranteeing hard loop termination while maintaining transparency.

---

## 🧮 How Validation & Budgeting Actually Work

### 1. Arithmetic Budget Guarantee (Pure Python, Zero LLM Hallucination)
```
DayCost = Σ estimated_cost_inr(activity)  for each activity that day
Violation if DayCost > BudgetCeiling
TotalTripCost = Σ DayCost
```

### 2. Concrete Price Ranges & Targets
Instead of abstract labels, the agent uses realistic per-day ceilings:
- **Budget / Backpacker:** ₹1,500 – ₹2,500 / day
- **Moderate / Balanced:** ₹3,500 – ₹5,000 / day
- **Luxury / Premium:** ₹8,000 – ₹12,000+ / day
- **Custom Budget:** Any user-defined ₹ per day or total trip budget.

### 3. Interactive Agentic Budget Adjuster
Users can click **`-₹1,000`**, **`-₹500`**, **`+₹500`**, **`+₹1,000`**, or **`+₹2,000`** directly on the generated itinerary. The agent re-evaluates candidate activities and swaps higher/lower cost items to fit the new ceiling while preserving weather suitability.

### 4. Calendar-Aware Weather Intelligence
- **Live 16-Day Forecast:** Open-Meteo API provides precise daily precipitation probabilities and temperatures for trips within the next 16 days.
- **Seasonal Fallback:** Trips booked further in advance gracefully use regional climate patterns and are transparently tagged as seasonal estimates.
- **Indoor/Outdoor Rule:** If rain probability exceeds 50% on a given day, the agent prioritizes indoor activities (e.g., museums, havelis, cafes) over outdoor treks/beaches.

---

## 🌐 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/plan-trip` | Generate calendar & budget-aware itinerary |
| `POST` | `/adjust-budget` | Dynamically re-balance itinerary for a `+/- ₹` budget delta |
| `GET` | `/trips/{id}` | Fetch previously generated trip by ID |
| `GET` | `/health` | API health check |
| `GET` | `/app` | Live React Frontend UI |
| `GET` | `/docs` | Interactive Swagger API docs |

---

## 🗺️ Destinations Covered

Structured dataset covering real tourist destinations with costs, durations, and indoor/outdoor classifications:

- **Goa** — Baga Beach, Fort Aguada, Casino Royale Cruise, Dudhsagar Falls, Anjuna Flea Market
- **Manali** — Solang Valley, Rohtang Pass, Old Manali Cafes, Hadimba Temple, Jogini Waterfall Trek
- **Jaipur** — Amber Fort, City Palace, Chokhi Dhani, Hawa Mahal, Johari Bazaar
- **Udaipur** — Lake Pichola, Jag Mandir, City Palace Udaipur, Saheliyon Ki Bari, Bagore Ki Haveli
- **Rishikesh** — River Rafting, Beatles Ashram, Laxman Jhula, Triveni Ghat Aarti, Neelkanth Trek

---

## 🔧 Tech Stack

| Layer | Technology |
|---|---|
| **API & Backend** | FastAPI, Uvicorn, Python 3.11+ |
| **Agent Orchestration** | LangGraph, Google Gemini (`gemini-3.6-flash`) |
| **Data Contracts & Validation** | Pydantic v2, Python deterministic math engine |
| **Weather Intelligence** | Open-Meteo Geocoding & Daily Forecast API |
| **Persistence** | SQLite with structured JSON serialization |
| **Frontend UI** | React 18, TypeScript, Vite, Lucide Icons |
| **Testing** | Pytest, FastAPI TestClient |
| **Deployment** | Render Web Service |