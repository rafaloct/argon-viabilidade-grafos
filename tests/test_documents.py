"""Testes dos documentos (Carta Consulta / Projeto Definitivo) em HTML e PDF."""

import dataclasses

import pytest
from fastapi.testclient import TestClient

from src import documents
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

pytestmark = pytest.mark.usefixtures("auth_ok")  # FIX-CONF-02: rotas de dossiê exigem sessão

PROJECT_ID = "99999999-8888-7777-6666-555555555555"


@pytest.fixture()
def client():
    return TestClient(app)


def _result_and_inputs():
    inp = MinimumViableProjectInputs()
    result = FinancialViabilityDAG(inp).evaluate()
    return result, inp


class FakeDocsClient:
    def __init__(self, row):
        self._row = row

    def select(self, table, params=None):
        return [self._row] if self._row else []


def _row():
    result, inp = _result_and_inputs()
    return {
        "id": PROJECT_ID,
        "calculated_kpis": result,
        "mvps_inputs": dataclasses.asdict(inp),
    }


def test_render_carta_consulta_html():
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert "Carta Consulta" in html
    assert "Usos e Fontes" in html
    assert "VPL" in html
    assert "Enquadramento" in html
    assert inp.razao_social in html
    assert "<html" in html
    # Valores reais do motor formatados em BRL (não apenas os rótulos das seções)
    vpl = result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]
    assert vpl != 0
    assert _brl_fmt(vpl) in html
    assert _brl_fmt(result["usos_e_fontes"]["usos_total_rs"]) in html
    assert _brl_fmt(result["usos_e_fontes"]["financiamento_fomento_rs"]) in html


def test_render_projeto_definitivo_html():
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Projeto Definitivo" in html
    assert "Projeção Anual" in html
    assert "Auditoria" in html
    assert "Usos e Fontes" in html


def test_render_projeto_definitivo_formato_oficial():
    """Capa formal, sumário numerado, seções numeradas com page-break (legado)."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    # Capa própria com programa, razão social, município/UF, instituição e local/data
    assert 'class="capa"' in html
    assert "Fundo Constitucional de Financiamento do Norte" in html  # programa FNO
    assert inp.razao_social in html
    assert "Palmas/TO" in html
    assert (
        "Projeto apresentado ao Banco da Amazônia" in html
        or "Instituição Financeira" in html
    )
    # Sumário numerado após a capa
    assert "Sumário" in html
    assert 'class="toc"' in html
    assert html.index('class="capa"') < html.index('class="sumario"') < html.index('class="doc-section"')
    # Numeração de seções estilo legado (1., 2., ...) e page-break por seção
    assert '<h2><span class="sec-num">1.</span> Identificação do Empreendimento</h2>' in html
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html
    assert "page-break-before" in html or "break-before" in html
    assert "@media print" in html
    # Rodapé/cabeçalho de página: @page com contador + rodapé fixo de impressão
    assert "@page" in html
    assert "counter(page)" in html
    assert "Página" in html
    assert 'class="page-footer"' in html


def test_render_carta_consulta_sem_estrutura_formal():
    """Carta Consulta permanece resumo executivo, sem capa/sumário/page-breaks."""
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert 'class="capa"' not in html
    assert 'class="sumario"' not in html
    assert "doc-section" not in html
    assert "page-break-before" not in html


def test_render_pdf_definitivo_capa_e_sumario():
    """PDF definitivo abre com capa (programa/razão social/local) e sumário."""
    pypdf = pytest.importorskip("pypdf")
    import io

    result, inp = _result_and_inputs()
    pdf_bytes = documents.render_pdf(result, inp, definitivo=True)
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 3
    capa = reader.pages[0].extract_text()
    assert "FNO" in capa
    assert "Duty" in capa
    assert "Palmas" in capa
    assert "Projeto apresentado" in capa
    sumario = reader.pages[1].extract_text()
    assert "SUMÁRIO" in sumario
    assert "IDENTIFICAÇÃO" in sumario


def test_render_pdf_bytes():
    result, inp = _result_and_inputs()
    pdf = documents.render_pdf(result, inp)
    assert pdf[:5] == b"%PDF-"
    pdf_def = documents.render_pdf(result, inp, definitivo=True)
    assert pdf_def[:5] == b"%PDF-"
    assert len(pdf_def) > len(pdf)


def test_documents_endpoint_html(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=html")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/html")
    assert "Carta Consulta" in res.text
    assert "Usos e Fontes" in res.text


def test_documents_endpoint_definitivo(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=definitivo&format=html")
    assert res.status_code == 200
    assert "Projeto Definitivo" in res.text
    assert "Auditoria" in res.text


def test_documents_endpoint_pdf(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    res = client.get(f"/projects/{PROJECT_ID}/documents?kind=carta_consulta&format=pdf")
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content[:5] == b"%PDF-"


def test_documents_endpoint_not_found(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(None))
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 404


def test_documents_endpoint_invalid_params(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: FakeDocsClient(_row()))
    assert client.get(f"/projects/{PROJECT_ID}/documents?kind=x").status_code == 422
    assert client.get(f"/projects/{PROJECT_ID}/documents?format=docx").status_code == 422


def test_documents_endpoint_without_client_503(client, monkeypatch):
    monkeypatch.setattr("src.db.get_client", lambda: None)
    res = client.get(f"/projects/{PROJECT_ID}/documents")
    assert res.status_code == 503


def test_render_projeto_definitivo_valores_reais_ncg_fc_peo():
    """Regressão: seções NCG, Fluxo de Caixa e PEO/PEF devem renderizar valores
    reais do motor (auditoria M44 encontrou chaves mortas → células vazias)."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    # NCG — capital de giro próprio ano 1
    giro_proprio = result["capital_giro_detalhado"]["capital_giro_proprio_rs"][0]
    assert giro_proprio > 0
    assert f"{giro_proprio:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") in html \
        or f"{giro_proprio:,.2f}" in html
    # Fluxo de caixa — saldo líquido ano 1
    saldo = result["fluxo_caixa_detalhado"]["saldo_caixa_liquido_anual_rs"][0]
    assert saldo != 0
    assert "Saldo" in html
    # PEO/PEF — valores em R$ do primeiro ano
    peo = result["projecao_anual"]["peo_rs"][0]
    pef = result["projecao_anual"]["pef_rs"][0]
    assert peo > 0 and pef > 0
    assert "PEO" in html and "PEF" in html


