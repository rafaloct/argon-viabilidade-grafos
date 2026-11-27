"""Testes do pacote e-FNO completo + cópia campo-a-campo — FILA-EFNO-01.

Sem API pública e-FNO no BASA, a operação é assistida: a plataforma entrega
(1) o mapa campo-a-campo do portal (valores pt-BR prontos para colar,
agrupados por aba), (2) o checklist de protocolo (pré-requisitos
verificados + etapas manuais + anexos) no endpoint, no ZIP do dossiê e na
UI, e (3) botões de cópia campo-a-campo na aba e-FNO do portal interno.
"""

import io
import json
import re
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.documents import generate_efno_payload
from src.efno_campos import (
    ABAS_EFNO,
    build_checklist_efno,
    build_mapa_campos,
    flatten_efno_campos,
    render_checklist_efno_md,
)
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_pacote import build_pacote_zip

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"

CNPJ_VALIDO = "11222333000181"  # DV correto, fictício
PROJECT_ID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


def _duty_inputs(**kw) -> MinimumViableProjectInputs:
    """Caso-base Duty Charque (mesmos inputs do test_export_pacote) — o
    investimento total de referência é R$ 351.712,47."""
    base = dict(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        cnpj_ou_cpf=CNPJ_VALIDO,
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )
    base.update(kw)
    return MinimumViableProjectInputs(**base)


def _payload(inputs=None):
    inp = inputs or _duty_inputs()
    res = FinancialViabilityDAG(inp).evaluate()
    return generate_efno_payload(res, inp)


# ---------------------------------------------------------------------------
# 1. flatten_efno_campos — mapa campo-a-campo do portal
# ---------------------------------------------------------------------------


def test_campos_agrupados_nas_abas_na_ordem_do_portal():
    campos = flatten_efno_campos(_payload())
    assert campos, "mapa campo-a-campo vazio"
    assert {c["aba"] for c in campos} == set(ABAS_EFNO)
    ordem = [ABAS_EFNO.index(c["aba"]) for c in campos]
    assert ordem == sorted(ordem), "abas fora da ordem de preenchimento do portal"
    for c in campos:
        assert {"aba", "chave", "rotulo", "valor", "formato"} <= set(c)


def test_campos_valores_prontos_para_colar_pt_br():
    payload = _payload()
    campos = {c["chave"]: c for c in flatten_efno_campos(payload)}

    # documento vai só com dígitos — o portal aplica a máscara dele
    assert campos["identificacao_proponente.cnpj_ou_cpf"]["valor"] == CNPJ_VALIDO
    assert campos["identificacao_proponente.cnpj_ou_cpf"]["formato"] == "documento"

    # monetário pt-BR (milhar '.', decimal ','), sem símbolo de moeda
    usos = campos["discriminacao_usos_e_inversoes.total_usos_investimento_rs"]
    esperado = (
        f"{payload['discriminacao_usos_e_inversoes']['total_usos_investimento_rs']:,.2f}"
        .replace(",", "X").replace(".", ",").replace("X", ".")
    )
    assert usos["valor"] == esperado
    assert usos["valor"].endswith(",65")  # 446.342,65 = investimento + giro
    assert usos["formato"] == "moeda"

    # percentual só com dígitos — unidade já vai no rótulo do portal
    juros = campos["cronograma_operacional.taxa_juros_anual_pct"]
    assert juros["valor"] == "8,00"
    assert juros["formato"] == "percentual"

    # listas serializadas "a; b; c" — colam em campo de texto livre
    ocup = campos["cronograma_operacional.curva_ocupacao_pct"]
    assert ";" in ocup["valor"] or ocup["valor"], ocup


def test_campos_fontes_batem_com_o_payload():
    payload = _payload()
    campos = {c["chave"]: c for c in flatten_efno_campos(payload)}
    fontes = payload["discriminacao_fontes_recursos"]
    for chave in (
        "financiamento_fno_solicitado_rs",
        "capital_proprio_contrapartida_rs",
        "recursos_terceiros_rs",
        "total_fontes_rs",
    ):
        esperado = (
            f"{fontes[chave]:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        )
        assert campos[f"discriminacao_fontes_recursos.{chave}"]["valor"] == esperado
    # financiamento FNO do caso-base = R$ 224.900,92 (golden master)
    assert campos["discriminacao_fontes_recursos.financiamento_fno_solicitado_rs"]["valor"] == "224.900,92"


def test_campos_itens_e_emprego_itemizados():
    inp = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_VALIDO,
        itens_investimento=[
            {"categoria": "maquinas_equipamentos", "descricao": "Câmara fria 10t",
             "quantidade": 2, "valor_unitario": 50_000.0},
        ],
        quadro_pessoal=[
            {"funcao": "Desossador", "quantidade": 4, "salario_mensal": 1_800.0, "tipo": "MOD"},
        ],
    )
    campos = flatten_efno_campos(_payload(inp))
    descs = [c for c in campos if c["aba"] == "Itens Financiáveis"]
    assert any(c["rotulo"] == "Item 1 — Descrição" and c["valor"] == "Câmara fria 10t" for c in descs)
    assert any(c["rotulo"] == "Item 1 — Valor Total (R$)" and c["valor"] == "100.000,00" for c in descs)
    emprego = [c for c in campos if c["aba"] == "Quadro de Emprego"]
    assert any(c["rotulo"] == "Cargo 1 — Função" and c["valor"] == "Desossador" for c in emprego)
    assert any("MOD" in c["rotulo"] or "MOD" in c["valor"] for c in emprego)


