"""Releitura ao vivo das fontes: comparação, fonte fora do ar e contrato quebrado."""

import json
import sys
from types import ModuleType

import httpx
import pytest

from scripts.fontes import atualizar, comum

LINHA = {"rotulo": "Embargos", "valor": 3, "unidade": "n"}


def fonte(**troca):
    return {"id": "teste", "nome": "T", "titulo": "T", "pagina": "https://exemplo.gov.br", "licenca": "x",
            "definicao": "x", "limite": "x", "vazio": "x", "situacao": "lida", "motivo": "", "base": "12/2026",
            "lido_em": "2026-12-27T00:00:00+00:00", "validade_dias": 30, "municipios": {"1721000": [LINHA]}} | troca


@pytest.fixture
def leitor(monkeypatch, tmp_path):
    monkeypatch.setattr(comum.fontes_oficiais, "PASTA", tmp_path)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    m = ModuleType("scripts.fontes.teste")
    monkeypatch.setitem(sys.modules, "scripts.fontes.teste", m)
    return m


def test_mostra_o_que_mudou(leitor, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "resumo.md"))
    comum.gravar(fonte())
    novo = fonte(municipios={"1721000": [LINHA | {"valor": 5}], "1702109": [LINHA]})
    leitor.main = lambda: comum.gravar(novo)
    assert atualizar.atualizar("teste") is True
    saida = capsys.readouterr().out
    assert "entraram: 1; que saíram: 0; com valor diferente: 1" in saida
    assert "| Embargos | 3 | 8 |" in saida
    assert "| Embargos | 3 | 8 |" in (tmp_path / "resumo.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("erro", [httpx.ConnectTimeout("x"), SystemExit("A ANA não respondeu.")])
def test_fonte_fora_do_ar_vira_aviso_e_o_arquivo_fica(leitor, tmp_path, capsys, erro):
    comum.gravar(fonte())
    antes = (tmp_path / "teste.json").read_text(encoding="utf-8")

    def cai():
        raise erro
    leitor.main = cai
    assert atualizar.atualizar("teste") is False
    assert "::warning" in capsys.readouterr().out
    assert (tmp_path / "teste.json").read_text(encoding="utf-8") == antes


def test_contrato_quebrado_e_erro_e_nao_troca_o_arquivo(leitor, tmp_path):
    comum.gravar(fonte())
    leitor.main = lambda: comum.gravar(fonte(municipios={"3550308": [LINHA]}))
    with pytest.raises(ValueError, match="fora do Tocantins"):
        atualizar.atualizar("teste")
    assert json.loads((tmp_path / "teste.json").read_text(encoding="utf-8"))["municipios"] == {"1721000": [LINHA]}


@pytest.mark.parametrize("ident", ["comum", "atualizar", "../x", "ibama; rm", ""])
def test_so_aceita_nome_de_fonte(ident):
    with pytest.raises(ValueError, match="desconhecida"):
        atualizar.atualizar(ident)