def _brl_fmt(v):
    """Mesmo formato de documents._brl para comparar valores renderizados."""
    return "R$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def test_render_projeto_definitivo_camada_narrativa_legado():
    """Camada de prosa do documento legado: cada seção do definitivo abre com
    parágrafo narrativo ('memória de cálculo') interpolando valores reais."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    paragrafos = html.count('<p class="narrativa">')
    # 21 seções com prosa introdutória (legado §4.1-5.7.1 / V.1-V.3.3)
    assert paragrafos >= 18
    # Enquadramento narrativo (seção pura-prosa no legado)
    enq = result["enquadramento_e_financiadores"]
    assert enq["enquadramento_societario_tributario"] in html
    assert "competente para o financiamento" in html
    # Memória Fleuriet do capital de giro com os prazos parametrizados
    assert "metodologia Fleuriet" in html
    assert f"caixa mínimo de {inp.prazo_caixa_minimo_dias:.0f} dias" in html
    # Narrativa de retorno (legado §V.3.2 — valor atual líquido)
    assert "taxa mínima de atratividade" in html
    assert _brl_fmt(result["indicadores_viabilidade"]["vpl_liquido_12aa_rs"]) in html
    # Fases da dívida do legado §4.3 (carência/amortização/prazo)
    assert "fases da dívida" in html
    # Memória da projeção de resultado (legado §5.5.1)
    assert "deduções sobre vendas" in html
    assert f"{inp.aliquota_icms_vendas * 100:.0f}%" in html


def test_render_carta_consulta_tem_narrativa_nas_secoes_compartilhadas():
    """A Carta Consulta herda a prosa introdutória das seções compartilhadas."""
    result, inp = _result_and_inputs()
    html = documents.render_carta_consulta(result, inp)
    assert '<p class="narrativa">' in html
    assert "usos = fontes" in html


def test_render_projeto_definitivo_dre_detalhada():
    """DRE gerencial renderiza valores reais do motor."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "DRE — Demonstrativo do Resultado do Exercício" in html
    assert "EBITDA / LAJIDA (EBIT + depreciação)" in html
    dre = result["dre_detalhada"]
    assert _brl_fmt(dre["receita_bruta_rs"][0]) in html
    assert _brl_fmt(dre["lucro_bruto_rs"][1]) in html
    assert _brl_fmt(dre["ebitda_lajida_rs"][2]) in html
    assert _brl_fmt(dre["lucro_liquido_rs"][-1]) in html


