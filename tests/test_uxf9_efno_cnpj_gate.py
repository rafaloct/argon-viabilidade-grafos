"""Testes do contrato "CNPJ real ou confirmação expressa" no e-FNO — UXF-9.

Auditoria UX de produção v2 (docs/vault/24_AUDITORIA_UX_PRODUCAO_V2.md):
o exportador/protocolador e-FNO injetava silenciosamente o CNPJ de exemplo
``00000000000191`` (matematicamente válido, mas de terceiros) quando o
campo do proponente estava vazio — risco de protocolo inválido no BASA.

Contrato desta correção:

1. **Backend manda**: ``generate_efno_payload`` recusa documento ausente,
   placeholder do modelo ou dígito verificador inválido levantando
   ``EFNOPendenciaCadastral`` — a menos de ``confirmar_pendencia_cnpj=True``,
   e mesmo assim marca ``validacao_cadastral.apto_protocolo=False``.
2. **API estrutura o gate**: ``POST/GET .../export/e-fno`` devolvem 422
   ``EFNO_CNPJ_PENDENTE`` com a lista de pendências; ``?confirmar_sem_cnpj=true``
   é a confirmação expressa que libera a geração marcada.
3. **Dossiês nunca perdem o artefato**: o payload embutido no ZIP sai
   marcado, nunca silencioso nem ausente.
4. **UI espelha e confirma**: gate ``generateEFNOPayloadGate`` com aviso +
   ``confirm()`` antes de gerar/baixar; prefills ``00000000000191``
   removidos dos campos (a origem do vazamento).
"""

import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.documents import (
    CNPJ_PLACEHOLDER_MODELO,
    EFNOPendenciaCadastral,
    efno_pendencias_documento,
    generate_efno_payload,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_pacote import build_pacote_zip

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"

CNPJ_VALIDO = "11222333000181"  # DV correto, fictício
CPF_VALIDO = "52998224725"      # DV correto, fictício
PROJECT_ID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _result(inputs=None):
    inp = inputs or MinimumViableProjectInputs()
    return FinancialViabilityDAG(inp).evaluate()


# ---------------------------------------------------------------------------
# 1. efno_pendencias_documento — regras puras do gate
# ---------------------------------------------------------------------------


def test_documento_ausente_e_pendencia():
    for vazio in ("", None, "   ", "abc"):
        pend = efno_pendencias_documento(vazio)
        assert pend, f"{vazio!r} deveria gerar pendência"
        assert "não informado" in pend[0].lower()


def test_placeholder_do_modelo_e_pendencia():
    pend = efno_pendencias_documento(CNPJ_PLACEHOLDER_MODELO)
    assert pend and "modelo" in pend[0].lower()
    # Com pontuação também cai no placeholder — é o mesmo número.
    pend_fmt = efno_pendencias_documento("00.000.000/0001-91")
    assert pend_fmt and "modelo" in pend_fmt[0].lower()


def test_cnpj_dv_invalido_e_pendencia():
    assert efno_pendencias_documento("11111111111111"), "sequência repetida"
    assert efno_pendencias_documento("12345678910111"), "DV errado"


def test_cpf_dv_invalido_e_pendencia():
    assert efno_pendencias_documento("11111111111"), "sequência repetida"
    assert efno_pendencias_documento("12345678901"), "DV errado"


def test_documento_incompleto_e_pendencia():
    assert efno_pendencias_documento("12345")
    assert efno_pendencias_documento("12345678")  # nem CPF nem CNPJ


def test_documento_valido_sem_pendencia():
    assert efno_pendencias_documento(CNPJ_VALIDO) == []
    assert efno_pendencias_documento("11.222.333/0001-81") == []
    assert efno_pendencias_documento(CPF_VALIDO) == []
    assert efno_pendencias_documento("529.982.247-25") == []


# ---------------------------------------------------------------------------
# 2. generate_efno_payload — exige confirmação expressa sob pendência
# ---------------------------------------------------------------------------


def test_payload_recusa_documento_ausente():
    res = _result()
    with pytest.raises(EFNOPendenciaCadastral) as exc:
        generate_efno_payload(res, MinimumViableProjectInputs())
    assert exc.value.pendencias


def test_payload_recusa_placeholder_do_modelo():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_PLACEHOLDER_MODELO)
    res = FinancialViabilityDAG(inp).evaluate()
    with pytest.raises(EFNOPendenciaCadastral):
        generate_efno_payload(res, inp)


