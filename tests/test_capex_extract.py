"""Testes do extrator de itens CAPEX de foto/PDF de orçamento (M94).

Cobre: normalização (whitelist → keywords → fallback), descarte de
``valor_unitario`` inválido, ``quantidade`` default 1, ``descricao`` ≤200,
cap de 60 itens, ``total_extraido_rs`` + divergência >5% vs
``total_declarado``, NaN/inf nunca na saída, ``disponivel:false`` nos
caminhos honestos (sem cadeia LLM, LLM falhou, arquivo ilegível) e o
caminho de visão (imagem → VL apenas no primário).
"""

import base64
import math

import pytest

from src import ai_flows, anexo_analise, capex_extract


# ---------------------------------------------------------------------------
# Helpers de mock — sempre via atributo de módulo (monkeypatch-friendly)
# ---------------------------------------------------------------------------

_LLM_CFG = [("https://llm.test/v1/chat", "key", "modelo-x")]


def _llm_ok(monkeypatch, payload):
    """Cadeia LLM configurada; ``_chamar_llm`` devolve ``payload``.

    Retorna dict ``calls`` para inspecionar mensagens/flags da chamada."""
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    calls = {}

    def fake_chamar(messages, json_mode=True, apenas_primeiro=False):
        calls["messages"] = messages
        calls["json_mode"] = json_mode
        calls["apenas_primeiro"] = apenas_primeiro
        return payload, "openrouter:modelo-x"

    monkeypatch.setattr(anexo_analise, "_chamar_llm", fake_chamar)
    return calls


def _texto_extraido(monkeypatch, texto="conteúdo do orçamento", metodo="texto"):
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda conteudo, mime: (texto, metodo))


def _payload(**kw):
    base = {"itens": [
        {"descricao": "Forno industrial", "quantidade": 2,
         "valor_unitario": 1500.0,
         "categoria_sugerida": "maquinas_equipamentos"},
    ], "total_declarado": 3000.0}
    base.update(kw)
    return base


def _itens(*descricoes):
    return [{"descricao": d, "quantidade": 1, "valor_unitario": 10.0,
             "categoria_sugerida": None} for d in descricoes]


# ---------------------------------------------------------------------------
# Caminho feliz e contrato de saída
# ---------------------------------------------------------------------------

def test_extrai_itens_texto_caminho_feliz(monkeypatch):
    _texto_extraido(monkeypatch)
    calls = _llm_ok(monkeypatch, _payload())
    out = capex_extract.extrair_itens_capex(b"orc", "text/plain", "orc.txt")
    assert set(out) == {"itens", "avisos", "metodo_extracao", "engine",
                        "total_extraido_rs", "total_declarado", "disponivel",
                        "leitura_parcial"}
    assert out["disponivel"] is True
    assert out["metodo_extracao"] == "texto"
    assert out["engine"] == "openrouter:modelo-x"
    assert out["itens"] == [{"categoria": "maquinas_equipamentos",
                            "descricao": "Forno industrial",
                            "quantidade": 2.0,
                            "valor_unitario": 1500.0}]
    assert out["total_extraido_rs"] == 3000.0
    assert out["total_declarado"] == 3000.0
    assert out["avisos"] == []
    # prompt de sistema vai na primeira mensagem
    assert calls["messages"][0]["role"] == "system"
    assert "JSON" in calls["messages"][0]["content"]
    assert calls["json_mode"] is True
    assert calls["apenas_primeiro"] is False


def test_itens_vazios_llm_ok_disponivel_com_aviso(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["disponivel"] is True
    assert out["itens"] == []
    assert any("investimento" in a.lower() for a in out["avisos"])


def test_llm_json_sem_lista_itens(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": "não é lista"})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["disponivel"] is True
    assert out["itens"] == []
    assert out["avisos"]


# ---------------------------------------------------------------------------
# Categoria: whitelist → keywords → fallback
# ---------------------------------------------------------------------------

def test_categoria_sugerida_na_whitelist_e_aceita(monkeypatch):
    _texto_extraido(monkeypatch)
    cats = list(capex_extract.CATEGORIAS_CAPEX)
    assert len(cats) == 9
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": f"item {c}", "quantidade": 1, "valor_unitario": 5.0,
         "categoria_sugerida": c} for c in cats],
        "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert [i["categoria"] for i in out["itens"]] == cats
    assert not any("categoria" in a.lower() for a in out["avisos"])