def test_render_projeto_definitivo_cronograma_anual_divida():
    """Cronograma anual da dívida: saldo, amortização, juros e serviço por ano."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Cronograma Anual da Dívida" in html
    crono = result["cronograma_divida"]
    assert len(crono) == 6
    assert _brl_fmt(crono[0]["saldo_devedor_inicial_rs"]) in html
    assert _brl_fmt(crono[1]["amortizacao_principal_rs"]) in html
    assert _brl_fmt(crono[3]["juros_fno_rs"]) in html
    assert _brl_fmt(crono[-1]["servico_total_divida_rs"]) in html


def test_render_projeto_definitivo_solvencia_icsd_dscr():
    """Solvência bancária: ICSD ano a ano, CFADS, piso DSCR e parecer do comitê."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Solvência Bancária" in html
    assert "ICSD" in html and "DSCR" in html and "CFADS" in html
    sol = result["solvencia_bancaria"]
    assert f"{sol['media_icsd']:.2f}" in html
    assert f"{sol['media_icsd_cfads']:.2f}" in html
    assert f"{sol['politica']['piso_dscr']:.2f}" in html
    assert f"{sol['politica']['dscr_minimo_observado']:.2f}" in html
    assert _brl_fmt(sol["cfads_rs"][0]) in html
    import html as _html
    assert _html.escape(sol["parecer_solvencia_comite"]) in html


def test_render_projeto_definitivo_regimes_tributarios():
    """Comparativo consultivo de regimes: LR, LP, Simples e apuração de ICMS."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Análise de Regimes Tributários" in html
    assert "Apuração de ICMS" in html
    art = result["analise_regime_tributario"]
    assert _brl_fmt(art["irpj_csll_efetivo_rs"][0]) in html
    assert _brl_fmt(art["irpj_csll_lucro_presumido_rs"][0]) in html
    assert _brl_fmt(art["das_simples_anexo_ii_rs"][-1]) in html
    assert f"{art['simples_anexo_ii_aliquota_efetiva_pct'][0]:.2f}%" in html
    assert _brl_fmt(art["icms_detalhado"]["recolher_rs"][0]) in html


def test_render_projeto_definitivo_icms_st_consultivo():
    """ICMS-ST (opt-in): subseção consultiva com tabela ano a ano, parâmetros e
    observação — só renderiza quando o motor emite o bloco 'icms_st'."""
    inp = MinimumViableProjectInputs(aplicar_icms_st=True, pct_vendas_interestaduais=0.30)
    result = FinancialViabilityDAG(inp).evaluate()
    html = documents.render_projeto_definitivo(result, inp)
    st = result["icms_st"]
    assert "ICMS Substituição Tributária (Consultivo)" in html
    assert _brl_fmt(st["rob_interestadual_rs"][0]) in html
    assert _brl_fmt(st["base_st_rs"][0]) in html
    assert _brl_fmt(st["icms_st_a_recolher_rs"][0]) in html  # 132.283,80
    assert "MVA ajustada" in html and "40.00%" in html
    assert st["observacao"] in html
    # Espelho no corpo de linhas do PDF definitivo
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "ICMS Substituição Tributária" in corpo
    assert documents._num(st['icms_st_a_recolher_rs'][0]) in corpo
    assert st["observacao"] in corpo
    # Sem a flag o bloco nem é emitido nem renderizado
    result_off, inp_off = _result_and_inputs()
    assert "icms_st" not in result_off
    html_off = documents.render_projeto_definitivo(result_off, inp_off)
    assert "ICMS Substituição Tributária" not in html_off


def test_render_projeto_definitivo_reforma_tributaria_consumo():
    """Reforma Tributária do Consumo: cronograma de transição + carga atual x IVA."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Reforma Tributária do Consumo" in html
    assert "Cesta Básica Nacional" in html
    rt = result["reforma_tributaria_consumo"]
    assert "EC nº 132/2023" in html
    assert f"{rt['carga_consumo_atual_pct_rob']:.2f}%" in html
    assert f"{rt['aliquota_referencia_status']['trava_legal_pct']:.2f}%" in html
    assert rt["cronograma_transicao"][0]["periodo"] in html


