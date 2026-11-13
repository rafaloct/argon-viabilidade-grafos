"""Testes do Milestone M90 — exports bancáveis enriquecidos.

Cobre:
- ``opportunities_for_project``: matching por município + score por
  produto/setor, limite, honestidade quando sem município;
- seção "Oportunidades de Fomento Convergentes" na Carta Consulta
  (compartilhada com o Projeto Definitivo);
- aba "Oportunidades" no workbook Excel;
- layout dossiê eletrônico BASA no pacote ZIP (pastas por fase,
  artefatos em 02_PROJETO, _PENDENTES.txt por fase, manifesto).
"""

import io
import json
import zipfile

import pytest

from src import documents, export_pacote, export_xlsx, opportunities
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


OPP_FIXTURE = [
    {
        "id": "OPP-TGOV-PA-1",
        "categoria": "Transferência Especial (Transferegov)",
        "fonte": "API Transferegov (live)",
        "orgao_concessor": "Dep. Exemplo",
        "titulo": "Equipamentos para unidade de beneficiamento de charque",
        "descricao": "Aquisição de máquinas para agroindústria de charque",
        "municipios_elegiveis": ["Palmas"],
        "regioes": [],
        "valor_global": 990000.0,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Exercício 2025",
        "status": "CIENTE",
        "link_oficial": "https://especiais.transferegov.sistema.gov.br/x",
        "dados_parciais": False,
        "cobertura": "live",
    },
    {
        "id": "OPP-STATIC-2",
        "categoria": "Incentivo Fiscal",
        "fonte": "DOE-TO",
        "orgao_concessor": "SICS",
        "titulo": "PROSPERAR — crédito de ICMS presumido",
        "descricao": "Incentivo estadual para indústria",
        "municipios_elegiveis": ["Todos os 139 municípios do Tocantins"],
        "regioes": [],
        "valor_global": None,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Contínuo",
        "status": "Aberto",
        "link_oficial": "https://diariooficial.to.gov.br/x",
        "dados_parciais": True,
        "cobertura": "snapshot",
    },
    {
        "id": "OPP-OUTRO-3",
        "categoria": "Transferência Especial",
        "fonte": "API Transferegov (live)",
        "orgao_concessor": "—",
        "titulo": "Praça pública em outra cidade",
        "descricao": "Urbanismo",
        "municipios_elegiveis": ["Araguaína"],
        "regioes": [],
        "valor_global": 50000.0,
        "contrapartida_minima_pct": 0.0,
        "prazo_submissao": "Exercício 2024",
        "status": "CIENTE",
        "link_oficial": "https://example.com",
        "dados_parciais": False,
        "cobertura": "live",
    },
]


def _fake_base(monkeypatch):
    monkeypatch.setattr(opportunities, "_base_efetiva", lambda: OPP_FIXTURE)


def _duty_inputs() -> MinimumViableProjectInputs:
    return MinimumViableProjectInputs(
        razao_social="Duty Indústria de Charque Ltda",
        municipio="Palmas",
        produto_principal="Charque (kg)",
        setor="INDUSTRIA",
        obras_civis_total_rs=134221.86,
        maquinas_equipamentos_total_rs=78623.50,
        moveis_utensilios_total_rs=8064.00,
        capacidade_instalada_anual_kg=2000000.0,
        preco_venda_principal_kg=2.20,
        preco_materia_prima_kg=1.00,
    )


# ---------------------------------------------------------------------------
# opportunities_for_project
# ---------------------------------------------------------------------------

def test_opportunities_for_project_filtra_municipio(monkeypatch):
    _fake_base(monkeypatch)
    out = opportunities.opportunities_for_project(
        {"municipio": "Palmas", "produto_principal": "Charque (kg)"})
    ids = {o["id"] for o in out["oportunidades"]}
    assert "OPP-TGOV-PA-1" in ids       # elegível em Palmas
    assert "OPP-STATIC-2" in ids        # todos os 139
    assert "OPP-OUTRO-3" not in ids     # só Araguaína
    assert out["total_municipio"] == 2


def test_opportunities_for_project_score_keyword_primeiro(monkeypatch):
    _fake_base(monkeypatch)
    out = opportunities.opportunities_for_project(
        {"municipio": "Palmas", "produto_principal": "Charque (kg)"})
    # o item com "charque" no título/descrição vem primeiro
    assert out["oportunidades"][0]["id"] == "OPP-TGOV-PA-1"


def test_opportunities_for_project_sem_municipio_retorna_vazio():
    out = opportunities.opportunities_for_project({"municipio": ""})
    assert out["oportunidades"] == []
    assert out["total_municipio"] == 0