def test_categoria_sugerida_alias_normalizado(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "x", "quantidade": 1, "valor_unitario": 5.0,
         "categoria_sugerida": "Máquinas e Equipamentos"},
        {"descricao": "y", "quantidade": 1, "valor_unitario": 5.0,
         "categoria_sugerida": "VEICULOS"},
    ], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    cats = [i["categoria"] for i in out["itens"]]
    assert cats == ["maquinas_equipamentos", "veiculo"]


@pytest.mark.parametrize("descricao,cat", [
    ("Forno rotativo a gás", "maquinas_equipamentos"),
    ("Máquina de salsicha", "maquinas_equipamentos"),
    ("Equipamento de refrigeração", "maquinas_equipamentos"),
    ("Mesa inox 2m", "moveis_utensilios"),
    ("Cadeira escritório", "moveis_utensilios"),
    ("Armário de aço", "moveis_utensilios"),
    ("Construção de galpão", "obras_civis"),
    ("Obra de alvenaria", "obras_civis"),
    ("Caminhão baú usado", "veiculo"),
    ("Veículo utilitário", "veiculo"),
    ("Carro de passeio", "veiculo"),
    ("Instalação hidráulica", "instalacoes"),
    ("Rede elétrica trifásica", "instalacoes"),
    ("Montagem da linha", "montagem_engenharia"),
    ("Ensaio de operação assistida", "ensaios_operacionais"),
    ("Treinamento da equipe", "treinamento"),
    ("Capacitação de operadores", "treinamento"),
    ("Terreno 2 hectares", "terreno"),
    ("Lote industrial", "terreno"),
])
def test_keywords_classificam_categoria(monkeypatch, descricao, cat):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": descricao, "quantidade": 1, "valor_unitario": 7.0,
         "categoria_sugerida": "categoria_que_nao_existe"}],
        "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["itens"][0]["categoria"] == cat


def test_fallback_maquinas_com_aviso_agregado(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": _itens("zzx qww", "yyt rre", "ppu iio"),
                          "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert all(i["categoria"] == "maquinas_equipamentos"
               for i in out["itens"])
    # aviso agregado: um só aviso de categoria cobrindo os 3 itens
    avs = [a for a in out["avisos"] if "categoria" in a.lower()
           or "máquinas" in a.lower()]
    assert len(avs) == 1
    assert "3" in avs[0]


# ---------------------------------------------------------------------------
# valor_unitario: inválido → descarta + aviso (nunca inventa preço)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("valor", [0, -10.0, float("nan"), float("inf"),
                                   float("-inf"), "abc", None])
def test_valor_unitario_invalido_descarta(monkeypatch, valor):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "Bom item", "quantidade": 1, "valor_unitario": 10.0,
         "categoria_sugerida": "maquinas_equipamentos"},
        {"descricao": "Item ruim", "quantidade": 1, "valor_unitario": valor,
         "categoria_sugerida": "maquinas_equipamentos"}],
        "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert [i["descricao"] for i in out["itens"]] == ["Bom item"]
    assert any("preço" in a.lower() or "valor" in a.lower()
               for a in out["avisos"])


def test_item_sem_descricao_descartado(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "   ", "quantidade": 1, "valor_unitario": 10.0},
        {"quantidade": 1, "valor_unitario": 10.0},
        "entrada que nem dict é",
        {"descricao": "Ok", "quantidade": 1, "valor_unitario": 10.0},
    ], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert [i["descricao"] for i in out["itens"]] == ["Ok"]
    assert out["avisos"]


# ---------------------------------------------------------------------------
# quantidade: inválida → 1 + aviso
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("qtd", [0, -2, float("nan"), float("inf"), "x", None])
def test_quantidade_invalida_default_1(monkeypatch, qtd):
    _texto_extraido(monkeypatch)
    item = {"descricao": "Forno", "quantidade": qtd,
            "valor_unitario": 10.0}
    _llm_ok(monkeypatch, {"itens": [item], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["itens"][0]["quantidade"] == 1.0
    assert any("quantidade" in a.lower() for a in out["avisos"])


def test_quantidade_fracionaria_preservada(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "Tubo m", "quantidade": 2.5, "valor_unitario": 10.0,
         "categoria_sugerida": "instalacoes"}],
        "total_declarado": 25.0})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["itens"][0]["quantidade"] == 2.5
    assert out["total_extraido_rs"] == 25.0
    assert not out["avisos"]


# ---------------------------------------------------------------------------
# descricao: strip + ≤200 chars
# ---------------------------------------------------------------------------