def test_payload_recusa_dv_invalido():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf="12345678910111")
    res = FinancialViabilityDAG(inp).evaluate()
    with pytest.raises(EFNOPendenciaCadastral):
        generate_efno_payload(res, inp)


def test_payload_confirmado_sai_marcado_nao_apto():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_PLACEHOLDER_MODELO)
    res = FinancialViabilityDAG(inp).evaluate()
    efno = generate_efno_payload(res, inp, confirmar_pendencia_cnpj=True)
    val = efno["validacao_cadastral"]
    assert val["apto_protocolo"] is False
    assert val["documento_valido"] is False
    assert val["confirmacao_expressa"] is True
    assert val["pendencias"], "pendência precisa viajar no payload marcado"


def test_payload_documento_valido_sai_apto():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
    res = FinancialViabilityDAG(inp).evaluate()
    efno = generate_efno_payload(res, inp)
    val = efno["validacao_cadastral"]
    assert val["apto_protocolo"] is True
    assert val["tipo_documento"] == "CNPJ"
    assert val["pendencias"] == []
    assert val["confirmacao_expressa"] is False
    assert efno["identificacao_proponente"]["cnpj_ou_cpf"] == CNPJ_VALIDO


def test_payload_cpf_valido_sai_apto():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CPF_VALIDO)
    res = FinancialViabilityDAG(inp).evaluate()
    efno = generate_efno_payload(res, inp)
    assert efno["validacao_cadastral"]["tipo_documento"] == "CPF"
    assert efno["validacao_cadastral"]["apto_protocolo"] is True


# ---------------------------------------------------------------------------
# 3. Endpoints — 422 estruturado + confirmação expressa via query param
# ---------------------------------------------------------------------------


def test_post_efno_sem_documento_retorna_422_estruturado(client):
    resp = client.post("/projects/export/e-fno", json={"inputs": {}})
    assert resp.status_code == 422
    det = resp.json()["detail"]
    assert det["code"] == "EFNO_CNPJ_PENDENTE"
    assert det["pendencias"]
    assert "confirmar_sem_cnpj=true" in det["como_gerar_mesmo_assim"]


def test_post_efno_placeholder_retorna_422(client):
    resp = client.post(
        "/projects/export/e-fno",
        json={"inputs": {"cnpj_ou_cpf": CNPJ_PLACEHOLDER_MODELO}},
    )
    assert resp.status_code == 422
    assert "modelo" in json.dumps(resp.json()["detail"], ensure_ascii=False)


def test_post_efno_confirmado_retorna_200_marcado(client):
    resp = client.post(
        "/projects/export/e-fno?confirmar_sem_cnpj=true",
        json={"inputs": {}},
    )
    assert resp.status_code == 200
    val = resp.json()["validacao_cadastral"]
    assert val["apto_protocolo"] is False
    assert val["confirmacao_expressa"] is True


