"""Testes do endpoint POST /ai/capex-extract (M94): multipart + JSON base64,
limites 8 MB/envelope (413), envelope ruim (422), 501 honesto sem cadeia LLM
e 200 com itens vazios. Mesmo padrão de mocks de tests/test_capex_extract.py
(``ai_flows._llm_models`` + ``anexo_analise._chamar_llm/_extrair_texto``).
"""

import base64

import pytest
from fastapi.testclient import TestClient

from src import ai_flows, anexo_analise, capex_extract
from src.api import app


@pytest.fixture(autouse=True)
def _no_supabase_key(monkeypatch):
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


@pytest.fixture()
def client():
    return TestClient(app)


# ---- helpers ----------------------------------------------------------------

_LLM_CFG = [("https://llm.test/v1/chat", "key", "modelo-x")]


def _payload_orcamento(**kw):
    base = {"itens": [
        {"descricao": "Forno industrial", "quantidade": 2,
         "valor_unitario": 1500.0,
         "categoria_sugerida": "maquinas_equipamentos"},
        {"descricao": "Câmara fria 3m", "quantidade": 1,
         "valor_unitario": 12000.0,
         "categoria_sugerida": "instalacoes"},
    ], "total_declarado": 15000.0}
    base.update(kw)
    return base


def _extrator_ok(monkeypatch, payload=None):
    """Cadeia LLM configurada; extração de texto e chamada LLM mockadas."""
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    monkeypatch.setattr(
        anexo_analise, "_extrair_texto",
        lambda conteudo, mime: ("texto do orçamento", "texto"))
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda *a, **k: (payload or _payload_orcamento(),
                         "openrouter:modelo-x"))


def _sem_llm(monkeypatch):
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: [])
    monkeypatch.setattr(
        anexo_analise, "_extrair_texto",
        lambda conteudo, mime: ("texto", "texto"))


_ORCAMENTO_TXT = b"ORCAMENTO\nForno industrial 2x 1500,00\nTotal: 15000,00\n"


# ---- happy paths ------------------------------------------------------------

