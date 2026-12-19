from fastapi.testclient import TestClient

from src.issue_rag.api import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200


def test_ask_empty_question():
    r = client.post("/ask", json={"question": "   ", "top_k": 3})
    assert r.status_code == 400


def test_top_k_too_large():
    r = client.post("/ask", json={"question": "x", "top_k": 1000})
    assert r.status_code == 422
