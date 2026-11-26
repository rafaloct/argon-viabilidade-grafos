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


def test_worker_irr_batch_multi_series():
    """Batch M68: N séries em UMA chamada — principal, descontada, FCFF/FCFE
    e cenários de estresse; erro por-item não derruba o lote."""
    main = [-377694.14, 191794.10, 122845.18, 166516.39, 208476.31, 250602.66, 261817.91]
    fcff = [-377694.14, 108519.39, 218367.19, 279102.49, 339282.99, 399463.49, 428732.90]
    fcfe = [-152793.22, 191794.10, 122845.18, 166516.39, 208476.31, 250602.66, 261817.91]
    stress_receita = [-377694.14, 150000.0, 80000.0, 120000.0, 160000.0, 200000.0, 210000.0]
    resp = client.post("/api/v1/analytics/irr-batch", json={
        "requests": [
            {"id": "main", "cashflows": main, "horizons": [3, 4, 5, 6]},
            {"id": "fcff", "cashflows": fcff},
            {"id": "fcfe", "cashflows": fcfe},
            {"id": "stress_receita_-10pct", "cashflows": stress_receita},
            {"id": "serie_vazia", "cashflows": []},
        ]
    })
    assert resp.status_code == 200
    results = resp.json()["results"]

    # Série principal: métricas por horizonte + TIR do período (~42.42%)
    assert set(results["main"]["metrics"].keys()) == {"3_years", "4_years", "5_years", "6_years"}
    assert abs(results["main"]["irr_period_pct"] - 42.42) < 0.5
    assert abs(results["main"]["metrics"]["6_years"]["irr_period_pct"] - 42.42) < 0.5

    # FCFF/FCFE: TIR do projeto ~53.98% / do acionista ~113.16%
    assert abs(results["fcff"]["irr_period_pct"] - 53.98) < 1.0
    assert abs(results["fcfe"]["irr_period_pct"] - 113.16) < 2.0
    # Default horizon = período completo (6 anos)
    assert set(results["fcff"]["metrics"].keys()) == {"6_years"}

    # Cenário de estresse com label arbitrária é resolvido
    assert results["stress_receita_-10pct"]["irr_period_pct"] is not None

    # Item inválido não derruba o lote
    assert results["serie_vazia"]["irr_period_pct"] is None
    assert "error" in results["serie_vazia"]


def test_worker_irr_multi_raiz_emite_warning_e_tirm():
    """FILA-TIR-01: fluxo não convencional [-100, 230, -132] (raízes 10% e
    20% a.a.) → tir_status=multiplas_raizes + MULTIPLE_IRR_WARNING + TIRM."""
    resp = client.post("/api/v1/analytics/irr-batch", json={
        "finance_rate": 0.12,
        "reinvest_rate": 0.12,
        "requests": [
            {"id": "multi", "cashflows": [-100.0, 230.0, -132.0]},
            {"id": "simples", "cashflows": [-100.0, 60.0, 60.0, 60.0]},
        ],
    })
    assert resp.status_code == 200
    results = resp.json()["results"]

    multi = results["multi"]
    assert multi["tir_status"] == "multiplas_raizes"
    assert multi["irr_period_pct"] is None
    assert "MULTIPLE_IRR_WARNING" in multi["irr_warnings"]
    assert len(multi["tir_raizes_pct"]) == 2
    assert abs(multi["tir_raizes_pct"][0] - 10.0) < 0.01
    assert abs(multi["tir_raizes_pct"][1] - 20.0) < 0.01
    # TIRM à TMA 12%: (230×1,12 / (100 + 132/1,12²))^(1/2) − 1 ≈ 12,03%
    assert abs(multi["tir_modificada_pct"] - 12.03) < 0.05

    simples = results["simples"]
    assert simples["tir_status"] == "ok"
    assert simples["irr_period_pct"] is not None
    assert simples["irr_warnings"] == []
    assert simples["tir_modificada_pct"] is not None


def test_worker_irr_metrics_expoe_status_multiplas():
    resp = client.post("/internal/v1/irr-metrics", json={
        "cashflows": [-100.0, 230.0, -132.0],
        "horizons": [2],
        "finance_rate": 0.12,
        "reinvest_rate": 0.12,
    })
    assert resp.status_code == 200
    m = resp.json()["metrics"]["2_years"]
    assert m["tir_status"] == "multiplas_raizes"
    assert m["irr_period_pct"] is None
    assert "MULTIPLE_IRR_WARNING" in m["irr_warnings"]
    assert abs(m["tir_modificada_pct"] - 12.03) < 0.05