def test_capex_extract_multipart_ok(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post(
        "/ai/capex-extract",
        files={"file": ("orcamento.txt", _ORCAMENTO_TXT, "text/plain")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disponivel"] is True
    assert body["engine"] == "openrouter:modelo-x"
    assert body["itens"] == [
        {"categoria": "maquinas_equipamentos",
         "descricao": "Forno industrial",
         "quantidade": 2.0, "valor_unitario": 1500.0},
        {"categoria": "instalacoes",
         "descricao": "Câmara fria 3m",
         "quantidade": 1.0, "valor_unitario": 12000.0},
    ]
    assert body["total_extraido_rs"] == 15000.0
    assert body["total_declarado"] == 15000.0


def test_capex_extract_json_base64_ok(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post("/ai/capex-extract", json={
        "file_base64": base64.b64encode(_ORCAMENTO_TXT).decode(),
        "media_type": "text/plain",
        "nome_arquivo": "orcamento.txt",
    })
    assert res.status_code == 200
    body = res.json()
    assert body["disponivel"] is True
    assert len(body["itens"]) == 2


def test_capex_extract_200_itens_vazios_com_aviso(client, monkeypatch):
    """LLM respondeu, mas sem itens legíveis → 200 com itens [] + aviso
    honesto (nunca erro nem preço inventado)."""
    _extrator_ok(monkeypatch, payload={"itens": [], "total_declarado": None})
    res = client.post(
        "/ai/capex-extract",
        files={"file": ("orc.pdf", b"%PDF fake", "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["disponivel"] is True
    assert body["itens"] == []
    assert body["avisos"]


# ---- limites (413) -----------------------------------------------------------

def test_capex_extract_arquivo_grande_413(client, monkeypatch):
    _extrator_ok(monkeypatch)
    big = b"x" * (8 * 1024 * 1024 + 1)  # 8 MB + 1 → passa no envelope (<12 MB)
    res = client.post("/ai/capex-extract", json={
        "file_base64": base64.b64encode(big).decode(),
        "media_type": "application/pdf",
    })
    assert res.status_code == 413
    assert "8 MB" in res.json()["detail"]


def test_capex_extract_envelope_grande_413_antecipado(client, monkeypatch):
    """Content-Length > ~12 MB → 413 antes mesmo de ler o corpo."""
    _extrator_ok(monkeypatch)
    # 10 MB de arquivo → base64 ~13.3 MB > envelope de 12 MB
    big = b"x" * (10 * 1024 * 1024)
    res = client.post("/ai/capex-extract", json={
        "file_base64": base64.b64encode(big).decode(),
        "media_type": "application/pdf",
    })
    assert res.status_code == 413
    assert "8 MB" in res.json()["detail"]


# ---- envelope ruim (422) ------------------------------------------------------

def test_capex_extract_multipart_sem_file_422(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post(
        "/ai/capex-extract",
        files={"outro_campo": ("a.pdf", b"fake", "application/pdf")},
    )
    assert res.status_code == 422
    assert "'file'" in res.json()["detail"]


def test_capex_extract_base64_quebrado_422(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post("/ai/capex-extract", json={
        "file_base64": "!!!não-é-base64!!!",
        "media_type": "application/pdf",
    })
    assert res.status_code == 422


def test_capex_extract_sem_campo_422(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post("/ai/capex-extract", json={
        "media_type": "application/pdf",
    })
    assert res.status_code == 422
    assert "file_base64" in res.json()["detail"]


def test_capex_extract_arquivo_vazio_422(client, monkeypatch):
    _extrator_ok(monkeypatch)
    res = client.post(
        "/ai/capex-extract",
        files={"file": ("vazio.pdf", b"", "application/pdf")},
    )
    assert res.status_code == 422


# ---- 501 honesto --------------------------------------------------------------

def test_capex_extract_sem_llm_501(client, monkeypatch):
    _sem_llm(monkeypatch)
    res = client.post(
        "/ai/capex-extract",
        files={"file": ("orc.png", b"pngfake", "image/png")},
    )
    assert res.status_code == 501
    detail = res.json()["detail"]
    assert "manualmente" in detail
    assert "Motivo" in detail


def test_capex_extract_llm_falhou_501_com_motivo(client, monkeypatch):
    """Cadeia existe mas falhou → 501 citando o aviso do extrator."""
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    monkeypatch.setattr(
        anexo_analise, "_extrair_texto",
        lambda c, m: ("texto", "texto"))
    monkeypatch.setattr(anexo_analise, "_chamar_llm",
                        lambda *a, **k: (None, ""))
    res = client.post("/ai/capex-extract", json={
        "file_base64": base64.b64encode(b"orc").decode(),
        "media_type": "text/plain",
    })
    assert res.status_code == 501
    detail = res.json()["detail"]
    assert "manualmente" in detail
    assert "processar" in detail or "leitura" in detail


# ---- sanitização do nome do arquivo ------------------------------------------

def test_capex_extract_nome_arquivo_sanitizado(client, monkeypatch):
    """Path traversal/log injection no nome → só basename chega ao extrator."""
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    capturado = {}

    def spy(conteudo, mime, nome_arquivo):
        capturado["nome"] = nome_arquivo
        return {"itens": [], "avisos": [], "metodo_extracao": "texto",
                "engine": "spy", "total_extraido_rs": 0.0,
                "total_declarado": None, "disponivel": True}

    monkeypatch.setattr(capex_extract, "extrair_itens_capex", spy)
    longo = "N" * 200
    res = client.post("/ai/capex-extract", json={
        "file_base64": base64.b64encode(b"orc").decode(),
        "media_type": "text/plain",
        "nome_arquivo": f"../../etc/../../x\n{longo}.txt",
    })
    assert res.status_code == 200
    nome = capturado["nome"]
    assert "/" not in nome and "\\" not in nome
    assert "\n" not in nome
    assert ".." not in nome
    assert len(nome) <= 120


def test_json_nao_objeto_422(client):
    """IMPORTANT da review T2: body list/null/string → 422 (não 500)."""
    for corpo in ([1, 2], None, "x"):
        res = client.post("/ai/capex-extract", json=corpo)
        assert res.status_code == 422, (corpo, res.status_code)


def test_voice_extract_json_nao_objeto_422(client):
    """Mesmo guard aplicado ao endpoint irmão de áudio (paridade)."""
    for corpo in ([1, 2], "x"):
        res = client.post("/ai/voice-extract-audio", json=corpo)
        assert res.status_code == 422, (corpo, res.status_code)


def test_nome_arquivo_backslash_sanitizado(client, monkeypatch):
    """MINOR-3: vetor C:\\fakepath\\ realmente exercido."""
    capturado = {}
    monkeypatch.setattr("src.ai_flows._llm_models", lambda: [])
    import src.capex_extract as ce
    orig = ce.extrair_itens_capex

    def spy(conteudo, mime, nome):
        capturado["nome"] = nome
        return orig(conteudo, mime, nome)

    monkeypatch.setattr("src.capex_extract.extrair_itens_capex", spy)
    res = client.post(
        "/ai/capex-extract",
        json={"file_base64": "aGVsbG8=", "media_type": "text/plain",
              "nome_arquivo": "C:\\fakepath\\orcamento.pdf"},
    )
    assert res.status_code in (200, 501)
    assert capturado["nome"] == "orcamento.pdf"
