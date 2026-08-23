# 🧭 AI Trip-Planning Agent

An itinerary planner that doesn't just ask an LLM to "make a good trip" — it hands the model real weather data and real ₹ costs, then checks its work with actual arithmetic before anything ships.

**Built for AI Agent Engineering | LangGraph + Gemini | FastAPI + React**

**Live:** https://ai-trip-planning-agent.onrender.com/app
**API Docs:** https://ai-trip-planning-agent.onrender.com/docs

> Free-tier hosting — first request after idle time takes 30–60s to wake up.

---

## 🚀 Quick Start

**1. Backend (port 8000)**
```bash
cd trip-agent
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your free GEMINI_API_KEY from aistudio.google.com/apikey
uvicorn app.main:app --reload
# → Running at http://localhost:8000
```

**2. Frontend**
```
Open http://localhost:8000/app in a browser — served directly by the API, no separate build.
```

---

## 🏗️ Architecture

```
trip-agent/
├── app/
│   ├── main.py            ← FastAPI routes, error handling
│   ├── graph.py            ← LangGraph pipeline, 6 nodes
│   ├── validation.py        ← deterministic budget + duplicate checks
│   ├── schemas.py           ← Pydantic models
│   ├── weather.py           ← Open-Meteo client
│   ├── db.py                ← SQLite persistence
│   └── places_data.json     ← structured place dataset
├── frontend/
│   └── index.html            ← React UI (CDN, no build step)
├── requirements.txt
└── render.yaml
```

The request flows through 6 nodes: weather → places → LLM planning → structural validation → deterministic budget check → LLM critique → save. Two of those stages can trigger a single bounded refinement pass — capped, never open-ended, and re-verified after the fact instead of trusted blind.

---

## 🧮 How validation actually works

**Budget check (no LLM, pure arithmetic)**
```
DayCost = Σ estimated_cost_inr(activity)  for each activity that day
Violation if DayCost > BudgetCeiling[tier]
```

**Budget ceilings**

| Tier | Ceiling |
|---|---|
| Low | ₹1,500 / day |
| Medium | ₹3,500 / day |
| High | ₹10,000 / day |

If a day comes in over ceiling, the agent triggers one refinement pass — then **re-runs the same check against the corrected output** before deciding anything actually got fixed. A refinement that only half-works gets flagged, not silently accepted.

**Weather judgment (this part genuinely needs the LLM)**
Duplicate places and budget math are deterministic — a for-loop nails those for free. But "should this outdoor trek be swapped for something indoor given an 80% rain forecast" is a judgment call, so that's the one thing the second LLM pass is scoped to check.

---

## 🌐 API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/plan-trip` | Generate a weather + budget-aware itinerary |
| `GET` | `/trips/{id}` | Fetch a previously generated trip |
| `GET` | `/app` | The live frontend |
| `GET` | `/docs` | Interactive API docs |

**Example**
```bash
curl -X POST https://ai-trip-planning-agent.onrender.com/plan-trip \
  -H "Content-Type: application/json" \
  -d '{"destination": "Goa", "num_days": 3, "budget_tier": "medium"}'
```

**Response**
```json
{
  "success": true,
  "trip_id": 1,
  "itinerary": { "destination": "Goa", "num_days": 3, "days": [ ... ] },
  "cost_breakdown": [ ... ],
  "weather_used": true,
  "validation_issues_found_and_fixed": [],
  "critique_issues_found_and_fixed": []
}
```

**Errors** always come back in one shape:
```json
{"success": false, "error": {"code": "UNKNOWN_DESTINATION", "message": "..."}}
```

---

## 🗺️ Destinations covered

Structured dataset, 5 real Indian tourist cities, ~20 places — each with an actual ₹ cost estimate, duration, and indoor/outdoor flag the agent reasons over directly:

- **Goa** — Baga Beach, Fort Aguada, Dudhsagar Falls...
- **Manali** — Solang Valley, Rohtang Pass, Old Manali Cafes...
- **Jaipur** — Amber Fort, City Palace, Chokhi Dhani...
- **Udaipur** — Lake Pichola, Jag Mandir, Bagore Ki Haveli...
- **Rishikesh** — River Rafting, Laxman Jhula, Beatles Ashram...

---

## 🔧 Tech Stack

| Layer | Technology |
|---|---|
| API | FastAPI |
| Agent orchestration | LangGraph |
| LLM | Google Gemini (`gemini-3.6-flash`) |
| Structural validation | Pydantic |
| Weather | Open-Meteo |
| Persistence | SQLite |
| Frontend | React (CDN, no build step) |
| Deployment | Render |

---

## 📈 Roadmap

- [ ] Swap the local dataset for a live Places API
- [ ] Migrate SQLite → Postgres for concurrent writes
- [ ] Structured per-node logging + latency tracking
- [ ] Cache repeated weather/places lookups