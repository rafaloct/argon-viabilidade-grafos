"""Testes do contrato TRIB-3 — lastro oficial no memorial/exportações.

Fila auto-desenvolvimento (obsidian-vault/Fila-Auto-desenvolvimento.md): após a
auditoria TRIB-1 (docs/vault/26_PLANO_RTC.md, fatia F4), referenciar a
calculadora RTC da Receita Federal e os códigos de verificação da Portaria
Cotec nº 342/2026 (DOU 13/11/2026) no memorial técnico e nas exportações —
credibilidade documental na análise BASA.

Camadas cobertas:

1. **Motor** (``src/engine.py`` + ``src/rtc_fonte.py``): o bloco consultivo
   ``reforma_tributaria_consumo.rtc_fonte`` carrega a portaria, os 3
   repositórios oficiais (MIT) e os hashes SHA-512/SHA-1 transcritos do DOU —
   sem tocar o cálculo (Golden Master preservado).
2. **Override/curadoria NCM**: ``ncm_produto`` (MVPS) normaliza para
   ``NNNN.NN.NN``; os 10 casos-base TO declaram NCM curado
   (``src/presets_to.py`` ← ``src/rtc_fonte.PRESET_NCM``) e
   ``match_and_scale_preset_to_inputs`` o propaga sem sobrescrever o usuário.
3. **Exportações**: ``_reforma_tributaria_html`` (Projeto Definitivo), o texto
   do PDF (``_pdf_lines``) e a aba "Tributos & Auditoria" do XLSX citam a
   portaria, os commits e o NCM.

Se alguém remover o ``rtc_fonte``, trocar um hash ou apagar a curadoria de
NCM, este teste quebra.
"""

import openpyxl
import pytest

from src import documents, presets_to, rtc_fonte
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.export_xlsx import generate_viability_xlsx


@pytest.fixture(scope="module")
def result_default():
    inp = MinimumViableProjectInputs()
    return FinancialViabilityDAG(inp).evaluate(), inp


def _rt(result):
    rt = result.get("reforma_tributaria_consumo") or {}
    return rt.get("rtc_fonte") or {}


# ---------------------------------------------------------------------------
# 1. Bloco rtc_fonte no motor — portaria + componentes + hashes oficiais
# ---------------------------------------------------------------------------

def test_rtc_fonte_presente_no_resultado(result_default):
    result, _ = result_default
    fonte = _rt(result)
    assert fonte, "reforma_tributaria_consumo.rtc_fonte ausente"
    portaria = fonte.get("portaria") or {}
    assert portaria.get("numero") == "342/2026"
    assert "Cotec" in (portaria.get("titulo") or "")
    assert "13/11/2026" in (portaria.get("publicacao_dou") or "")
    assert "MIT" in (portaria.get("objeto") or "") or any(
        c.get("licenca") == "MIT" for c in fonte.get("componentes") or []
    )
    assert "Art. 6" in (portaria.get("disclaimer_art6") or "")


def test_rtc_componentes_oficiais_e_escopo(result_default):
    result, _ = result_default
    comps = _rt(result).get("componentes") or []
    assert len(comps) == 3
    por_repo = {c["repositorio"]: c for c in comps}
    rr = por_repo["ReceitaFederal/calculadora-rtc-regime-regular"]
    assert rr["versao"] == "1.6.1" and rr["em_escopo"] is True
    sn = por_repo["ReceitaFederal/calculadora-rtc-simples-nacional"]
    assert sn["versao"] == "0.0.6" and sn["em_escopo"] is True
    danfse = por_repo["ReceitaFederal/calculadora-rtc-gerador-danfse"]
    assert danfse["em_escopo"] is False


def test_hashes_da_portaria_transcritos_do_dou(result_default):
    """SHA-1 dos commits e SHA-512 dos pacotes devem bater com o DOU
    (valores auditados em docs/vault/26_PLANO_RTC.md §4.4)."""
    result, _ = result_default
    comps = _rt(result).get("componentes") or []
    sha1 = {c["sha1_commit"] for c in comps}
    assert "150cccbe414d4a5edea703e4f7a424af5aa222c7" in sha1  # regime-regular
    assert "c5b0f01c8351c3f0d0795cc617b29d233e9f98df" in sha1  # simples-nacional
    assert "8d79e6b2f7fad6375340afcb51c85ed370c64a14" in sha1  # danfse
    sha512 = {c["sha512_zip"] for c in comps}
    assert any(h.startswith("bdd0c8501b59718cca5c52778fc7607a") and h.endswith("e4f32143") for h in sha512)
    assert any(h.startswith("6fba4ee5419482e20015e6051d47a3df") for h in sha512)
    assert any(h.startswith("2f0874d9b057b347d0196c97f18f0ee0") for h in sha512)
    for c in comps:
        assert c.get("pacote_zip") and c.get("url", "").startswith("https://github.com/ReceitaFederal/")


