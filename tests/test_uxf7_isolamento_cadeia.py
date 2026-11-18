"""Testes do contrato "isolamento por cadeia produtiva" — UXF-7.

Auditoria UX de produção v2 (docs/vault/24_AUDITORIA_UX_PRODUCAO_V2.md, bug
P0): ao trocar o produto na Etapa 2 da Trilha (ex.: "Queijo coalho"), a
avaliação bancária da Etapa 4 herdava coeficientes do caso-base Charque
(``subproduto_nome``, ``coef_materia_prima_por_kg``, sinalizados como
REQUIRES_CONFIRMATION) — o estado inicial do projeto não era isolado por
cadeia produtiva.

Correção em duas camadas:

1. **Backend** (``detect_template_default_inheritance``): a divergência passa
   a ser por *cadeia produtiva*, não pelo nome literal — "Carne de charque
   bovina" (texto que o preset da Trilha injeta) é a mesma cadeia do
   caso-base e não deve gerar falso REQUIRES_CONFIRMATION; campo enviado
   explicitamente vazio (``""``) conta como declarado (ex.: subproduto
   respondido como "nenhum"), só ausência/null herda o default.
2. **Frontend** (``static_index.html``): o campo de coeficiente não nasce
   mais preenchido com 1,54; cada valor estimado carrega a cadeia que o
   gerou (``dataset.estChain``) e ``trilhaProdutoChainChange()`` remove do
   formulário as estimativas de outra cadeia quando o produto muda —
   incluindo desancorar o preset ativo. O auxílio "Não sei" deixa de
   injetar o baseline de charque em produtos de outra cadeia conhecida.

Se alguém recolocar valor hardcoded de charque na Trilha, apagar o
rastreio de cadeia das estimativas ou fizer o guard voltar a comparar o
nome literal do produto, este teste quebra.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.engine import detect_template_default_inheritance

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# 1. Backend — divergência por cadeia, não por nome literal
# ---------------------------------------------------------------------------


def test_variante_charque_mesma_cadeia_nao_sinaliza():
    """'Carne de charque bovina' (texto injetado pelo preset da Trilha) é a
    mesma cadeia do caso-base — os defaults do modelo se aplicam de verdade."""
    payload = {
        "produto_principal": "Carne de charque bovina",
        "coef_materia_prima_por_kg": 1.54,
        "subproduto_nome": "Ossos (kg)",
    }
    out = detect_template_default_inheritance(payload)
    assert out["campos_suspeitos"] == []
    assert out["contaminado"] is False


def test_produto_outra_cadeia_segue_sinalizando():
    out = detect_template_default_inheritance({
        "produto_principal": "Queijo coalho",
        "coef_materia_prima_por_kg": 1.54,  # coeficiente de charque ≠ cadeia queijo
    })
    campos = {c["campo"]: c["origem"] for c in out["campos_suspeitos"]}
    assert campos["coef_materia_prima_por_kg"] == "IDENTICO_AO_MODELO"
    assert campos["subproduto_nome"] == "AUSENTE_HERDADO"


def test_subproduto_declarado_vazio_nao_e_herdado():
    """A Trilha envia ``subproduto_nome: ""`` quando o produtor declara "sem
    subproduto" — vazio explícito é declaração, não herança do caso-base."""
    out = detect_template_default_inheritance({
        "produto_principal": "Queijo coalho",
        "subproduto_nome": "",
        "preco_venda_subproduto_kg": 0,
        "coef_materia_prima_por_kg": 9.0,
    })
    campos = {c["campo"] for c in out["campos_suspeitos"]}
    assert "subproduto_nome" not in campos
    assert "preco_venda_subproduto_kg" not in campos
    assert "coef_materia_prima_por_kg" not in campos
    # Campos realmente ausentes continuam sinalizados (energia, folha…)
    assert "consumo_energia_cap_plena_kwh" in campos


def test_subproduto_ausente_continua_sinalizando():
    out = detect_template_default_inheritance({
        "produto_principal": "Queijo coalho",
    })
    campos = {c["campo"]: c["origem"] for c in out["campos_suspeitos"]}
    assert campos["subproduto_nome"] == "AUSENTE_HERDADO"