# ---------------------------------------------------------------------------
# 2. build_checklist_efno — checklist de protocolo
# ---------------------------------------------------------------------------


def test_checklist_presente_com_4_grupos_e_resumo():
    chk = build_checklist_efno(_payload())
    assert "e-FNO" in chk["titulo"]
    assert len(chk["grupos"]) == 4
    assert [g["ordem"] for g in chk["grupos"]] == [1, 2, 3, 4]
    todos = [it for g in chk["grupos"] for it in g["itens"]]
    resumo = chk["resumo"]
    assert resumo["total"] == len(todos)
    assert resumo["ok"] + resumo["atencao"] + resumo["pendente"] == resumo["total"]
    for it in todos:
        assert it["status"] in {"ok", "atencao", "pendente"}
        assert it["rotulo"]


def test_checklist_cobre_abas_e_anexos_e_conferencia():
    chk = build_checklist_efno(_payload())
    grupo2 = chk["grupos"][1]
    rotulos = [it["rotulo"] for it in grupo2["itens"]]
    for aba in ABAS_EFNO:
        assert any(f'"{aba}"' in r or f'Aba "{aba}"' in r for r in rotulos), aba
    grupo3 = chk["grupos"][2]
    anexos = " ".join(it["rotulo"] for it in grupo3["itens"])
    for artefato in ("Carta Consulta", "Projeto Definitivo", "XLSX", "Payload e-FNO", "Checklist"):
        assert artefato in anexos
    grupo4 = chk["grupos"][3]
    conf = " ".join(it["rotulo"] for it in grupo4["itens"])
    assert "Usos" in conf and "protocolo" in conf


def test_checklist_apto_com_documento_valido_e_inapto_sem():
    chk_ok = build_checklist_efno(_payload())
    assert chk_ok["resumo"]["apto_protocolo"] is True

    inp_sem_doc = MinimumViableProjectInputs()  # CNPJ vazio
    res = FinancialViabilityDAG(inp_sem_doc).evaluate()
    payload_marcado = generate_efno_payload(res, inp_sem_doc, confirmar_pendencia_cnpj=True)
    chk_bad = build_checklist_efno(payload_marcado)
    assert chk_bad["resumo"]["apto_protocolo"] is False
    doc_item = chk_bad["grupos"][0]["itens"][0]
    assert doc_item["status"] == "pendente"
    assert "não informado" in doc_item["detalhe"].lower() or "pendente" in doc_item["detalhe"].lower()


def test_render_checklist_md_checkbox_e_proponente():
    payload = _payload()
    md = render_checklist_efno_md(build_checklist_efno(payload), payload)
    assert "CHECKLIST DE PROTOCOLO e-FNO" in md
    assert "- [x]" in md and "- [ ]" in md
    assert "Duty" in md or "Charque" in md
    assert "224.900,92" in md  # financiamento FNO do caso-base
    assert "API pública" in md


# ---------------------------------------------------------------------------
# 3. Endpoint POST /projects/export/e-fno/campos (mesmo gate UXF-9)
# ---------------------------------------------------------------------------


