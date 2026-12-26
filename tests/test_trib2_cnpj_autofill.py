"""Testes do contrato TRIB-2 — CNPJ autofill inteligente.

Fila auto-desenvolvimento (obsidian-vault/Fila-Auto-desenvolvimento.md): estender
a Etapa 1 com a base pública de CNPJ (BrasilAPI, espelho dos
Dados Públicos CNPJ da Receita Federal) — razão social, município, CNAE e flag
Simples Nacional → mostrar para conferência e sugerir a cadeia
produtiva na Etapa 2 da Trilha, eliminando o fallback genérico de coeficientes.

Camadas cobertas:

1. **Backend** (``src/enrich.py``): ``cadeia_from_cnae`` resolve o CNAE fiscal
   para a cadeia dos casos-base TO (mapa explícito por prefixo CNAE 2.3 +
   fallback por palavras-chave na descrição — as mesmas ``_PRESET_KEYWORDS`` da
   Trilha); a opção pelo Simples/MEI é só informação, sem deduzir regime;
   a resposta expõe blocos ``simples``, ``empresa``, ``sugestao`` e ``alertas``.
2. **Frontend** (``static_index.html``): Etapa 1 consulta só por clique e guarda
   a sugestão; a Etapa 2 exibe o banner ``#trilhaCadeiaSugestao`` com o modelo
   da atividade real — nunca os números genéricos de charque.

Se alguém remover a flag do Simples, quebrar o mapeamento CNAE→cadeia ou apagar
o banner da Etapa 2, este teste quebra.
"""

import re
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from src import enrich
from src.api import app

STATIC_INDEX = Path(__file__).resolve().parents[1] / "src" / "static_index.html"

CNPJ = "11.222.333/0001-81"
CNPJ_DIGITS = "11222333000181"

LATICINIO_SIMPLES = {
    "cnpj": CNPJ_DIGITS,
    "razao_social": "Laticínio Boa Vista LTDA",
    "nome_fantasia": "Queijos Boa Vista",
    "municipio": "Araguaína",
    "uf": "TO",
    "cnae_fiscal": 1052000,
    "cnae_fiscal_descricao": "Fabricação de produtos lácteos",
    "opcao_pelo_simples": True,
    "data_opcao_pelo_simples": "2019-04-01",
    "opcao_pelo_mei": False,
    "capital_social": 150000,
    "porte": "05",
    "descricao_porte": "Microempresa",
    "descricao_situacao_cadastral": "ATIVA",
    "descricao_identificador_matriz_filial": "MATRIZ",
    "codigo_municipio_ibge": 1702109,
    "cnaes_secundarios": [
        {"codigo": 4711302, "descricao": "Comércio varejista de mercadorias em geral"}
    ],
}


def _mock_client(payload=None, status=200):
    def handler(request):
        return httpx.Response(status, json=payload if payload is not None else LATICINIO_SIMPLES)

    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def html() -> str:
    return STATIC_INDEX.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. CNAE fiscal → cadeia produtiva (mapa explícito)
# ---------------------------------------------------------------------------


def test_cadeia_from_cnae_mapa_explicito():
    assert enrich.cadeia_from_cnae(1052000) == "queijo_coalho"          # produtos lácteos
    assert enrich.cadeia_from_cnae("1013901") == "charque_bovino"       # produtos de carne
    assert enrich.cadeia_from_cnae("0313201") == "piscicultura_tilapia"  # aquicultura água doce
    assert enrich.cadeia_from_cnae("2330305") == "ceramica_tijolo"      # artefatos de cimento
    assert enrich.cadeia_from_cnae("0151201") == "bovinocultura_corte"  # criação de bovinos
    assert enrich.cadeia_from_cnae("1063500") == "farinha_mandioca"     # farinha de mandioca
    assert enrich.cadeia_from_cnae("0159801") == "mel_abelhas"          # apicultura (0159-8/01; 0159-8/02 é animais de estimação)


def test_cadeia_from_cnae_codigo_vence_descricao():
    """CNAE 0151-2-02 (criação de bovinos p/ leite) é fazenda, não laticínio:
    o mapa explícito do código prevalece sobre a palavra 'leite' da descrição."""
    assert enrich.cadeia_from_cnae("0151202", "Criação de bovinos para produção de leite") == "bovinocultura_corte"


def test_cadeia_from_cnae_fallback_descricao():
    """CNAE fora do mapa → fallback por palavras-chave (mesmas da Trilha)."""
    assert enrich.cadeia_from_cnae("9690399", "Atividades artesanais em capim dourado") == "capim_dourado_artesanato"
    assert enrich.cadeia_from_cnae("3511500", "Geração de energia elétrica solar fotovoltaica") == "energia_solar_rural"


def test_cadeia_from_cnae_sem_match():
    assert enrich.cadeia_from_cnae("8411600", "Administração pública em geral") is None
    assert enrich.cadeia_from_cnae(None) is None
    assert enrich.cadeia_from_cnae("") is None


# ---------------------------------------------------------------------------
# 2. Simples/MEI: informação da consulta, nunca regime deduzido
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("simples,mei", [
    (True, False), (False, True), (False, False), (False, None), (None, None),
])
def test_simples_e_mei_nao_viram_regime(simples, mei):
    """Não optante pode ser Lucro Real; MEI paga DAS fixo, não Anexo II."""
    payload = dict(LATICINIO_SIMPLES, opcao_pelo_simples=simples, opcao_pelo_mei=mei)
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client(payload=payload))
    assert res["simples"]["opcao_pelo_simples"] is simples
    assert res["simples"]["opcao_pelo_mei"] is mei
    assert "regime_tributario" not in str(res)