def test_render_projeto_definitivo_tir_horizonte_completo():
    """TIR por horizonte: nominal (período/anual/mensal) e descontada completas."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "TIR anual" in html and "TIR mensal" in html
    assert "TIR descontada anual" in html and "TIR descontada mensal" in html
    for t in result["indicadores_viabilidade"]["tir_por_horizonte"]:
        assert f"{t['tir_anual_pct']:.2f}%" in html
        assert f"{t['tir_mensal_pct']:.2f}%" in html
        assert f"{t['tir_descontada_anual_pct']:.2f}%" in html


def test_render_projeto_definitivo_usos_fontes_split_realizado():
    """Split Realizado x A Realizar do quadro de Usos e Fontes."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Realizado" in html and "A realizar" in html
    split = result["usos_fontes_split_realizado"]
    assert _brl_fmt(split["usos_realizado_rs"]) in html
    assert _brl_fmt(split["usos_a_realizar_rs"]) in html
    assert _brl_fmt(split["fontes_a_realizar_rs"]) in html


def test_pdf_lines_definitivo_novas_secoes_bancarias():
    """_pdf_lines (definitivo) carrega as mesmas seções novas do documento HTML."""
    result, inp = _result_and_inputs()
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    for marcador in [
        "DRE - DEMONSTRATIVO DO RESULTADO",
        "FLUXO DE CAIXA DO PROJETO",
        "CRONOGRAMA ANUAL DA DÍVIDA",
        "DEMONSTRATIVO MENSAL DA DÍVIDA",
        "SOLVÊNCIA BANCÁRIA (ICSD/DSCR)",
        "REGIMES TRIBUTÁRIOS",
        "REFORMA TRIBUTÁRIA DO CONSUMO",
        "ANÁLISE DE ESTRESSE",
        "TRILHA DE AUDITORIA",
    ]:
        assert marcador in corpo
    sol = result["solvencia_bancaria"]
    assert documents._num(sol['media_icsd']) in corpo
    dre = result["dre_detalhada"]
    assert documents._num(dre['ebitda_lajida_rs'][0]) in corpo


def test_render_projeto_definitivo_memoria_embalagem():
    """Memória de Embalagem (embalagem_detalhada): tabela ano a ano dentro da
    seção de projeção/custos, com espelho em _pdf_lines — e guarda de bloco vazio."""
    result, inp = _result_and_inputs()
    html = documents.render_projeto_definitivo(result, inp)
    assert "Memória de Embalagem" in html
    emb = result["embalagem_detalhada"]
    assert _brl_fmt(emb["saco_vacuo_30kg_rs"][0]) in html
    assert _brl_fmt(emb["saco_1kg_rs"][0]) in html
    assert _brl_fmt(emb["caixa_papelao_rs"][0]) in html
    assert _brl_fmt(emb["custo_total_rs"][-1]) in html
    # Espelho no corpo de linhas do PDF definitivo
    corpo = "\n".join(documents._pdf_lines(result, inp, definitivo=True))
    assert "MEMÓRIA DE EMBALAGEM" in corpo
    assert documents._num(emb['custo_total_rs'][0]) in corpo
    # Sem o bloco, nada é renderizado (guarda de dados vazios)
    result_vazio = {**result, "embalagem_detalhada": {}}
    html_vazio = documents.render_projeto_definitivo(result_vazio, inp)
    assert "Memória de Embalagem" not in html_vazio


def test_static_index_paineis_discriminados():
    """SPA (static_index.html): painéis 'disc-panel' para o orçamento
    discriminado (CAPEX itemizado + quadro de pessoal) e o split
    realizado x a realizar dentro de renderFinancialStatements."""
    from pathlib import Path
    src_html = (
        Path(__file__).resolve().parents[1] / "src" / "static_index.html"
    ).read_text(encoding="utf-8")
    assert 'id="statementViewDiscriminado"' in src_html
    for bloco in ("detalhamento_pessoal", "detalhamento_capex", "usos_fontes_split_realizado"):
        assert bloco in src_html
    # Balanceamento de tags details/summary após a edição dos painéis
    assert src_html.count("<details") == src_html.count("</details>")
    assert src_html.count("<summary") == src_html.count("</summary>")
