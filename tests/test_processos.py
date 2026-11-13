"""Testes do módulo de gestão de processos de atendimento (sem rede)."""

import io
import zipfile

import pytest

from src import processos


class FakeClient:
    """Emula o SupabaseRest com tabelas em memória."""

    def __init__(self):
        self.tables = {"projects": [], "processos": [],
                       "processo_movimentacoes": [], "processo_anexos": []}
        self._seq = 0

    def _eq(self, val):
        assert str(val).startswith("eq.")
        return str(val)[3:]

    def select(self, table, params=None):
        rows = self.tables.get(table, [])
        params = params or {}
        out = [r for r in rows
               if all(str(r.get(k)) == self._eq(v) for k, v in params.items()
                      if str(v).startswith("eq."))]
        order = params.get("order")
        if order and "." in order:
            col, direction = order.split(".")
            out = sorted(out, key=lambda r: r.get(col) or "",
                         reverse=(direction == "desc"))
        return out

    def insert(self, table, row):
        self._seq += 1
        row = dict(row, id=f"{table[:4]}-{self._seq:03d}",
                   created_at=f"2026-01-01T00:{self._seq:02d}:00Z")
        self.tables.setdefault(table, []).append(row)
        return [row]

    def update(self, table, params=None, patch=None):
        for r in self.tables.get(table, []):
            if all(str(r.get(k)) == self._eq(v) for k, v in (params or {}).items()):
                r.update(patch or {})
        return self.select(table, params)

    def delete(self, table, params=None):
        self.tables[table] = [r for r in self.tables.get(table, [])
                              if not all(str(r.get(k)) == self._eq(v)
                                         for k, v in (params or {}).items())]
        return []


@pytest.fixture
def client():
    c = FakeClient()
    c.insert("projects", {"id": "proj-1", "mvps_inputs": {}, "calculated_kpis": {}})
    c.tables["projects"][0]["id"] = "proj-1"
    return c


def test_criar_processo_projeto_inexistente(client):
    with pytest.raises(ValueError, match="não encontrado"):
        processos.criar_processo(client, "proj-999")


def test_criar_processo_ok_registra_movimentacao(client):
    proc = processos.criar_processo(client, "proj-1", linha_fomento="FNO/BASA",
                                    responsavel="Ana")
    assert proc["status"] == "recebido"
    assert proc["numero"].startswith("DTO-")
    movs = client.select("processo_movimentacoes")
    assert len(movs) == 1
    assert movs[0]["tipo"] == "criacao"
    assert movs[0]["para_status"] == "recebido"


def test_transicao_valida_grava_historico(client):
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.mudar_status(client, proc["id"], "em_analise", autor="Ana")
    assert upd["status"] == "em_analise"
    upd2 = processos.mudar_status(client, proc["id"], "aguardando_documentos")
    assert upd2["status"] == "aguardando_documentos"
    movs = client.select("processo_movimentacoes",
                         {"processo_id": f"eq.{proc['id']}"})
    assert len(movs) == 3  # criacao + 2 transicoes
    tipos = [m["tipo"] for m in movs]
    assert tipos.count("status") == 2


def test_transicao_invalida_rejeitada(client):
    proc = processos.criar_processo(client, "proj-1")
    with pytest.raises(ValueError, match="não permitida"):
        processos.mudar_status(client, proc["id"], "despachado")
    with pytest.raises(ValueError, match="inválido"):
        processos.mudar_status(client, proc["id"], "foo")


def test_fluxo_completo_ate_despacho(client):
    proc = processos.criar_processo(client, "proj-1")
    pid = proc["id"]
    processos.mudar_status(client, pid, "em_analise")
    processos.mudar_status(client, pid, "em_montagem")
    processos.mudar_status(client, pid, "pronto_despacho")
    # despacho antes de pronto_despacho falharia; agora deve passar
    desp = processos.despachar(client, pid, "BASA — Ag. Araguaína", "portal",
                               protocolo="FNO-2026-12345", autor="Ana")
    assert desp["status"] == "despachado"
    assert desp["despacho_protocolo"] == "FNO-2026-12345"
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{pid}"})
    tipos = [m["tipo"] for m in movs]
    assert "despacho" in tipos


def test_despacho_prematuro_bloqueado(client):
    proc = processos.criar_processo(client, "proj-1")
    with pytest.raises(ValueError, match="pronto_despacho"):
        processos.despachar(client, proc["id"], "BASA", "portal")


