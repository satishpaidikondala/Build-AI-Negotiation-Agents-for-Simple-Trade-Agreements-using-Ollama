"""Pytest suite for the negotiation API endpoints and scoring logic."""

import json

import pytest
from fastapi.testclient import TestClient

import main
from scoring import calculate_compromise

USA_STUB = (
    "The USA agrees to lower tariffs on technology products and strengthen "
    "intellectual property (IP) protection clauses."
)
CHINA_STUB = (
    "China accepts greater market access for agricultural products and agrees "
    "to ease restrictions on technology transfer."
)


class StubNegotiator:
    """Deterministic stand-in for the LLM-backed Negotiator."""

    def __init__(self, country: str, response: str):
        self.country = country
        self.response = response

    async def make_proposal(self, issue: str, history: list):
        return self.response


@pytest.fixture
def client(monkeypatch, tmp_path):
    main.LOG_PATH = str(tmp_path / "negotiation_log.json")
    monkeypatch.setattr(
        "main.usa_agent", StubNegotiator("usa", USA_STUB)
    )
    monkeypatch.setattr(
        "main.china_agent", StubNegotiator("china", CHINA_STUB)
    )
    return TestClient(main.app)


def _post(client, issue="Technology Tariffs", rounds=2):
    response = client.post(
        "/negotiate", json={"issue": issue, "rounds": rounds}
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_negotiate_returns_200_and_schema(client):
    data = _post(client, rounds=2)
    assert set(data.keys()) == {"rounds", "outcome"}


def test_negotiate_rounds_three_returns_exact_length(client):
    data = _post(client, rounds=3)
    assert len(data["rounds"]) == 3


def test_negotiate_rounds_one_returns_exact_length(client):
    data = _post(client, rounds=1)
    assert len(data["rounds"]) == 1


def test_round_objects_contain_both_agents(client):
    data = _post(client, rounds=2)
    for round_entry in data["rounds"]:
        assert "usa_proposal" in round_entry
        assert "china_response" in round_entry
        assert isinstance(round_entry["usa_proposal"], str)
        assert isinstance(round_entry["china_response"], str)
        assert round_entry["usa_proposal"].strip()
        assert round_entry["china_response"].strip()


def test_outcome_contains_required_keys_and_types(client):
    outcome = _post(client, rounds=2)["outcome"]
    assert set(outcome.keys()) == {
        "agreement_reached",
        "final_terms",
        "compromise_score",
    }
    assert isinstance(outcome["agreement_reached"], bool)
    assert isinstance(outcome["final_terms"], str)
    assert isinstance(outcome["compromise_score"], float)


def test_compromise_score_is_normalized(client):
    outcome = _post(client, rounds=2)["outcome"]
    score = outcome["compromise_score"]
    assert isinstance(score, (int, float))
    assert 0.0 <= score <= 1.0


def test_agents_reference_initial_priorities(client):
    data = _post(client, rounds=2)
    usa_text = " ".join(r["usa_proposal"] for r in data["rounds"]).lower()
    china_text = " ".join(r["china_response"] for r in data["rounds"]).lower()
    assert ("tariff" in usa_text) or (
        "ip" in usa_text or "intellectual" in usa_text
    )
    assert "market access" in china_text


def test_positions_loaded_from_json_file():
    assert "usa" in main.POSITIONS
    assert "china" in main.POSITIONS
    assert any(
        "tariff" in p.lower()
        for p in main.POSITIONS["usa"]["priorities"]
    )
    assert any(
        "market access" in p.lower()
        for p in main.POSITIONS["china"]["priorities"]
    )


def test_calculate_compromise_returns_normalized_float():
    history = [
        {
            "round": 1,
            "usa_proposal": "We refuse to lower tariffs.",
            "china_response": "We demand market access.",
        },
        {
            "round": 2,
            "usa_proposal": "We agree to reduce tariffs.",
            "china_response": "We accept market access terms.",
        },
    ]
    score = calculate_compromise(history, {})
    assert isinstance(score, float)
    assert 0.0 <= score <= 1.0
    assert score >= 0.5


def test_negotiation_is_logged_to_file(client):
    _post(client, issue="Log me", rounds=2)
    with open(main.LOG_PATH, "r", encoding="utf-8") as file:
        entries = json.load(file)
    assert isinstance(entries, list)
    assert len(entries) == 1
    assert entries[0]["issue"] == "Log me"
    assert len(entries[0]["rounds"]) == 2
    assert "outcome" in entries[0]
