from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_and_scenarios() -> None:
    health = client.get("/api/health")
    scenarios = client.get("/api/scenarios")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert scenarios.status_code == 200
    assert len(scenarios.json()) >= 3


def test_start_step_metrics_and_events_shape() -> None:
    start = client.post("/api/simulations/start", json={"scenario": "baseline", "seed": 123})
    assert start.status_code == 200
    payload = start.json()

    assert payload["run_id"]
    assert payload["width"] > 0
    assert payload["height"] > 0
    assert payload["latest"]["population"] > 0

    step = client.post("/api/simulations/step", json={"run_id": payload["run_id"], "steps": 5})
    assert step.status_code == 200
    stepped = step.json()

    assert stepped["step"] == 5
    assert len(stepped["metrics"]) == 6
    assert isinstance(stepped["events"], list)


def test_compare_experiments_returns_scenario_rows() -> None:
    response = client.get("/api/experiments/compare?steps=3&seed=42")

    assert response.status_code == 200
    rows = response.json()
    assert len(rows) >= 3
    assert {"scenario", "population", "population_peak", "war_average", "collapse_risk_average"} <= set(rows[0])


def test_ai_and_markdown_report_endpoints_fallback_without_key(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    start = client.post("/api/simulations/run", json={"scenario": "baseline", "seed": 321, "steps": 4})
    run_id = start.json()["run_id"]

    ai_test = client.post("/api/ai/test")
    chronicle = client.post("/api/ai/chronicle", json={"run_id": run_id})
    report = client.get(f"/api/report/{run_id}.md")

    assert ai_test.status_code == 200
    assert ai_test.json()["configured"] is False
    assert chronicle.status_code == 200
    assert chronicle.json()["ok"] is False
    assert "Status" in chronicle.json()["chronicle"]
    assert report.status_code == 200
    assert "# Civilization Lab Report" in report.text