def test_descricao_strip_e_trunca_200(monkeypatch):
    _texto_extraido(monkeypatch)
    longa = "X" * 250
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "  Forno  ", "quantidade": 1, "valor_unitario": 1.0},
        {"descricao": longa, "quantidade": 1, "valor_unitario": 1.0}],
        "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["itens"][0]["descricao"] == "Forno"
    assert len(out["itens"][1]["descricao"]) == 200


# ---------------------------------------------------------------------------
# Cap de 60 itens
# ---------------------------------------------------------------------------

def test_cap_60_itens_com_aviso(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": f"item {i}", "quantidade": 1, "valor_unitario": 1.0,
         "categoria_sugerida": "maquinas_equipamentos"}
        for i in range(65)], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert len(out["itens"]) == 60
    assert out["total_extraido_rs"] == 60.0
    assert any("60" in a for a in out["avisos"])


# ---------------------------------------------------------------------------
# total_extraido_rs × total_declarado (divergência >5% → aviso)
# ---------------------------------------------------------------------------

def test_divergencia_total_maior_5pct_avisa(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "a", "quantidade": 1, "valor_unitario": 1000.0}],
        "total_declarado": 1300.0})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["total_extraido_rs"] == 1000.0
    assert out["total_declarado"] == 1300.0
    assert any("total" in a.lower() and "orçamento" in a.lower()
               for a in out["avisos"])


def test_divergencia_ate_5pct_sem_aviso(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "a", "quantidade": 1, "valor_unitario": 1000.0}],
        "total_declarado": 1040.0})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert not any("diverg" in a.lower() or "diferença" in a.lower()
                   or ("total" in a.lower() and "orçamento" in a.lower())
                   for a in out["avisos"])


@pytest.mark.parametrize("decl", [float("nan"), float("inf"), -5.0, "abc"])
def test_total_declarado_invalido_vira_none(monkeypatch, decl):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "a", "quantidade": 1, "valor_unitario": 10.0}],
        "total_declarado": decl})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["total_declarado"] is None
    assert not any("orçamento" in a.lower() for a in out["avisos"])


# ---------------------------------------------------------------------------
# NaN/inf NUNCA entram na saída (regra duríssima M92)
# ---------------------------------------------------------------------------

def test_nan_inf_nunca_na_saida(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "ok", "quantidade": float("nan"),
         "valor_unitario": 10.0},
        {"descricao": "ruim", "quantidade": 1,
         "valor_unitario": float("inf")},
    ], "total_declarado": float("nan")})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    for it in out["itens"]:
        assert math.isfinite(it["quantidade"])
        assert math.isfinite(it["valor_unitario"])
    assert math.isfinite(out["total_extraido_rs"])
    assert out["total_declarado"] is None


def test_valor_unitario_string_ptbr_parseado(monkeypatch):
    _texto_extraido(monkeypatch)
    _llm_ok(monkeypatch, {"itens": [
        {"descricao": "a", "quantidade": 1, "valor_unitario": "1.234,56"},
        {"descricao": "b", "quantidade": 1, "valor_unitario": "R$ 850,00"},
    ], "total_declarado": None})
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["itens"][0]["valor_unitario"] == 1234.56
    assert out["itens"][1]["valor_unitario"] == 850.0


# ---------------------------------------------------------------------------
# Caminhos honestos → disponivel:false
# ---------------------------------------------------------------------------

def test_sem_cadeia_llm_indisponivel(monkeypatch):
    _texto_extraido(monkeypatch)
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: [])
    chamou = {"n": 0}
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda *a, **k: chamou.__setitem__("n", chamou["n"] + 1))
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["disponivel"] is False
    assert out["itens"] == []
    assert out["avisos"]
    assert chamou["n"] == 0  # nem tenta chamar sem cadeia
    assert out["metodo_extracao"] == "texto"


def test_llm_retornou_none_indisponivel(monkeypatch):
    _texto_extraido(monkeypatch)
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    monkeypatch.setattr(anexo_analise, "_chamar_llm",
                        lambda *a, **k: (None, ""))
    out = capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    assert out["disponivel"] is False
    assert out["engine"] == "sem_llm"
    assert out["avisos"]


def test_arquivo_ilegivel_indisponivel(monkeypatch):
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda c, m: (None, "pdf_sem_texto"))
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    chamou = {"n": 0}
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda *a, **k: chamou.__setitem__("n", chamou["n"] + 1))
    out = capex_extract.extrair_itens_capex(b"%PDF-x", "application/pdf",
                                            "scan.pdf")
    assert out["disponivel"] is False
    assert out["metodo_extracao"] == "pdf_sem_texto"
    assert out["avisos"]
    assert chamou["n"] == 0


