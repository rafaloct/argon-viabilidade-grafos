"""Testes do OCR local (tesseract) — fallback M100 da cadeia OpenRouter.

Sem rede e sem binário real: subprocess/shutil.which são monkeypatched;
a rasterização de PDF usa o pypdfium2 real sobre um PDF gerado com fpdf2.
"""

import io
import subprocess

import pytest

from src import ai_flows, anexo_analise, capex_extract, checklist_documental, ocr_local, processos


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

class _Proc:
    def __init__(self, returncode=0, stdout=b"", stderr=b""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def _tesseract_presente(monkeypatch):
    monkeypatch.setattr(ocr_local.shutil, "which", lambda cmd: "/usr/bin/tesseract")


def _tesseract_ausente(monkeypatch):
    monkeypatch.setattr(ocr_local.shutil, "which", lambda cmd: None)


def _pdf_uma_pagina() -> bytes:
    from fpdf import FPDF
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", size=12)
    pdf.cell(text="orcamento de maquinas")
    return bytes(pdf.output())


# ---------------------------------------------------------------------------
# ocr_local.ocr_imagem
# ---------------------------------------------------------------------------

def test_ocr_imagem_sem_tesseract_retorna_none(monkeypatch):
    _tesseract_ausente(monkeypatch)
    assert ocr_local.ocr_imagem(b"fake-png") is None


def test_ocr_imagem_sucesso_retorna_texto(monkeypatch):
    _tesseract_presente(monkeypatch)
    chamadas = []

    def fake_run(args, **kw):
        chamadas.append(args)
        return _Proc(0, b"  texto lido do documento  \n")

    monkeypatch.setattr(ocr_local.subprocess, "run", fake_run)
    assert ocr_local.ocr_imagem(b"fake-png") == "texto lido do documento"
    assert chamadas[0][:3] == ["tesseract", "stdin", "stdout"]
    assert "-l" in chamadas[0] and "por" in chamadas[0]


def test_ocr_imagem_fallback_de_idioma(monkeypatch):
    """por falha (traineddata ausente) → tenta eng → sucesso."""
    _tesseract_presente(monkeypatch)
    langs = []

    def fake_run(args, **kw):
        lang = args[args.index("-l") + 1] if "-l" in args else None
        langs.append(lang)
        if lang == "por":
            return _Proc(1, b"", b"Error opening data file por.traineddata")
        return _Proc(0, b"texto em eng")

    monkeypatch.setattr(ocr_local.subprocess, "run", fake_run)
    monkeypatch.delenv("OCR_TESSERACT_LANG", raising=False)
    assert ocr_local.ocr_imagem(b"fake-png") == "texto em eng"
    assert langs == ["por", "eng"]


def test_ocr_imagem_rc0_vazio_nao_retenta(monkeypatch):
    """rc=0 com saída vazia = imagem sem texto; outra língua daria o mesmo."""
    _tesseract_presente(monkeypatch)
    chamadas = []
    monkeypatch.setattr(
        ocr_local.subprocess, "run",
        lambda args, **kw: (chamadas.append(args), _Proc(0, b"  "))[1])
    assert ocr_local.ocr_imagem(b"fake-png") is None
    assert len(chamadas) == 1


def test_ocr_imagem_falha_total_retorna_none(monkeypatch):
    _tesseract_presente(monkeypatch)
    monkeypatch.setattr(
        ocr_local.subprocess, "run",
        lambda args, **kw: _Proc(1, b"", b"erro qualquer"))
    assert ocr_local.ocr_imagem(b"fake-png") is None


def test_ocr_imagem_timeout_nao_levanta(monkeypatch):
    _tesseract_presente(monkeypatch)

    def boom(args, **kw):
        raise subprocess.TimeoutExpired(args[0], 60)

    monkeypatch.setattr(ocr_local.subprocess, "run", boom)
    assert ocr_local.ocr_imagem(b"fake-png") is None


def test_ocr_disponivel_respeita_env(monkeypatch):
    monkeypatch.setenv("TESSERACT_CMD", "/opt/ocr/tess")
    vistos = []
    monkeypatch.setattr(
        ocr_local.shutil, "which", lambda cmd: vistos.append(cmd) or "/x")
    assert ocr_local.ocr_disponivel() is True
    assert vistos == ["/opt/ocr/tess"]


# ---------------------------------------------------------------------------
# ocr_local.ocr_pdf
# ---------------------------------------------------------------------------

def test_ocr_pdf_sem_tesseract_retorna_none(monkeypatch):
    _tesseract_ausente(monkeypatch)
    assert ocr_local.ocr_pdf(b"%PDF-fake") is None


def test_ocr_pdf_invalido_retorna_none(monkeypatch):
    _tesseract_presente(monkeypatch)
    monkeypatch.setattr(ocr_local, "ocr_imagem", lambda c: "x")
    assert ocr_local.ocr_pdf(b"nao-e-um-pdf") is None


def test_ocr_pdf_real_concatena_paginas(monkeypatch):
    """PDF real (fpdf2) rasterizado pelo pdfium → ocr_imagem por página."""
    _tesseract_presente(monkeypatch)
    paginas = []
    monkeypatch.setattr(
        ocr_local, "ocr_imagem",
        lambda c: (paginas.append(len(c)), f"texto-p{len(paginas)}")[1])
    texto = ocr_local.ocr_pdf(_pdf_uma_pagina())
    assert texto == "texto-p1"
    assert len(paginas) == 1 and paginas[0] > 100  # PNG real rasterizado


def test_ocr_pdf_sem_texto_em_pagina_alguma_retorna_none(monkeypatch):
    _tesseract_presente(monkeypatch)
    monkeypatch.setattr(ocr_local, "ocr_imagem", lambda c: None)
    assert ocr_local.ocr_pdf(_pdf_uma_pagina()) is None


# ---------------------------------------------------------------------------
# AUD-MET-23 — truncamento sinalizado (nunca documento "completo" cortado)
# ---------------------------------------------------------------------------

def test_ocr_imagem_truncada_marca_ocr_result(monkeypatch):
    _tesseract_presente(monkeypatch)
    monkeypatch.setattr(
        ocr_local.subprocess, "run",
        lambda args, **kw: _Proc(0, ("CNDT válida " * 3000).encode()))
    res = ocr_local.ocr_imagem(b"img")
    assert isinstance(res, ocr_local.OcrResult)
    assert res.truncado is True
    assert res.paginas_lidas == 1 and res.paginas_total == 1
    assert "truncad" in res.lower()
    assert res.as_tuple()[1] is True


def test_ocr_pdf_multipagina_sinaliza_paginas(monkeypatch):
    """PDF de 7 páginas com cap de 5 → truncado + cobertura 5/7."""
    _tesseract_presente(monkeypatch)

    def _pdf_n_paginas(n):
        from fpdf import FPDF
        pdf = FPDF()
        for _ in range(n):
            pdf.add_page()
            pdf.set_font("helvetica", size=12)
            pdf.cell(text="certidao")
        return bytes(pdf.output())

    monkeypatch.setattr(ocr_local, "ocr_imagem", lambda c: "txt-pag")
    res = ocr_local.ocr_pdf(_pdf_n_paginas(7))
    assert isinstance(res, ocr_local.OcrResult)
    assert res.truncado is True
    assert (res.paginas_lidas, res.paginas_total) == (5, 7)
    assert "truncad" in res.lower()
    assert ocr_local.aviso_leitura_parcial(res) == (
        "leitura parcial do documento (5/7 páginas)")


def test_aviso_leitura_parcial_str_comum_retorna_none():
    """Mocks/legado que devolvem str pura não carregam flag — sem erro."""
    assert ocr_local.aviso_leitura_parcial("texto qualquer") is None
    assert ocr_local.aviso_leitura_parcial(None) is None
    res = ocr_local.OcrResult("ok", truncado=False)
    assert ocr_local.aviso_leitura_parcial(res) is None


def test_anexo_pdf_ocr_parcial_vira_inconsistencia(monkeypatch):
    client = _fixture_anexo(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(
        ocr_local, "ocr_pdf",
        lambda c: ocr_local.OcrResult(
            "CERTIDAO DE IMOVEL", truncado=True,
            paginas_lidas=5, paginas_total=12))
    monkeypatch.setattr(
        anexo_analise, "_classificar_texto",
        lambda t, d, n: ({"doc_id_sugerido": "cnd_federal",
                          "tipo_documento": "Certidão", "confianca": 0.95,
                          "campos": {}, "inconsistencias": []},
                         "openrouter:texto"))
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "pdf_ocr"
    assert out["leitura_parcial"] is True
    assert any("leitura parcial" in i for i in out["inconsistencias"])
    assert "vinculo_automatico" not in out  # parcial bloqueia auto-vínculo


def test_capex_pdf_ocr_parcial_avisa(monkeypatch):
    _capex_llm(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(
        ocr_local, "ocr_pdf",
        lambda c: ocr_local.OcrResult(
            "Compressor 4200", truncado=True,
            paginas_lidas=5, paginas_total=9))
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda m, json_mode=True, apenas_primeiro=False: (
            {"itens": [{"descricao": "Compressor", "quantidade": 1,
                        "valor_unitario": 4200,
                        "categoria_sugerida": "maquinas_equipamentos"}],
             "total_declarado": 4200}, "openrouter:texto"))
    out = capex_extract.extrair_itens_capex(b"pdf", "application/pdf", "o.pdf")
    assert out["disponivel"] is True
    assert out["leitura_parcial"] is True
    assert any("leitura parcial" in a for a in out["avisos"])


# ---------------------------------------------------------------------------
# Integração — anexo_analise.analisar_anexo
# ---------------------------------------------------------------------------

class _FakeClient:
    """Mínimo para analisar_anexo: select/update/insert por tabela."""

    def __init__(self, anexo, projeto):
        self.tables = {
            "processo_anexos": [anexo],
            "processos": [{"id": "proc-1", "project_id": "proj-1"}],
            "projects": [projeto],
            "processo_movimentacoes": [],
        }

    def select(self, table, params=None):
        rows = self.tables.get(table, [])
        for k, v in (params or {}).items():
            if str(v).startswith("eq."):
                rows = [r for r in rows if str(r.get(k)) == str(v)[3:]]
        return rows

    def update(self, table, params=None, patch=None):
        for r in self.tables.get(table, []):
            if all(str(r.get(k)) == str(v)[3:]
                   for k, v in (params or {}).items()):
                r.update(patch or {})
        return self.tables.get(table, [])

    def insert(self, table, row):
        row = dict(row, id=f"m-{len(self.tables.get(table, []))}")
        self.tables.setdefault(table, []).append(row)
        return [row]


def _fixture_anexo(monkeypatch, metodo, texto=None):
    """Monta processo/anexo/projeto fake e devolve (client, anexo_id)."""
    monkeypatch.setattr(
        checklist_documental, "aplicar_checklist",
        lambda inputs, enq: {"checklist": [{"documentos": [{
            "doc_id": "cnd_federal", "doc": "CND Federal",
            "orgao_emissor": "RFB", "bloqueia_protocolo": True}]}]})
    anexo = {"id": "anx-1", "processo_id": "proc-1",
             "nome_arquivo": "doc.png", "mime": "image/png",
             "doc_id": None}
    projeto = {"id": "proj-1", "mvps_inputs": {}, "calculated_kpis": {}}
    client = _FakeClient(anexo, projeto)
    monkeypatch.setattr(processos, "download_anexo",
                        lambda a, token=None: b"bytes-do-arquivo")
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda c, m: (texto, metodo))
    monkeypatch.setattr(ai_flows, "_llm_models",
                        lambda: [("u", "k", "modelo")])
    return client


def test_anexo_imagem_vl_ok_nao_usa_ocr(monkeypatch):
    client = _fixture_anexo(monkeypatch, "imagem")
    monkeypatch.setattr(
        anexo_analise, "_classificar_imagem",
        lambda c, m, d, n: ({"doc_id_sugerido": "cnd_federal",
                            "tipo_documento": "CND", "confianca": 0.9,
                            "campos": {}, "inconsistencias": []},
                           "openrouter:vl"))
    espia = {"chamou": False}
    monkeypatch.setattr(ocr_local, "ocr_imagem",
                        lambda c: espia.update(chamou=True) or "x")
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "imagem"
    assert out["engine"] == "openrouter:vl"
    assert espia["chamou"] is False


def test_anexo_imagem_vl_falha_cai_no_ocr(monkeypatch):
    client = _fixture_anexo(monkeypatch, "imagem")
    monkeypatch.setattr(anexo_analise, "_classificar_imagem",
                        lambda c, m, d, n: (None, ""))
    monkeypatch.setattr(ocr_local, "ocr_imagem",
                        lambda c: "CERTIDAO NEGATIVA CNPJ 12345")
    visto = {}

    def fake_texto(texto, docs, nome):
        visto["texto"] = texto
        return ({"doc_id_sugerido": "cnd_federal", "tipo_documento": "CND",
                 "confianca": 0.8, "campos": {}, "inconsistencias": []},
                "openrouter:texto")

    monkeypatch.setattr(anexo_analise, "_classificar_texto", fake_texto)
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "imagem_ocr"
    assert out["engine"] == "openrouter:texto"
    assert visto["texto"] == "CERTIDAO NEGATIVA CNPJ 12345"


def test_anexo_imagem_vl_e_ocr_falham_preserva_anterior(monkeypatch):
    client = _fixture_anexo(monkeypatch, "imagem")
    monkeypatch.setattr(anexo_analise, "_classificar_imagem",
                        lambda c, m, d, n: (None, ""))
    monkeypatch.setattr(ocr_local, "ocr_imagem", lambda c: None)
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "imagem"
    assert out["engine"] == "sem_llm"


def test_anexo_imagem_ocr_ok_mas_llm_texto_falha_inconsistencia(monkeypatch):
    client = _fixture_anexo(monkeypatch, "imagem")
    monkeypatch.setattr(anexo_analise, "_classificar_imagem",
                        lambda c, m, d, n: (None, ""))
    monkeypatch.setattr(ocr_local, "ocr_imagem", lambda c: "texto ocr")
    monkeypatch.setattr(anexo_analise, "_classificar_texto",
                        lambda t, d, n: (None, ""))
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "imagem_ocr"
    assert any("OCR local" in i for i in out["inconsistencias"])


def test_anexo_pdf_sem_texto_ocr_resgata(monkeypatch):
    client = _fixture_anexo(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(ocr_local, "ocr_pdf",
                        lambda c: "CERTIDAO DE IMÓVEL RURAL")
    monkeypatch.setattr(
        anexo_analise, "_classificar_texto",
        lambda t, d, n: ({"doc_id_sugerido": "cnd_federal",
                          "tipo_documento": "Certidão", "confianca": 0.75,
                          "campos": {}, "inconsistencias": []},
                         "openrouter:texto"))
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "pdf_ocr"
    assert out["confianca"] == 0.75


def test_anexo_pdf_sem_texto_ocr_falha_avisa_ilegivel(monkeypatch):
    client = _fixture_anexo(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(ocr_local, "ocr_pdf", lambda c: None)
    out = anexo_analise.analisar_anexo(client, "proc-1", "anx-1")
    assert out["metodo_extracao"] == "pdf_sem_texto"
    assert any("não legível" in i for i in out["inconsistencias"])


# ---------------------------------------------------------------------------
# Integração — capex_extract.extrair_itens_capex
# ---------------------------------------------------------------------------

_LLM_CFG = [("https://openrouter", "key", "modelo")]


def _capex_llm(monkeypatch, metodo, texto=None):
    monkeypatch.setattr(ai_flows, "_llm_models", lambda: list(_LLM_CFG))
    monkeypatch.setattr(anexo_analise, "_extrair_texto",
                        lambda c, m: (texto, metodo))


def test_capex_imagem_vl_falha_ocr_resgata_itens(monkeypatch):
    _capex_llm(monkeypatch, "imagem")
    monkeypatch.setattr(ocr_local, "ocr_imagem",
                        lambda c: "Furadeira 2x1500 Total 3000")
    calls = []

    def fake_llm(messages, json_mode=True, apenas_primeiro=False):
        calls.append(apenas_primeiro)
        if apenas_primeiro:  # caminho VL falha
            return None, ""
        return ({"itens": [{"descricao": "Furadeira", "quantidade": 2,
                            "valor_unitario": 1500,
                            "categoria_sugerida": "maquinas_equipamentos"}],
                 "total_declarado": 3000}, "openrouter:texto")

    monkeypatch.setattr(anexo_analise, "_chamar_llm", fake_llm)
    out = capex_extract.extrair_itens_capex(b"img", "image/png", "orc.png")
    assert out["disponivel"] is True
    assert out["metodo_extracao"] == "imagem_ocr"
    assert out["total_extraido_rs"] == 3000.0
    assert calls == [True, False]


def test_capex_pdf_escaneado_ocr_resgata_itens(monkeypatch):
    _capex_llm(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(ocr_local, "ocr_pdf", lambda c: "Compressor 4200")
    monkeypatch.setattr(
        anexo_analise, "_chamar_llm",
        lambda m, json_mode=True, apenas_primeiro=False: (
            {"itens": [{"descricao": "Compressor", "quantidade": 1,
                        "valor_unitario": 4200,
                        "categoria_sugerida": "maquinas_equipamentos"}],
             "total_declarado": 4200}, "openrouter:texto"))
    out = capex_extract.extrair_itens_capex(b"pdf", "application/pdf", "o.pdf")
    assert out["disponivel"] is True
    assert out["metodo_extracao"] == "pdf_ocr"


def test_capex_pdf_escaneado_sem_ocr_preserva_ilegivel(monkeypatch):
    _capex_llm(monkeypatch, "pdf_sem_texto")
    monkeypatch.setattr(ocr_local, "ocr_pdf", lambda c: None)
    out = capex_extract.extrair_itens_capex(b"pdf", "application/pdf", "o.pdf")
    assert out["disponivel"] is False
    assert out["metodo_extracao"] == "pdf_sem_texto"
    assert any("Não consegui ler" in a for a in out["avisos"])
