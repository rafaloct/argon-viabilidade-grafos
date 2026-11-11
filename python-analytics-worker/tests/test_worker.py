from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_worker_health():
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

def test_worker_irr_metrics():
    # Fluxo do Duty Charque: Ano 0 = -351.712,47 e Anos 1 a 6
    payload = {
        "cashflows": [-351712.47, 191794.13, 128041.51, 171712.73, 213672.64, 255798.99, 261817.91],
        "horizons": [3, 4, 5, 6]
    }
    resp = client.post("/internal/v1/irr-metrics", json=payload)
    assert resp.status_code == 200
    data = resp.json()["metrics"]
    assert "6_years" in data
    # IRR do período total: ~47.16%
    assert data["6_years"]["irr_period_pct"] > 40.0
    # Transformação anual da planilha: ~6.65%
    assert data["6_years"]["tir_anual_equivalente_pct"] > 6.0