def test_post_campos_200_com_mapa_e_checklist(client):
    resp = client.post(
        "/projects/export/e-fno/campos",
        json={"inputs": {"cnpj_ou_cpf": CNPJ_VALIDO}},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["campos"] and data["checklist"]["grupos"]
    assert data["abas"] == ABAS_EFNO
    assert data["validacao_cadastral"]["apto_protocolo"] is True
    # cada campo copiável: aba + rótulo + valor formatado + formato
    assert all({"aba", "rotulo", "valor", "formato"} <= set(c) for c in data["campos"])


def test_post_campos_sem_documento_422_e_confirmacao(client):
    resp = client.post("/projects/export/e-fno/campos", json={"inputs": {}})
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "EFNO_CNPJ_PENDENTE"

    resp_ok = client.post(
        "/projects/export/e-fno/campos?confirmar_sem_cnpj=true",
        json={"inputs": {}},
    )
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["validacao_cadastral"]["apto_protocolo"] is False
    assert data["checklist"]["resumo"]["apto_protocolo"] is False


class _FakeClient:
    def __init__(self, row=None):
        self.row = row

    def select(self, table, params=None):
        if table == "projects" and self.row is not None:
            return [self.row]
        return []


def test_get_campos_projeto_persistido(client, monkeypatch):
    import dataclasses
    row = {
        "id": PROJECT_ID,
        "mvps_inputs": dataclasses.asdict(
            MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
        ),
        "calculated_kpis": {},
    }
    monkeypatch.setattr("src.db.get_client", lambda: _FakeClient(row))
    resp = client.get(f"/projects/{PROJECT_ID}/export/e-fno/campos")
    assert resp.status_code == 200
    data = resp.json()
    assert data["campos"] and data["checklist"]["grupos"]


# ---------------------------------------------------------------------------
# 4. Dossiê eletrônico (ZIP) — checklist e-FNO presente no pacote
# ---------------------------------------------------------------------------


def test_pacote_zip_contem_checklist_efno():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
    res = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(res, inp, meta={"project_id": "abc-123"})
    z = zipfile.ZipFile(io.BytesIO(blob))

    membro = "02_PROJETO/Checklist_Protocolo_eFNO.md"
    assert membro in z.namelist(), "checklist e-FNO ausente do dossiê"
    conteudo = z.read(membro).decode("utf-8")
    assert "CHECKLIST DE PROTOCOLO e-FNO" in conteudo
    assert "- [x]" in conteudo and "- [ ]" in conteudo
    # pacote completo: PDF + XLSX + checklist convivendo no mesmo ZIP
    assert "02_PROJETO/Projeto_Definitivo.pdf" in z.namelist()
    assert "02_PROJETO/Planilha_Viabilidade.xlsx" in z.namelist()
    assert "02_PROJETO/Payload_eFNO.json" in z.namelist()

    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "checklist de protocolo e-FNO" in manifesto


def test_pacote_zip_checklist_efno_falha_nao_derruba(monkeypatch):
    def _boom(payload, campos=None):
        raise RuntimeError("falha simulada do checklist")

    monkeypatch.setattr("src.efno_campos.build_checklist_efno", _boom)
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
    res = FinancialViabilityDAG(inp).evaluate()
    blob = build_pacote_zip(res, inp)
    z = zipfile.ZipFile(io.BytesIO(blob))
    assert "02_PROJETO/Checklist_Protocolo_eFNO.md" not in z.namelist()
    assert "02_PROJETO/Payload_eFNO.json" in z.namelist()
    manifesto = z.read("MANIFESTO.md").decode("utf-8")
    assert "Checklist_Protocolo_eFNO.md" in manifesto


# ---------------------------------------------------------------------------
# 5. build_mapa_campos — payload do endpoint
# ---------------------------------------------------------------------------


def test_build_mapa_campos_espelha_payload_e_gate():
    payload = _payload()
    mapa = build_mapa_campos(payload)
    assert mapa["campos"] and mapa["checklist"]["grupos"]
    assert mapa["validacao_cadastral"] == payload["validacao_cadastral"]
    assert mapa["abas"] == ABAS_EFNO


# ---------------------------------------------------------------------------
# 6. UI — contrato de cópia campo-a-campo e checklist na aba e-FNO
# ---------------------------------------------------------------------------


def test_ui_tem_botao_e_containers_campo_a_campo(html):
    for frag in (
        "generateEFNOCampos",
        "efnoCamposWrap",
        "efnoChecklist",
        "efnoCampos",
        "Copiar campo-a-campo",
    ):
        assert frag in html, f"UI sem '{frag}'"


def test_ui_copia_funcional_clipboard_com_fallback(html):
    for frag in (
        "copyEFNOCampo",
        "navigator.clipboard.writeText",
        "execCommand('copy')",
        "btn-copy",
        "lastEFNOCampos",
    ):
        assert frag in html, f"cópia campo-a-campo sem '{frag}'"
    fn = re.search(r"async function copyEFNOCampo\(btn, idx\)(.*?)\n    \}", html, re.S)
    assert fn, "copyEFNOCampo não encontrada"
    assert "lastEFNOCampos[idx]" in fn.group(1)
    assert "Copiado!" in fn.group(1)


def test_ui_campos_usa_endpoint_e_gate(html):
    assert "/projects/export/e-fno/campos" in html
    fn = re.search(r"async function generateEFNOCampos\(\)(.*?)\n    \}", html, re.S)
    assert fn, "generateEFNOCampos não encontrada"
    assert "_efnoFetchComGate" in fn.group(1), (
        "mapa de campos precisa passar pelo mesmo gate cadastral do payload"
    )
    assert "renderEFNOChecklist" in fn.group(1)
    assert "renderEFNOCampos" in fn.group(1)


def test_ui_render_campos_botoes_por_aba(html):
    fn = re.search(r"function renderEFNOCampos\(campos\)(.*?)\n    \}", html, re.S)
    assert fn, "renderEFNOCampos não encontrada"
    corpo = fn.group(1)
    assert "btn-copy" in corpo
    assert "copyEFNOCampo(this," in corpo
    assert "efno-aba" in corpo


def test_home_serve_ui_campo_a_campo(client):
    resp = client.get("/")
    assert resp.status_code == 200
    assert "generateEFNOCampos" in resp.text
    assert "copyEFNOCampo" in resp.text


def test_js_parse_valido(html):
    import subprocess
    import tempfile
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert scripts
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write("\n".join(scripts))
        path = f.name
    r = subprocess.run(["node", "--check", path], capture_output=True, text=True)
    assert r.returncode == 0, f"JS inválido: {r.stderr[:400]}"