def test_opportunities_for_project_respeita_limite(monkeypatch):
    _fake_base(monkeypatch)
    out = opportunities.opportunities_for_project(
        {"municipio": "Palmas"}, limite=1)
    assert len(out["oportunidades"]) == 1
    assert out["total_municipio"] == 2


# ---------------------------------------------------------------------------
# Carta Consulta / Definitivo — seção de oportunidades
# ---------------------------------------------------------------------------

def test_carta_consulta_tem_secao_oportunidades(monkeypatch):
    _fake_base(monkeypatch)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    html = documents.render_carta_consulta(result, inp)
    assert "Oportunidades de Fomento" in html
    assert "beneficiamento de charque" in html      # keyword-matched
    assert "OPP-TGOV-PA-1" in html or "Palmas" in html


def test_projeto_definitivo_tem_secao_oportunidades(monkeypatch):
    _fake_base(monkeypatch)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Oportunidades de Fomento" in html


def test_secao_oportunidades_falha_feed_nao_quebra(monkeypatch):
    """Feed indisponível não pode derrubar a geração do documento."""
    def _boom(*a, **k):
        raise RuntimeError("rede fora")
    monkeypatch.setattr(opportunities, "get_opportunities_for_municipality", _boom)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    html = documents.render_carta_consulta(result, inp)
    assert "Oportunidades de Fomento" in html


# ---------------------------------------------------------------------------
# Workbook — aba Oportunidades
# ---------------------------------------------------------------------------

def test_xlsx_tem_aba_oportunidades(monkeypatch):
    _fake_base(monkeypatch)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    wb = export_xlsx.generate_viability_xlsx(result, inp)
    import openpyxl
    book = openpyxl.load_workbook(wb)
    assert "Oportunidades" in book.sheetnames
    ws = book["Oportunidades"]
    textos = "\n".join(
        str(c.value) for row in ws.iter_rows() for c in row if c.value)
    assert "OPP-TGOV-PA-1" in textos
    assert "PALMAS" in textos.upper()


# ---------------------------------------------------------------------------
# Pacote ZIP — layout dossiê eletrônico BASA
# ---------------------------------------------------------------------------

def test_pacote_layout_dossie_basa(monkeypatch):
    _fake_base(monkeypatch)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = export_pacote.build_pacote_zip(result, inp, meta={"project_id": "abc-123"})
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = set(z.namelist())

    # pastas por fase do checklist documental
    for pasta in ("01_CADASTRO/", "02_PROJETO/", "03_GARANTIA/",
                  "04_LICENCIAMENTO/", "05_CONTRATACAO/"):
        assert any(n.startswith(pasta) for n in names), pasta

    # artefatos gerados dentro de 02_PROJETO/
    assert "02_PROJETO/Projeto_Definitivo.pdf" in names
    assert "02_PROJETO/Carta_Consulta.pdf" in names
    assert "02_PROJETO/Planilha_Viabilidade.xlsx" in names
    assert "02_PROJETO/Payload_eFNO.json" in names
    assert "02_PROJETO/Oportunidades_Convergentes.txt" in names

    # manifesto na raiz + pendentes por fase
    assert "MANIFESTO.md" in names
    assert "02_PROJETO/_PENDENTES.txt" in names

    # binários válidos
    assert z.read("02_PROJETO/Planilha_Viabilidade.xlsx")[:2] == b"PK"
    assert z.read("02_PROJETO/Projeto_Definitivo.pdf")[:4] == b"%PDF"

    # manifesto descreve o layout e é honesto sobre pendências
    man = z.read("MANIFESTO.md").decode("utf-8")
    assert "dossiê" in man.lower() or "Dossiê" in man
    assert "PENDENTES" in man

    # oportunidades convergentes com conteúdo real
    opps_txt = z.read("02_PROJETO/Oportunidades_Convergentes.txt").decode("utf-8")
    assert "OPP-TGOV-PA-1" in opps_txt

    # e-FNO segue JSON válido
    efno = json.loads(z.read("02_PROJETO/Payload_eFNO.json"))
    assert efno["identificacao_proponente"]["razao_social"] == (
        "Duty Indústria de Charque Ltda")


def test_pacote_pendentes_listam_docs_do_checklist(monkeypatch):
    _fake_base(monkeypatch)
    inp = _duty_inputs()
    result = FinancialViabilityDAG(inp).evaluate()
    blob = export_pacote.build_pacote_zip(result, inp, meta={})
    z = zipfile.ZipFile(io.BytesIO(blob))
    pend = z.read("02_PROJETO/_PENDENTES.txt").decode("utf-8")
    # checklist documental resolve linhas do projeto — conteúdo honesto
    assert len(pend.strip()) > 0
