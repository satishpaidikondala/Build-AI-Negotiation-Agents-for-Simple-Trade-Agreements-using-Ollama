# Build AI Negotiation Agents for Simple Trade Agreements using Ollama

A multi-agent system where two autonomous LLM agents — representing the **USA** and **China** — negotiate a simple trade agreement over several rounds. The negotiation is orchestrated by a **FastAPI** backend, powered by **Ollama** (Llama 3) running fully locally, containerized with **Docker**, stateful via persistent JSON logs, and scored by a deterministic heuristic.

No cloud APIs, no external dependencies at runtime — everything runs on your own hardware.

---

## Features

- **Multi-agent orchestration** — a FastAPI orchestrator routes messages between two independent negotiator agents across N rounds.
- **Prompt-engineered personas** — each agent is given its country's priorities, flexibilities, and red lines, and instructed to reason before proposing (chain-of-thought style), with strictly constrained single-sentence output.
- **Local, privacy-preserving LLM** — Llama 3 runs inside your own Ollama container; no data leaves your machine.
- **Deterministic compromise scoring** — a keyword-heuristic (`scoring.py`) evaluates the negotiation outcome into a normalized 0.0–1.0 score, no LLM required.
- **Persistent state** — every negotiation is appended to `negotiation_log.json`.
- **Resilient** — async HTTP with timeouts, retries, and exponential backoff against the LLM.
- **Fully testable** — a pytest suite (FastAPI `TestClient` + stubbed agents) verifies schemas, round counts, priorities, scoring, and logging.

---

## Architecture

```
Persistent Storage (volume) ──► Ollama Container ──► Agent Logic (Python) ──► FastAPI API Service
                                                                                    ▲
                                                                                    │ POST /negotiate
                                                                              Client (curl / Postman)

  ┌────────────────────────────────────────────────────────────────────────┐
  │                          FastAPI Orchestrator                          │
  │  ├── Compromise Scorer (scoring.py)                                    │
  │  ├── State Logger (negotiation_log.json)                               │
  │  ├── USA Negotiator Agent  ──►  Ollama  ──►  Llama 3                   │
  │  └── China Negotiator Agent ──►  Ollama  ──►  Llama 3                   │
  │                       ▲                         ▲                       │
  │                       └──── data/trade_positions.json                   │
  └────────────────────────────────────────────────────────────────────────┘
```

The flow per request: the orchestrator extracts `issue` and `rounds`, reads the initial positions, runs the round loop (USA proposes → China responds → history grows), evaluates the full history with the compromise scorer, appends the state to the log, and returns the final JSON payload.

---

## Prerequisites