# ---------------------------------------------------------------------------
# 3. Resposta enriquecida: cadeia sugerida, CNAE formatado, empresa, alertas
# ---------------------------------------------------------------------------


def test_sugestao_cadeia_produtiva():
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client())
    sug = res["sugestao"]
    assert sug["cadeia_id"] == "queijo_coalho"
    assert sug["preset_id"] == "queijo_coalho"
    assert "Queijo" in (sug["produto"] or "")
    assert sug["cnae_descricao"] == "Fabricação de produtos lácteos"
    assert res["cnae"]["cadeia_derivada"] == "queijo_coalho"


def test_cnae_formatado_e_resolved():
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client())
    assert res["cnae"]["codigo_formatado"] == "1052-0/00"
    assert res["resolved"]["cnae_principal"] == "1052-0/00"


def test_empresa_bloco_cadastral():
    res = enrich.enrich_from_cnpj(CNPJ, client=_mock_client())
    emp = res["empresa"]
    assert emp["situacao_cadastral"] == "ATIVA"
    assert emp["porte"] == "Microempresa"
    assert emp["capital_social"] == 150000
    assert emp["matriz_filial"] == "MATRIZ"
    assert emp["codigo_municipio_ibge"] == 1702109
    assert emp["cnaes_secundarios"][0]["codigo"] == 4711302
    assert res["alertas"] == []


def test_alerta_situacao_baixada():
    payload = dict(LATICINIO_SIMPLES, descricao_situacao_cadastral="BAIXADA")
    res = enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(payload=payload))
    assert any("BAIXADA" in a for a in res["alertas"])


def test_alerta_empresa_fora_do_to():
    payload = dict(LATICINIO_SIMPLES, uf="GO")
    res = enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(payload=payload))
    assert any("GO" in a for a in res["alertas"])


def test_sem_cadeia_sugestao_none():
    payload = dict(
        LATICINIO_SIMPLES,
        cnae_fiscal=8411600,
        cnae_fiscal_descricao="Administração pública em geral",
    )
    res = enrich.enrich_from_cnpj(CNPJ_DIGITS, client=_mock_client(payload=payload))
    assert res["sugestao"] is None
    assert res["cnae"]["cadeia_derivada"] is None


# ---------------------------------------------------------------------------
# 4. Endpoint /projects/enrich propaga os blocos novos
# ---------------------------------------------------------------------------


def test_enrich_endpoint_propaga_blocos_trib2(client, monkeypatch):
    monkeypatch.setattr(
        "src.enrich.enrich_from_cnpj",
        lambda digits: {
            "resolved": {
                "razao_social": "X",
                "uf": "TO",
                "setor": "INDUSTRIA",
                "cnae_principal": "1052-0/00",
            },
            "unresolved": ["produto_principal"],
            "fonte": "brasilapi",
            "cnae": {"codigo": 1052000, "cadeia_derivada": "queijo_coalho"},
            "simples": {"opcao_pelo_simples": True},
            "empresa": {"situacao_cadastral": "ATIVA"},
            "sugestao": {"preset_id": "queijo_coalho", "preset_nome": "Queijo coalho"},
            "alertas": [],
        },
    )
    res = client.post("/projects/enrich", json={"cnpj_ou_cpf": CNPJ})
    assert res.status_code == 200
    body = res.json()
    assert body["sugestao"]["preset_id"] == "queijo_coalho"
    assert body["simples"]["opcao_pelo_simples"] is True


# ---------------------------------------------------------------------------
# 5. Contrato de UI (static_index.html)
# ---------------------------------------------------------------------------


def test_ui_banner_cadeia_na_etapa2(html):
    """O banner de sugestão existe dentro do trilhaStep2, antes do preset box."""
    step2 = re.search(r'id="trilhaStep2"(.*?)id="trilhaStep3"', html, re.S)
    assert step2, "trilhaStep2 não encontrado"
    assert 'id="trilhaCadeiaSugestao"' in step2.group(1)


def test_ui_funcoes_cadeia_sugerida(html):
    for fn in ("renderTrilhaCadeiaSugestao", "aplicarCadeiaSugerida", "dispensarCadeiaSugerida"):
        assert f"function {fn}" in html, f"{fn} ausente"
    assert "let trilhaCnpjCadeia" in html


def test_ui_consulta_so_por_clique(html):
    """Um único ponto chama a rota, e só os dois botões chegam a ele."""
    assert html.count("fetch('/projects/enrich',") == 1
    corpo = re.search(r"async function buscarDadosPublicos\(origem\).*?\n    }\n", html, re.S).group(0)
    assert "fetch('/projects/enrich'," in corpo
    chamadas = re.findall(r'.*buscarDadosPublicos\(.*', html)
    assert [c.strip() for c in chamadas if "async function" not in c] == [
        f"""<button type="button" class="btn btn-secondary" onclick="buscarDadosPublicos('{o}')">Buscar dados públicos</button>"""
        for o in ("trilha", "coleta")
    ]
    assert html.count("o CNPJ será enviado à BrasilAPI") == 2


def test_ui_nao_tem_regime_deduzido(html):
    assert "resolved.regime_tributario" not in html
    assert "r.regime_tributario" not in html


def test_ui_render_chamado_nos_ganchos(html):
    """Banner re-renderiza ao carregar presets e ao entrar na Etapa 2."""
    assert "renderTrilhaCadeiaSugestao();" in html
    goto = re.search(r"function trilhaGoTo\(n\).*?\n    }\n", html, re.S)
    assert goto and "renderTrilhaCadeiaSugestao" in goto.group(0)
