import json
import os
from typing import Dict, List

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from agents.negotiator import Negotiator
from scoring import calculate_compromise

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
POSITIONS_FILE = os.path.join(BASE_DIR, "data", "trade_positions.json")
LOG_PATH = os.getenv("NEGOTIATION_LOG", os.path.join(BASE_DIR, "negotiation_log.json"))
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
COMPROMISE_THRESHOLD = float(os.getenv("COMPROMISE_THRESHOLD", "0.6"))

with open(POSITIONS_FILE, "r", encoding="utf-8") as file:
    POSITIONS = json.load(file)

usa_agent = Negotiator("usa", POSITIONS["usa"], OLLAMA_BASE_URL)
china_agent = Negotiator("china", POSITIONS["china"], OLLAMA_BASE_URL)

app = FastAPI(title="AI Negotiation Agents", version="1.0.0")


class NegotiateRequest(BaseModel):
    issue: str
    rounds: int = 3


def append_log(entry: dict) -> None:
    """Append a negotiation entry to the persistent log file (JSON array)."""
    entries: List[dict] = []
    if os.path.exists(LOG_PATH):
        try:
            with open(LOG_PATH, "r", encoding="utf-8") as file:
                existing = json.load(file)
            if isinstance(existing, list):
                entries = existing
        except (json.JSONDecodeError, OSError):
            entries = []
    entries.append(entry)
    with open(LOG_PATH, "w", encoding="utf-8") as file:
        json.dump(entries, file, indent=2, ensure_ascii=False)


async def run_negotiation(issue: str, rounds: int) -> List[Dict]:
    """Alternate turns between the USA and China agents for the requested rounds."""
    history: List[Dict] = []
    for i in range(1, rounds + 1):
        usa_proposal = await usa_agent.make_proposal(issue, history)
        history_with_usa = history + [{"round": i, "usa_proposal": usa_proposal}]
        china_response = await china_agent.make_proposal(issue, history_with_usa)
        history.append(
            {"round": i, "usa_proposal": usa_proposal, "china_response": china_response}
        )
    return history


@app.get("/")
def root():
    return {"service": "ai-negotiation-agents", "status": "running"}


@app.post("/negotiate")
async def negotiate(request: NegotiateRequest):
    rounds = max(1, request.rounds)
    try:
        history = await run_negotiation(request.issue, rounds)
    except Exception as exc:
        return JSONResponse(
            status_code=503, content={"detail": f"Negotiation failed: {exc}"}
        )

    score = float(calculate_compromise(history, POSITIONS))
    agreement_reached = score > COMPROMISE_THRESHOLD
    last_round = history[-1]
    final_terms = (
        f"USA final proposal: {last_round['usa_proposal']} | "
        f"China final response: {last_round['china_response']}"
    )

    outcome = {
        "agreement_reached": agreement_reached,
        "final_terms": final_terms,
        "compromise_score": score,
    }
    response_payload = {"rounds": history, "outcome": outcome}

    append_log({"issue": request.issue, **response_payload})
    return response_payload