# ---------------------------------------------------------------------------
# Caminho de visão: imagem → VL apenas no primário (apenas_primeiro=True)
# ---------------------------------------------------------------------------

def test_imagem_vai_para_modelo_de_visao(monkeypatch):
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda c, m: (None, "imagem"))
    calls = _llm_ok(monkeypatch, _payload())
    png = b"\x89PNG fake"
    out = capex_extract.extrair_itens_capex(png, "image/png", "foto.png")
    assert out["disponivel"] is True
    assert out["metodo_extracao"] == "imagem"
    assert calls["apenas_primeiro"] is True
    conteudo = calls["messages"][1]["content"]
    assert isinstance(conteudo, list)
    tipos = [p["type"] for p in conteudo]
    assert "image_url" in tipos
    url = next(p["image_url"]["url"] for p in conteudo
               if p["type"] == "image_url")
    assert url.startswith("data:image/png;base64,")
    assert url.endswith(base64.b64encode(png).decode("ascii"))


def test_imagem_llm_falhou_indisponivel(monkeypatch):
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda c, m: (None, "imagem"))
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    monkeypatch.setattr(anexo_analise, "_chamar_llm",
                        lambda *a, **k: (None, ""))
    out = capex_extract.extrair_itens_capex(b"img", "image/jpeg", "f.jpg")
    assert out["disponivel"] is False
    assert out["avisos"]


# ---------------------------------------------------------------------------
# Prompt de sistema: APENAS JSON + 9 categorias + ignorar sem preço
# ---------------------------------------------------------------------------

def test_prompt_sistema_contrato(monkeypatch):
    _texto_extraido(monkeypatch)
    calls = _llm_ok(monkeypatch, _payload())
    capex_extract.extrair_itens_capex(b"o", "text/plain", "o.txt")
    sysmsg = calls["messages"][0]["content"]
    assert "JSON" in sysmsg
    for cat in capex_extract.CATEGORIAS_CAPEX:
        assert cat in sysmsg
    assert "total_declarado" in sysmsg
    # instrui a ignorar itens sem preço legível
    assert "preço" in sysmsg or "preco" in sysmsg
    assert "legível" in sysmsg or "legivel" in sysmsg


def test_magnitude_absurda_descartada():
    """Hardening da revisão final: valores finitos mas absurdos (1e308)
    não passam — evitam overflow para inf no qtd×valor do motor."""
    itens, avisos = capex_extract._normalizar_itens(
        {"itens": [{"descricao": "Máquina", "quantidade": 1e200,
                    "valor_unitario": 1e308, "categoria_sugerida": "maquinas_equipamentos"},
                   {"descricao": "Freezer", "quantidade": 2,
                    "valor_unitario": 1e15, "categoria_sugerida": "maquinas_equipamentos"},
                   {"descricao": "Câmara fria", "quantidade": 1,
                    "valor_unitario": 50000, "categoria_sugerida": "maquinas_equipamentos"}]}
    )
    # 1e308 e 1e15 (>1e12) descartados; apenas o item legítimo sobrevive
    assert itens == [{"categoria": "maquinas_equipamentos",
                      "descricao": "Câmara fria", "quantidade": 1,
                      "valor_unitario": 50000}]


def test_num_finito_formatos_br_us():
    """M98: formatos numéricos de orçamento — o último separador é o decimal.
    Antes: '1,500.00' (US) virava 1.5 e '1.500' (milhar pt-BR) virava 1.5."""
    casos = {
        "1.500,00": 1500.0,      # pt-BR milhar+decimal
        "1,500.00": 1500.0,      # US milhar+decimal
        "1.500": 1500.0,         # milhar pt-BR puro
        "1,500": 1500.0,         # milhar US puro
        "1,50": 1.5,             # decimal pt-BR
        "1.5": 1.5,              # decimal US
        "12.345.678,90": 12345678.9,
        "1,234,567.89": 1234567.89,
        "R$ 4.200,75": 4200.75,
    }
    for raw, esperado in casos.items():
        assert capex_extract._num_finito(raw) == esperado, raw


def test_num_finito_milhar_ambiguo_grupo_de_3():
    """Grupos de exatamente 3 dígitos após o separador são tratados como
    milhar (uma furadeira de '1,500' não custa R$ 1,50); vírgula com 1-2
    dígitos segue decimal pt-BR."""
    assert capex_extract._num_finito("2,500") == 2500.0
    assert capex_extract._num_finito("2,50") == 2.5
    assert capex_extract._num_finito("2,5") == 2.5
    assert capex_extract._num_finito("2.500") == 2500.0
    assert capex_extract._num_finito("2.50") == 2.5