def test_post_efno_documento_valido_200_sem_aviso(client):
    resp = client.post(
        "/projects/export/e-fno",
        json={"inputs": {"cnpj_ou_cpf": CNPJ_VALIDO}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["validacao_cadastral"]["apto_protocolo"] is True
    assert data["cabecalho_sistema"]["uf_jurisdicao"] == "TO"


class _FakeClient:
    """Supabase fake no padrão de tests/test_socioambiental_api.py."""

    def __init__(self, row=None):
        self.row = row

    def select(self, table, params=None):
        if table == "projects" and self.row is not None:
            return [self.row]
        return []


def _row(cnpj):
    import dataclasses

    return {
        "id": PROJECT_ID,
        "mvps_inputs": dataclasses.asdict(
            MinimumViableProjectInputs(cnpj_ou_cpf=cnpj)
        ),
        "calculated_kpis": {},
    }


def test_get_efno_projeto_placeholder_422_e_confirmacao(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient(_row(CNPJ_PLACEHOLDER_MODELO)))
    resp = client.get(f"/projects/{PROJECT_ID}/export/e-fno")
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "EFNO_CNPJ_PENDENTE"
    resp_ok = client.get(f"/projects/{PROJECT_ID}/export/e-fno?confirmar_sem_cnpj=true")
    assert resp_ok.status_code == 200
    assert resp_ok.json()["validacao_cadastral"]["apto_protocolo"] is False


def test_get_efno_projeto_documento_valido_200(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient(_row(CNPJ_VALIDO)))
    resp = client.get(f"/projects/{PROJECT_ID}/export/e-fno")
    assert resp.status_code == 200
    assert resp.json()["validacao_cadastral"]["apto_protocolo"] is True


# ---------------------------------------------------------------------------
# 4. Dossiês (ZIP) — artefato nunca é perdido nem sai silencioso
# ---------------------------------------------------------------------------


def test_pacote_zip_embute_efno_marcado_sem_quebrar():
    inp = MinimumViableProjectInputs()  # CNPJ vazio → pendência
    res = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(res, inp, meta={"project_id": "abc-123"})
    zf = zipfile.ZipFile(io.BytesIO(blob))
    membro = "02_PROJETO/Payload_eFNO.json"
    assert membro in zf.namelist(), "payload e-FNO sumiu do dossiê"
    payload = json.loads(zf.read(membro).decode("utf-8"))
    assert payload["validacao_cadastral"]["apto_protocolo"] is False
    assert payload["validacao_cadastral"]["pendencias"]


# ---------------------------------------------------------------------------
# 5. UI — gate de confirmação + fim do prefill de terceiros
# ---------------------------------------------------------------------------


def test_ui_nao_tem_mais_prefill_do_cnpj_de_terceiros(html):
    assert 'value="00000000000191"' not in html, (
        "prefill do CNPJ de exemplo voltou — era a origem do vazamento "
        "silencioso para o payload e-FNO (UXF-9)"
    )


def test_ui_gate_exige_confirmacao_expressa(html):
    for frag in (
        "EFNO_CNPJ_PLACEHOLDER",
        "generateEFNOPayloadGate",
        "_efnoConfirmarPendencias",
        "confirmar_sem_cnpj=true",
        "EFNO_CNPJ_PENDENTE",
        "PROTOCOLO INVÁLIDO",
    ):
        assert frag in html, f"gate e-FNO sem '{frag}'"


def test_ui_download_sempre_passa_pelo_gate(html):
    fn = re.search(r"async function downloadEFNOJSON\(\)(.*?)\n    \}", html, re.S)
    assert fn, "downloadEFNOJSON não encontrado"
    assert "generateEFNOPayloadGate" in fn.group(1), (
        "download do JSON precisa regerar pelo gate — payload cacheado "
        "pode estar desatualizado ou ter sido emitido antes da correção"
    )


def test_ui_campos_sinalizam_o_placeholder(html):
    # erroDocumento atende a Trilha e a busca de dados públicos.
    for fn_name in ("onCnpjTecnicoBlur", "erroDocumento"):
        fn = re.search(rf"function {fn_name}\(v?\)(.*?)\n    \}}", html, re.S)
        assert fn, f"{fn_name} não encontrado"
        assert "EFNO_CNPJ_PLACEHOLDER" in fn.group(1), (
            f"{fn_name} não sinaliza o CNPJ de exemplo do modelo"
        )


def test_home_serve_o_gate(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "generateEFNOPayloadGate" in resp.text
    assert 'value="00000000000191"' not in resp.text
