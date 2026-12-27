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
    for var in (
        "JAVA_CORE_URL",
        "JAVA_CORE_SHADOW_ENABLED",
        "JAVA_EVALUATE_PRIMARY",
        "SUPABASE_SERVICE_ROLE_KEY",
        "PARITY_AUDIT_SCHEMA",
        "PARITY_ENVIRONMENT",
        "APP_ENV",
        "ENVIRONMENT",
    ):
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
    monkeypatch.setenv("JAVA_PARITY_GATE_PASSED", "true")  # F04 motor único
    monkeypatch.setattr(java_bridge, "call_java_evaluate", lambda i, timeout_s=2.0: (None, 5.0))
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    assert resp.json()["_engine"] == "python-fallback"


def test_primary_uses_java_result(monkeypatch):
    monkeypatch.setenv("JAVA_CORE_URL", "http://java-staging:8080")
    monkeypatch.setenv("JAVA_EVALUATE_PRIMARY", "true")
    monkeypatch.setenv("JAVA_PARITY_GATE_PASSED", "true")  # F04 motor único
    fake = {"enquadramento_e_financiadores": {"fundo_constitucional_competente": "FNO"}}
    monkeypatch.setattr(java_bridge, "call_java_evaluate", lambda i, timeout_s=2.0: (fake, 8.0))
    resp = client.post("/projects/evaluate", json={"inputs": _VALID_INPUTS})
    assert resp.status_code == 200
    assert resp.json()["_engine"] == "java-core"
    assert resp.json()["enquadramento_e_financiadores"]["fundo_constitucional_competente"] == "FNO"


def test_service_role_client_never_falls_back_to_anon(monkeypatch):
    from src import db

    monkeypatch.setenv("SUPABASE_KEY", "anon-key-only")
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    assert db.get_service_role_client(schema="fco_core") is None

    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sr-secret-key")
    sr_client = db.get_service_role_client(schema="fco_core_staging")
    assert sr_client is not None
    assert sr_client.schema == "fco_core_staging"
    assert sr_client._headers["Content-Profile"] == "fco_core_staging"
    assert sr_client._headers["Authorization"] == "Bearer sr-secret-key"
    sr_client.close()


def test_persist_parity_audit_log_uses_service_role_and_staging_schema(monkeypatch):
    import httpx
    from src import db

    captured = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json as _json
        captured.append({
            "url": str(request.url),
            "headers": dict(request.headers),
            "body": _json.loads(request.content.decode()),
        })
        return httpx.Response(201, json=[{"id": "00000000-0000-0000-0000-000000000001"}])

    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sr-test-token")
    monkeypatch.setenv("PARITY_AUDIT_SCHEMA", "fco_core_staging")
    monkeypatch.setenv("PARITY_ENVIRONMENT", "staging")
    monkeypatch.setattr(
        db,
        "get_service_role_client",
        lambda schema="viabilidade_graph": db.SupabaseRest(
            url="https://example.supabase.co",
            key="sr-test-token",
            schema=schema,
            client=httpx.Client(transport=httpx.MockTransport(handler)),
        ),
    )

    report = {
        "parity_passed": True,
        "shared_keys_checked": 22,
        "shared_keys_matched": 22,
        "python_vpl_rs": 417339.34,
        "java_vpl_rs": 417339.34,
        "vpl_diff_rs": 0.0,
        "python_usos_rs": 446342.65,
        "java_usos_rs": 446342.65,
        "usos_diff_rs": 0.0,
        "python_fno_rs": 224900.92,
        "java_fno_rs": 224900.92,
        "discrepancies": [],
    }
    ok = java_bridge.persist_parity_audit_log(
        report,
        java_latency_ms=14.2,
        python_latency_ms=18.5,
        canonical_case="DUTY_CHARQUE_PALMAS_CORRIGIDO",
        corrigir_bugs_legado=True,
    )
    assert ok is True
    assert len(captured) == 1
    req = captured[0]
    assert req["url"].endswith("/rest/v1/parity_audit_logs")
    assert req["headers"]["content-profile"] == "fco_core_staging"
    assert req["headers"]["authorization"] == "Bearer sr-test-token"
    row = req["body"][0]
    assert row["environment"] == "staging"
    assert row["canonical_case"] == "DUTY_CHARQUE_PALMAS_CORRIGIDO"
    assert row["parity_passed"] is True
    assert row["java_latency_ms"] == 14.2
    assert row["python_latency_ms"] == 18.5
    # Colunas geradas no Postgres nao podem ser enviadas no INSERT
    assert "vpl_diff_rs" not in row
    assert "usos_diff_rs" not in row