def test_registrar_nota(client):
    proc = processos.criar_processo(client, "proj-1")
    processos.registrar_nota(client, proc["id"], "Cliente levará CND na sexta.", autor="Ana")
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "nota"
    assert "CND" in movs[-1]["descricao"]


def test_upload_anexo_e_zip(client, monkeypatch):
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass

        content = b"pdf-fake"

    captured = {}

    def fake_post(url, headers=None, content=None, timeout=None):
        captured["url"] = url
        captured["content"] = content
        return FakeResp()

    def fake_get(url, timeout=None, headers=None):
        r = FakeResp()
        r.content = b"conteudo-do-anexo"
        return r

    monkeypatch.setattr(processos.httpx, "post", fake_post)
    monkeypatch.setattr(processos.httpx, "get", fake_get)

    anexo = processos.upload_anexo(client, proc["id"], "cnd_federal.pdf",
                                   b"pdf-fake", "application/pdf",
                                   doc_id="cnd_federal", uploaded_by="Ana")
    assert anexo["nome_arquivo"] == "cnd_federal.pdf"
    assert proc["id"] in anexo["storage_path"]
    assert captured["url"].startswith(
        "https://lgtphbbpgqnzduhtyate.supabase.co/storage/v1/object/processos-anexos/")
    # movimentacao de anexo registrada
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "anexo"
    # download devolve o conteúdo do storage
    blob = processos.download_anexo(anexo)
    assert blob == b"conteudo-do-anexo"
    # zip contém manifesto + anexo + gerados
    z = processos.gerar_zip_despacho(client, proc["id"],
                                   {"projeto_definitivo.pdf": b"%PDF-fake"})
    names = zipfile.ZipFile(io.BytesIO(z)).namelist()
    assert "MANIFESTO.txt" in names
    assert "anexos/cnd_federal/cnd_federal.pdf" in names
    assert "gerados/projeto_definitivo.pdf" in names


def test_detalhar_processo(client):
    proc = processos.criar_processo(client, "proj-1")
    det = processos.detalhar_processo(client, proc["id"])
    assert det["projeto"]["id"] == "proj-1"
    assert det["proximos_status"] == ["em_analise", "arquivado"]
    assert processos.detalhar_processo(client, "inexistente") is None


def test_atualizar_processo_registra_diff(client):
    proc = processos.criar_processo(client, "proj-1")
    upd = processos.atualizar_processo(
        client, proc["id"],
        {"responsavel": "Bruno", "orgao_destino": "SUDECO",
         "campo_nao_permitido": "x"},
        autor="Ana")
    assert upd["responsavel"] == "Bruno"
    assert upd["orgao_destino"] == "SUDECO"
    assert "campo_nao_permitido" not in upd
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert movs[-1]["tipo"] == "sistema"
    assert "responsavel" in movs[-1]["descricao"]
    with pytest.raises(ValueError, match="editável"):
        processos.atualizar_processo(client, proc["id"], {"status": "x"})


def test_remover_anexo_preserva_rastro(client, monkeypatch):
    proc = processos.criar_processo(client, "proj-1")

    class FakeResp:
        def raise_for_status(self):
            pass
        content = b"x"

    monkeypatch.setattr(processos.httpx, "post", lambda *a, **k: FakeResp())
    monkeypatch.setattr(processos.httpx, "get", lambda *a, **k: FakeResp())
    deletado = {}
    monkeypatch.setattr(processos.httpx, "delete",
                        lambda url, **k: deletado.setdefault("url", url) or FakeResp())
    anexo = processos.upload_anexo(client, proc["id"], "rg.pdf", b"x", doc_id="rg")
    processos.remover_anexo(client, proc["id"], anexo["id"], "documento vencido", "Sup")
    assert "url" in deletado and anexo["storage_path"] in deletado["url"]
    assert client.select("processo_anexos", {"processo_id": f"eq.{proc['id']}"}) == []
    movs = client.select("processo_movimentacoes", {"processo_id": f"eq.{proc['id']}"})
    assert "removido" in movs[-1]["descricao"]
    assert "documento vencido" in movs[-1]["descricao"]
    with pytest.raises(ValueError, match="não encontrado"):
        processos.remover_anexo(client, proc["id"], "inexistente", "m")