def test_rtc_fonte_nao_altera_calculo(result_default):
    """Bloco estritamente consultivo: indicadores e Usos==Fontes intactos."""
    result, _ = result_default
    ind = result.get("indicadores_viabilidade") or {}
    assert ind.get("vpl_liquido_12aa_rs") is not None
    uf = result.get("usos_e_fontes") or {}
    assert uf.get("usos_total_rs") == uf.get("fontes_total_rs")


# ---------------------------------------------------------------------------
# 2. ncm_produto — override do proponente e curadoria preset → NCM
# ---------------------------------------------------------------------------

def test_ncm_produto_override_normalizado():
    inp = MinimumViableProjectInputs(ncm_produto="02102000")
    result = FinancialViabilityDAG(inp).evaluate()
    fonte = _rt(result)
    assert fonte["ncm_produto"] == "0210.20.00"
    assert fonte["ncm_produto_valido"] is True


@pytest.mark.parametrize("ncm_in,esperado", [
    ("0210.20.00", "0210.20.00"),
    ("04 0900 00", "0409.00.00"),
    ("85414300", "8541.43.00"),
])
def test_normalizar_ncm_formatos_aceitos(ncm_in, esperado):
    assert rtc_fonte.normalizar_ncm(ncm_in)["normalizado"] == esperado


def test_ncm_invalido_sinalizado():
    inp = MinimumViableProjectInputs(ncm_produto="123")
    result = FinancialViabilityDAG(inp).evaluate()
    fonte = _rt(result)
    assert fonte["ncm_produto_valido"] is False
    assert fonte["ncm_produto"] == "123"
    assert fonte["ncm_produto_nota"] == "formato_invalido"


def test_ncm_ausente_orienta():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    fonte = _rt(result)
    assert fonte["ncm_produto"] is None
    assert fonte["ncm_produto_nota"] == "nao_informado"
    assert "ncm_produto" in fonte["ncm_produto_observacao"]


def test_todos_presets_declaram_ncm_curado():
    assert len(presets_to.PRESETS_TO) == 10
    for p in presets_to.PRESETS_TO:
        ref = rtc_fonte.PRESET_NCM.get(p["id"])
        assert ref, f"preset {p['id']} sem NCM curado em rtc_fonte.PRESET_NCM"
        assert p["inputs"].get("ncm_produto") == ref["ncm"]
        assert rtc_fonte.normalizar_ncm(ref["ncm"])["valido"] is True
        assert p.get("ncm_observacao")


def test_match_and_scale_propaga_ncm_sem_sobrescrever_usuario():
    merged, meta = presets_to.match_and_scale_preset_to_inputs(
        {"produto_principal": "Queijo coalho artesanal (kg)"}
    )
    assert meta["matched"] is True and meta["preset_id"] == "queijo_coalho"
    assert merged["ncm_produto"] == "0406.10.90"
    merged2, _ = presets_to.match_and_scale_preset_to_inputs(
        {"produto_principal": "Queijo coalho artesanal (kg)", "ncm_produto": "0406.90.00"}
    )
    assert merged2["ncm_produto"] == "0406.90.00"


# ---------------------------------------------------------------------------
# 3. Exportações — memorial HTML, PDF e planilha XLSX
# ---------------------------------------------------------------------------

def test_definitivo_html_cita_portaria_e_hashes(result_default):
    result, inp = result_default
    html = documents.render_projeto_definitivo(result, inp)
    assert "Portaria Cotec" in html
    assert "calculadora-rtc-regime-regular" in html
    assert "150cccbe414d4a5edea703e4f7a424af5aa222c7" in html
    assert "c5b0f01c8351c3f0d0795cc617b29d233e9f98df" in html
    # Produto charque (default) não declara NCM no MVPS → nota de ausência
    assert "NCM" in html


def test_pdf_lines_cita_portaria_e_ncm():
    inp = MinimumViableProjectInputs(ncm_produto="02102000")
    result = FinancialViabilityDAG(inp).evaluate()
    texto = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "Portaria Cotec" in texto
    assert "calculadora-rtc-regime-regular" in texto
    assert "150cccbe414d4a5edea703e4f7a424af5aa222c7" in texto
    assert "bdd0c8501b59718cca5c52778fc7607a" in texto
    assert "0210.20.00" in texto


def test_xlsx_aba_tributos_cita_rtc(result_default):
    result, inp = result_default
    buffer = generate_viability_xlsx(result, inp)
    wb = openpyxl.load_workbook(buffer)
    ws = wb["Tributos & Auditoria"]
    valores = {str(c.value) for row in ws.iter_rows() for c in row if c.value}
    flat = " | ".join(valores)
    assert "FONTE OFICIAL — CALCULADORA RTC DA RECEITA FEDERAL (PORTARIA COTEC Nº 342/2026)" in flat
    assert "ReceitaFederal/calculadora-rtc-regime-regular" in flat
    assert "150cccbe414d4a5edea703e4f7a424af5aa222c7" in flat
    assert "Portaria Cotec nº 342/2026" in flat