def test_compare_payloads_diff_taxonomy():
    py = {
        "indicadores_viabilidade": {"vpl_liquido_12aa_rs": 100.0},
        "usos_e_fontes": {"usos_total_rs": 200.0, "financiamento_fomento_rs": 50.0},
        "resumo_investimento": {"inv_fixo_total_rs": 1.0},
        "dre_detalhada": {"anos": [1]},
    }
    jv = {
        "indicadores_viabilidade": {"vpl_liquido_12aa_rs": 100.0},
        "usos_e_fontes": {"usos_total_rs": 200.0, "financiamento_fomento_rs": 50.0},
        "resumo_investimento": ["lista", "no", "lugar", "de", "dict"],
        # dre_detalhada ausente -> missing_field
    }
    rep = java_bridge.compare_evaluation_payloads(py, jv)
    assert rep["parity_passed"] is False
    # 22 chaves compartilhadas - 3 presentes no payload Java
    assert rep["diff_taxonomy"]["missing_field"] == 19
    assert rep["diff_taxonomy"]["type_mismatch"] == 1
    tipos = {d["type"] for d in rep["discrepancies"]}
    assert tipos == {"missing_field", "type_mismatch"}


@pytest.mark.parametrize(
    "py_v, jv_v, esperado",
    [
        (100.77, 100.78, "tie_drift"),          # média 100.775 = empate .xx5 exato
        (100.0, 100.012, "sub_centavo_drift"),  # acima da tolerância, sem empate na média
        (100.0, 100.03, "centavo_drift"),
        (100.0, 150.0, "material_diff"),
        (2.6e17, 2.6000000001e17, "beyond_f64_range"),
    ],
)
def test_classify_value_diff_taxonomy(py_v, jv_v, esperado):
    py = {
        "indicadores_viabilidade": {"vpl_liquido_12aa_rs": py_v},
        "usos_e_fontes": {"usos_total_rs": 0.0, "financiamento_fomento_rs": 0.0},
    }
    jv = {
        "indicadores_viabilidade": {"vpl_liquido_12aa_rs": jv_v},
        "usos_e_fontes": {"usos_total_rs": 0.0, "financiamento_fomento_rs": 0.0},
    }
    rep = java_bridge.compare_evaluation_payloads(py, jv)
    vpl_diffs = [d for d in rep["discrepancies"] if d.get("metric") == "vpl_liquido_12aa_rs"]
    assert vpl_diffs and vpl_diffs[0]["rounding_class"] == esperado
    assert rep["diff_taxonomy"][esperado] == 1


def test_parity_health_expoe_taxonomia(monkeypatch):
    java_bridge.record_parity_run({
        "parity_passed": False,
        "vpl_diff_rs": 0.01,
        "usos_diff_rs": 0.0,
        "diff_taxonomy": {"tie_drift": 2, "material_diff": 0},
        "discrepancies": [{"metric": "vpl", "type": "value_diff", "rounding_class": "tie_drift"}],
    }, latency_ms=7.5)
    stats = java_bridge.get_parity_health()
    assert stats["diff_taxonomy"]["tie_drift"] >= 2
    assert isinstance(stats["last_diffs"], list) and stats["last_diffs"]
    assert stats["last_diffs"][0]["rounding_class"] == "tie_drift"


def test_persist_parity_audit_log_handles_http_error_gracefully(monkeypatch):
    import httpx
    from src import db

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"message": "boom"})

    monkeypatch.setattr(
        db,
        "get_service_role_client",
        lambda schema="viabilidade_graph": db.SupabaseRest(
            url="https://example.supabase.co",
            key="sr-test-token",
            schema=schema,
            client=httpx.Client(transport=httpx.MockTransport(handler)),
        ),
    )
    before_errors = java_bridge.get_parity_health()["persist_errors"]
    ok = java_bridge.persist_parity_audit_log({"parity_passed": False, "discrepancies": []})
    assert ok is False
    assert java_bridge.get_parity_health()["persist_errors"] == before_errors + 1


def test_primary_sem_gate_paridade_eh_ignorado(monkeypatch):
    # F04: PRIMARY sem gate de paridade declarado não vira motor primário.
    monkeypatch.setenv("JAVA_CORE_URL", "http://java-staging:8080")
    monkeypatch.setenv("JAVA_EVALUATE_PRIMARY", "true")
    monkeypatch.delenv("JAVA_PARITY_GATE_PASSED", raising=False)
    assert java_bridge.is_java_primary() is False
