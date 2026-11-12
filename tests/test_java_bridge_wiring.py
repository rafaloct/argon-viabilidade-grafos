"""M71 — wiring do java_bridge no /projects/evaluate (OFF/SHADOW/PRIMARY)."""
import time

import pytest
from fastapi.testclient import TestClient

from src import api, java_bridge

client = TestClient(api.app)

_VALID_INPUTS = {
    "razao_social": "Teste Bridge Ltda",
    "municipio": "Palmas",
    "uf": "TO",
}


@pytest.fixture(autouse=True)
def _no_java_env(monkeypatch):
    for var in ("JAVA_CORE_URL", "JAVA_CORE_SHADOW_ENABLED", "JAVA_EVALUATE_PRIMARY"):
        monkeypatch.delenv(var, raising=False)


def test_health_parity_idle():
    resp = client.get("/health/parity")
    assert resp.status_code == 200
    body = resp.json()
    assert body["java_core_url"] is None
    assert body["shadow_enabled"] is False
    assert body["java_primary"] is False
    assert "total_runs" in body


def test_evaluate_off_unchanged():
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    assert "_engine" not in resp.json()


def test_shadow_compare_records_parity(monkeypatch):
    monkeypatch.setenv("JAVA_CORE_URL", "http://java-staging:8080")
    calls = []

    def fake_call(inputs_dict, timeout_s=2.0):
        calls.append(inputs_dict)
        return {"indicadores_viabilidade": {"vpl_liquido_12aa_rs": 999.0}, "usos_e_fontes": {}}, 12.3

    monkeypatch.setattr(java_bridge, "call_java_evaluate", fake_call)
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    for _ in range(100):
        if java_bridge.get_parity_health()["total_runs"] > 0:
            break
        time.sleep(0.01)
    stats = java_bridge.get_parity_health()
    assert calls and calls[0]["municipio"] == "Palmas"
    assert stats["total_runs"] >= 1
    assert stats["last_status"] == "FAIL"  # VPL 999 diverge do Python


def test_primary_fallback_to_python(monkeypatch):
    monkeypatch.setenv("JAVA_CORE_URL", "http://java-down:8080")
    monkeypatch.setenv("JAVA_EVALUATE_PRIMARY", "true")
    monkeypatch.setattr(java_bridge, "call_java_evaluate", lambda i, timeout_s=2.0: (None, 5.0))
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    assert resp.json()["_engine"] == "python-fallback"


def test_primary_uses_java_result(monkeypatch):
    monkeypatch.setenv("JAVA_CORE_URL", "http://java-staging:8080")
    monkeypatch.setenv("JAVA_EVALUATE_PRIMARY", "true")
    fake = {"enquadramento_e_financiadores": {"fundo_constitucional_competente": "FNO"}}
    monkeypatch.setattr(java_bridge, "call_java_evaluate", lambda i, timeout_s=2.0: (fake, 8.0))
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    assert resp.json()["_engine"] == "java-core"
    assert resp.json()["enquadramento_e_financiadores"]["fundo_constitucional_competente"] == "FNO"