def test_evaluate_queijo_sem_vazamento_nos_campos_informados(client):
    """Simula o payload que a Trilha envia para um queijo coalho: os campos
    declarados pelo produtor não podem aparecer como REQUIRES_CONFIRMATION."""
    res = client.post("/projects/evaluate", json={
        "inputs": {
            "produto_principal": "Queijo coalho",
            "subproduto_nome": "",
            "preco_venda_subproduto_kg": 0,
            "coef_materia_prima_por_kg": 9.0,
            "capacidade_instalada_anual_kg": 120_000.0,
            "preco_venda_principal_kg": 28.5,
            "preco_materia_prima_kg": 3.2,
            "uf": "TO",
        }
    })
    assert res.status_code == 200
    avisos = res.json().get("avisos_contaminacao_template") or {}
    campos = {c["campo"] for c in avisos.get("campos_suspeitos", [])}
    assert "subproduto_nome" not in campos
    assert "coef_materia_prima_por_kg" not in campos
    # A receita bruta do Ano 1 é exatamente produção×preço — sem acréscimo de
    # um subproduto fantasma ("Ossos" do caso-base não entra no queijo).
    dre = res.json()["dre_detalhada"]
    assert dre["receita_bruta_rs"][0] == pytest.approx(120_000.0 * 0.5 * 28.5)


def test_caso_base_charque_intocado(client):
    res = client.post("/projects/evaluate", json={"inputs": {}})
    assert res.status_code == 200
    assert "avisos_contaminacao_template" not in res.json()


# ---------------------------------------------------------------------------
# 2. Frontend — estado inicial sem coeficiente de charque
# ---------------------------------------------------------------------------


def test_trilha_coef_sem_valor_hardcoded(html):
    m = re.search(r'<input[^>]*id="trilhaCoef"[^>]*>', html)
    assert m, "input #trilhaCoef não encontrado"
    assert 'value=' not in m.group(0), (
        "trilhaCoef voltou a nascer preenchido com o coeficiente de charque — "
        "o estado inicial do projeto deve ser neutro (UXF-7)"
    )


def test_trilha_produto_dispara_isolamento_de_cadeia(html):
    m = re.search(r'<input[^>]*id="trilhaProduto"[^>]*>', html)
    assert m, "input #trilhaProduto não encontrado"
    assert 'onchange="trilhaProdutoChainChange()"' in m.group(0)


def test_tabela_de_cadeias_espelha_presets(html):
    assert "TRILHA_CHAIN_KEYWORDS" in html
    for cadeia in ("queijo_coalho", "charque_bovino", "piscicultura_tilapia",
                   "capim_dourado_artesanato", "bovinocultura_corte"):
        assert re.search(rf"{cadeia}\s*:\s*\[", html), (
            f"cadeia '{cadeia}' sumiu de TRILHA_CHAIN_KEYWORDS — "
            "manter espelhada com presets_to._PRESET_KEYWORDS"
        )


def test_estimativas_rastreiam_fonte_e_cadeia(html):
    assert "dataset.estSource" in html
    assert "dataset.estChain" in html
    # A limpeza da marca tem de remover o rastreio junto.
    clear = re.search(r"function clearEst\(el\).*?\n    \}", html, re.S)
    assert clear, "clearEst não encontrado"
    assert "estSource" in clear.group(0) and "estChain" in clear.group(0)


def test_isolamento_remove_estimativas_de_outra_cadeia(html):
    fn = re.search(r"function trilhaProdutoChainChange\(\).*?\n    \}", html, re.S)
    assert fn, "trilhaProdutoChainChange não encontrado"
    body = fn.group(0)
    assert "trilhaSameChain" in body
    assert "estSource" in body and "ia" in body, (
        "dados extraídos do relato do produtor (fonte 'ia') devem ser poupados"
    )
    assert "trilhaPresetSel = null" in body, (
        "mudar de cadeia deve desancorar o preset ativo"
    )


def test_preset_marca_estimativas_com_cadeia(html):
    assert "markEst(id, flag, 'preset', presetChain)" in html
    assert "trilhaChainOfPreset" in html


def test_nao_sei_nao_injeta_baseline_charque_em_outra_cadeia(html):
    fn = re.search(r"function trilhaRef\(id\).*?\n    \}", html, re.S)
    assert fn, "trilhaRef não encontrado"
    assert "TRILHA_CHAIN_TEMPLATE" in fn.group(0)
    assert "sem referência genérica para este produto" in fn.group(0)


def test_guard_da_ui_e_por_cadeia(html):
    fn = re.search(r"function updateTemplateGuard\(\).*?\n    \}", html, re.S)
    assert fn, "updateTemplateGuard não encontrado"
    body = fn.group(0)
    assert "trilhaSameChain" in body, (
        "o aviso da Trilha deve comparar a cadeia da estimativa com a do "
        "produto — não o texto literal 'charque'"
    )
    assert "dataset.estSource" in body