- **Docker** with **Docker Compose** (v2) — [install Docker](https://docs.docker.com/get-docker/)
- ~5 GB free disk space for the `llama3` model image
- A working internet connection on the **first** `docker compose up` (to pull the base images and the model; everything after that is offline)

No local Python, Node, or Ollama installation is required — everything runs in containers.

---

## Quick Start (one command)

```bash
docker compose up
```

That's it. This will:

1. Start the **Ollama** service, wait until it is healthy, and automatically pull the `llama3` model.
2. Build and start the **API** service on `http://localhost:8000`.
3. Mount `./data` (initial trade positions) into the API container.

Verify the service is up:

```bash
curl http://localhost:8000/
# {"service":"ai-negotiation-agents","status":"running"}
```

Run a negotiation (2 rounds):

```bash
curl -X POST http://localhost:8000/negotiate \
  -H "Content-Type: application/json" \
  -d '{"issue":"Technology Tariffs","rounds":2}'
```

> **Note on first run:** the Ollama service downloads the `llama3` model on startup, which can take a few minutes depending on your connection. The API container waits for Ollama to become healthy before starting, so a negotiation will not fail with a connection error — but wait until you see `Healthy` status before calling `/negotiate`.

### Windows PowerShell

```powershell
Invoke-RestMethod -Uri "http://localhost:8000/negotiate" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"issue":"Technology Tariffs","rounds":2}'
```

---

## API Reference

### `POST /negotiate`

Runs the multi-round negotiation simulation between the USA and China agents.

**Request body**

```json
{
  "issue": "Technology Tariffs",
  "rounds": 3
}
```

| Field  | Type   | Required | Default | Description                          |
| ------ | ------ | -------- | ------- | ------------------------------------ |
| `issue`| string | yes      | —       | The topic to negotiate               |
| `rounds`| int    | no       | `3`     | Number of negotiation rounds (>= 1)  |

**Success response — `200 OK`**

```json
{
  "rounds": [
    {
      "round": 1,
      "usa_proposal": "The United States proposes reducing tariffs on technology products...",
      "china_response": "China accepts greater market access for agricultural products..."
    }
  ],
  "outcome": {
    "agreement_reached": true,
    "final_terms": "USA final proposal: ... | China final response: ...",
    "compromise_score": 0.83
  }
}
```

**Example using `jq`:**

```bash
curl -s -X POST http://localhost:8000/negotiate \
  -H "Content-Type: application/json" \
  -d '{"issue":"Technology Tariffs","rounds":3}' | jq '.outcome'
```

---

## Changing the Negotiation Topic

The agents' goals are **declarative** — they live entirely in `data/trade_positions.json`, not in code. To switch the negotiation from *Technology Tariffs* to *Agricultural Subsidies*, just edit that file:

```json
{
  "usa": {
    "priorities": ["Reduce subsidies on agricultural exports", "..."],
    "flexibility": { "subsidies": 0.6 },
    "red_lines": ["..."]
  },
  "china": { "priorities": ["..."] }
}
```

No Python code changes are needed.

---

## Environment Variables

All variables have sensible defaults and are documented in [`.env.example`](.env.example). Copy it to `.env` only if you need to override anything — the system works out of the box with `docker compose up`.

| Variable                | Default                     | Description                                             |
| ----------------------- | --------------------------- | ------------------------------------------------------- |
| `OLLAMA_BASE_URL`       | `http://localhost:11434`    | Base URL of the Ollama LLM service (inside Compose: `http://ollama:11434`) |
| `OLLAMA_MODEL`          | `llama3`                    | Model served by Ollama (e.g. `llama3`, `llama3.2`, `mistral`, `gemma`) |
| `OLLAMA_TIMEOUT`        | `120`                       | Timeout (seconds) for each LLM HTTP call                |
| `OLLAMA_MAX_RETRIES`    | `3`                         | Retries with exponential backoff for transient failures |
| `OLLAMA_TEMPERATURE`    | `0.4`                       | Sampling temperature (lower = more deterministic)       |
| `NEGOTIATION_LOG`       | `negotiation_log.json`      | Path to the persistent negotiation log                  |
| `COMPROMISE_THRESHOLD`  | `0.6`                       | Score above which `agreement_reached` is `true`         |

> No real secrets are required or included — this project has none.

---

## Running the Tests

Execute the pytest suite inside the running API container:

```bash
docker compose exec api pytest
```

Or, without bringing the full stack up first (uses stubbed agents, no LLM needed):

```bash
docker compose run --rm --no-deps api pytest -v
```

The suite verifies:

- `/negotiate` returns exactly the requested number of rounds (`rounds: 3` → array length 3; `rounds: 1` → length 1)
- Each round object contains non-empty `usa_proposal` and `china_response`
- `outcome` has the exact keys `agreement_reached`, `final_terms`, `compromise_score` with correct types
- `compromise_score` is normalized to `[0.0, 1.0]`
- Agent proposals genuinely reference the priorities from `data/trade_positions.json` (e.g. USA → "tariffs"/"IP", China → "market access")
- Negotiations are appended to `negotiation_log.json`
- The `calculate_compromise` heuristic returns a normalized float

---

## Project Structure

```
project-root/
├── agents/
│   └── negotiator.py          # Negotiator class + async Ollama integration
├── data/
│   └── trade_positions.json   # Initial positions, flexibilities, priorities, red lines
├── tests/
│   └── test_negotiation.py    # Pytest suite (FastAPI TestClient + logic tests)
├── scripts/
│   └── ollama-entrypoint.sh   # Pulls the model, then keeps Ollama serving
├── .dockerignore
├── .env.example               # Documented environment variables (no secrets)
├── docker-compose.yml         # api + ollama services, volumes, healthchecks
├── Dockerfile                 # python:3.11-slim image for the API service
├── main.py                    # FastAPI app entry point + /negotiate routing
├── requirements.txt           # fastapi, uvicorn, httpx, pydantic, pytest
├── scoring.py                 # Heuristic calculate_compromise (0.0–1.0)
└── README.md
```

---

## How It Works

1. **`POST /negotiate`** receives `{"issue": ..., "rounds": N}`.
2. The orchestrator loads the two agents (configured at startup from `data/trade_positions.json`).
3. A loop alternates turns — the USA agent proposes, the China agent responds to the updated history — for exactly N rounds.
4. Each agent builds a persona-driven prompt (country, priorities, flexibility, red lines, full history, chain-of-thought instruction) and calls the local Ollama LLM asynchronously with timeout + retry/backoff.
5. `calculate_compromise` scans the full history for concession vs. combative keywords and returns a normalized score.
6. `agreement_reached = score > COMPROMISE_THRESHOLD`.
7. The rounds + outcome are appended to `negotiation_log.json` and returned as JSON.

---

## License

Copyright © 2025–26 Satish Paidikondala. All rights reserved.
