# AI Trip-Planning Agent

Minimal end-to-end agentic trip planner. Given a destination, trip length, and
budget tier, returns a day-wise itinerary that factors in real weather and
real budget arithmetic — not a single LLM-call wrapper, and not an LLM asked
to do things ordinary code does more reliably.

## Architecture

`POST /plan-trip` runs a 6-node LangGraph:

```
fetch_weather → fetch_places → plan_itinerary → validate_itinerary → critique_itinerary → save_and_respond
```

- **fetch_weather** — calls Open-Meteo (free, no API key) for a day-by-day forecast.
  Retries once on failure, then soft-fails to `weather_data = None` and continues —
  a missing forecast is not a reason to kill the whole request.
- **fetch_places** — reads from a stub local JSON of ~20 real places across 5 cities
  (Goa, Manali, Jaipur, Udaipur, Rishikesh), each with a real `estimated_cost_inr`,
  `duration_hrs`, and `indoor` flag — structured data the agent can actually reason
  and compute over, not just a name string.
- **plan_itinerary** — the reasoning step. Sends weather + places + budget tier to
  Gemini (free tier, `gemini-3.6-flash`) in JSON mode, then structurally validates
  the result against a Pydantic `Itinerary` schema — catching wrong shape (missing
  field, wrong type), not just invalid JSON syntax. Retries once, strict, on either
  failure before returning a clean structured error.
- **validate_itinerary** — deterministic, zero LLM calls. Checks things with a
  single correct answer: does the day count match the request, is any place
  repeated, does each day's real computed cost (summed from actual `estimated_cost_inr`
  figures) exceed the requested budget tier's ceiling. If it finds a real violation,
  triggers one refinement pass with the specific issues fed back to the model.
- **critique_itinerary** — an LLM call, deliberately scoped to judgment calls a
  for-loop can't make: does an outdoor activity make sense on a day with heavy
  rain, is a day's pacing balanced given each place's `duration_hrs`. It does
  **not** re-check duplicates or budget math — that's already handled
  deterministically upstream, for free. Can also trigger one refinement pass.
- **save_and_respond** — persists the trip to SQLite and returns the itinerary.

Both correction stages are capped at one refinement attempt each
(`MAX_REFINEMENT_ATTEMPTS = 1`), so the graph has a hard termination guarantee:
worst case is 3 total LLM calls (plan, validate-refine, critique-refine), never
an unbounded loop.

## Why an agent, not a script

Each node owns its own failure contract independently — weather soft-fails,
the LLM step hard-fails loudly after one retry, and both correction stages
retry-with-feedback exactly once before shipping what they have. A single
script would either crash on any hiccup or silently swallow every error the
same way. More importantly: the graph deliberately puts deterministic checks
(day count, duplicates, budget arithmetic) in plain Python and reserves the
LLM for genuine judgment calls (does this activity fit the weather). That
split — not the node count — is the actual argument for calling this an
agent workflow rather than a fully autonomous one, and it's a conscious
engineering choice, not an attempt to look more "AI."

## Error contract

Every error response has the same shape:
```json
{"success": false, "error": {"code": "UNKNOWN_DESTINATION", "message": "..."}}
```
Codes: `UNKNOWN_DESTINATION` (400), `INVALID_REQUEST` (422),
`LLM_GENERATION_FAILED` (500), `TRIP_NOT_FOUND` (404). No raw exception text
or stack trace is ever returned to the client.

## Frontend demo

`frontend/index.html` is a standalone page (no build step, no framework) that
calls the running API and renders the itinerary as a set of boarding-pass-style
day cards, color-coded by weather. Open it directly in a browser while the API
is running locally, or update `API_BASE` at the top of the `<script>` block to
point at the deployed URL.

## Tech stack

- FastAPI (API layer)
- LangGraph (agent orchestration / state machine)
- Pydantic (structural validation of LLM output)
- Google Gemini API, free tier (itinerary reasoning + critique)
- Open-Meteo (free weather API, no key required)
- SQLite (persistence)
- Render (deployment — fill in live URL after deploy)

## Run locally

```bash
git clone <repo-url>
cd trip-agent
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in your real GEMINI_API_KEY (free, from aistudio.google.com/apikey)
uvicorn app.main:app --reload
```

## API

**POST /plan-trip**
```bash
curl -X POST https://<your-live-url>/plan-trip \
  -H "Content-Type: application/json" \
  -d '{"destination": "Goa", "num_days": 3, "budget_tier": "medium"}'
```

**GET /trips/{id}**
```bash
curl https://<your-live-url>/trips/1
```

## Known limitations (scoped deliberately, not oversights)

- Places data is a stub JSON covering 5 test cities, not a live places API.
- No auth / rate limiting — not needed for a demo endpoint.
- SQLite is file-based — free-tier hosts often reset the filesystem on
  redeploy, so trip history isn't guaranteed to survive across deploys.
  A production version would move to Postgres.
- Budget ceilings (`app/validation.py`) are simple flat per-day figures, not
  a real trip-economics model — enough to catch a genuine tier violation,
  not to price an actual trip.
- Each correction stage refines at most once — a deliberate cap to keep
  latency and API usage bounded, not an oversight.

## Live demo

<!-- Fill in Sunday: live URL, and optional 60-sec Loom link -->
