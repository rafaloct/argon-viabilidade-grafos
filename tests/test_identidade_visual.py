"""Identidade visual da tela da equipe: tokens, contraste, volta e semântica."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api import app

HTML = (Path(__file__).resolve().parents[1] / "src" / "static_index.html").read_text(encoding="utf-8")
CSS = HTML.split("<style>", 1)[1].split("</style>", 1)[0]


def _token(nome: str) -> str:
    valor = re.search(rf"--{nome}: ?([^;]+);", CSS).group(1).strip()
    alias = re.fullmatch(r"var\(--([\w-]+)\)", valor)
    return _token(alias.group(1)) if alias else valor


def _luz(cor: str) -> float:
    canais = [int(cor.lstrip("#")[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contraste(a: str, b: str) -> float:
    x, y = sorted((_luz(a), _luz(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


@pytest.mark.parametrize("fundo", ["card-bg", "areia", "bg-territorial"])
@pytest.mark.parametrize(
    "texto",
    ["text", "text-soft", "text-muted", "primary", "accent", "ocre", "warning", "danger", "purple"],
)
def test_texto_tem_contraste_aa(texto, fundo):
    assert _contraste(_token(texto), _token(fundo)) >= 4.5


@pytest.mark.parametrize("fundo", ["card-bg", "areia"])
def test_contorno_e_foco_tem_tres_para_um(fundo):
    assert _contraste(_token("border-strong"), _token(fundo)) >= 3
    assert _contraste(_token("ocre-deep"), _token(fundo)) >= 3


def test_sem_selo_menta_nem_verde_claro_de_fundo():
    assert "#CFE5D3" not in HTML
    assert not re.search(r"background: ?rgba\(46, ?111, ?64", HTML)


def test_faixa_e_so_linha_reta():
    """Nada de zigue-zague ou trama: a referência ao capim é abstrata."""
    assert "--motif-" not in HTML
    fibras = re.search(r"--fibras: ?([^;]+);", CSS).group(1)
    assert fibras.startswith("linear-gradient(180deg")
    assert "url(" not in fibras


def test_volta_tem_um_so_desenho_e_rotulo():
    botoes = re.findall(r"<button([^>]*)>([^<]*[Vv]oltar[^<]*)</button>", HTML)
    assert len(botoes) >= 7
    for atributos, rotulo in botoes:
        assert "btn-voltar" in atributos, rotulo
        assert rotulo.startswith("Voltar para "), rotulo
    assert "← Volt" not in HTML


def test_etapas_clicaveis_tem_papel_e_teclado():
    funcao = HTML.split("function completarAcessibilidade()", 1)[1].split("\n    }\n", 1)[0]
    for trecho in ("'role', 'button'", "tabIndex = 0", "'Enter'", "htmlFor"):
        assert trecho in funcao
    assert "addEventListener('DOMContentLoaded', completarAcessibilidade)" in HTML


def test_cantos_saem_dos_tokens():
    soltos = [
        v
        for v in re.findall(r"border-radius: ?([^;\"']+)", HTML)
        if not v.startswith("var(--radius") and v not in ("0", "50%") and not re.fullmatch(r"[24]px [24]px 0 0", v)
    ]
    assert soltos == []


# ---------- Autores de emenda: foto, marcador e painel ----------

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "apps" / "desenvolve_to_flutter"


def _fotos_da_equipe():
    bloco = HTML.split("const FOTOS_CAMARA = {", 1)[1].split("};", 1)[0]
    return {(nome, int(i)) for nome, i in re.findall(r"\['([^']+)', (\d+)\]", bloco)}


def test_equipe_usa_as_mesmas_14_fotos_registradas_no_app():
    dart = (APP / "lib" / "analises" / "parlamentares.dart").read_text(encoding="utf-8")
    registro = {(nome, int(i)) for nome, i in re.findall(r"FotoOficial\(\s*'([^']+)',\s*(\d+),", dart)}
    assert len(registro) == 14
    assert _fotos_da_equipe() == registro


def test_rota_da_foto_serve_so_o_arquivo_guardado(monkeypatch, tmp_path):
    cliente = TestClient(app)
    monkeypatch.setenv("FLUTTER_WEB_DIR", str(tmp_path))
    for _, i in _fotos_da_equipe():
        r = cliente.get(f"/static/parlamentares/{i}.jpg")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/jpeg"
        assert r.content == (APP / "assets" / "parlamentares" / f"{i}.jpg").read_bytes()
    assert cliente.get("/static/parlamentares/1.jpg").status_code == 404
    assert cliente.get("/static/parlamentares/..%2f..%2fpubspec.jpg").status_code in (404, 422)


def test_foto_sem_link_externo_com_reserva_e_carga_preguicosa():
    avatar = HTML.split("function _avatarHTML", 1)[1].split("\n    }\n", 1)[0]
    for trecho in ('src="/static/parlamentares/', 'loading="lazy"', "onerror=", "_iniciais("):
        assert trecho in avatar
    assert "camara.leg.br/internet" not in HTML


def test_foto_no_cartao_e_no_painel_e_so_numero_no_mapa():
    for funcao in ("_oppCardHTML", "openAutorDrill", "renderTabelaAutores"):
        corpo = HTML.split(f"function {funcao}(", 1)[1].split("\n    }\n", 1)[0]
        assert "_avatarHTML(" in corpo or "_autoriaHTML(" in corpo, funcao
    ficha = HTML.split("async function openMunicipalityOpportunities(", 1)[1].split("\n    }\n", 1)[0]
    assert "_oppCardHTML(" in ficha
    # No território, rosto sugere presença física: o marcador é o número de emendas.
    for funcao in ("_porMarca", "desenharMarcas"):
        corpo = HTML.split(f"function {funcao}(", 1)[1].split("\n    }\n", 1)[0]
        assert "avatar" not in corpo.lower() and "_iniciais" not in corpo, funcao
    assert "Foto oficial ou iniciais" not in HTML


def _node(codigo: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node não disponível")
    return subprocess.run([node, "-e", codigo], capture_output=True, text=True, check=True).stdout


def test_grupo_de_marcadores_nao_perde_ninguem():
    corpo = HTML.split("    function agruparMarcas(", 1)[1].split("\n    }\n", 1)[0]
    saida = _node(
        "function agruparMarcas(" + corpo + "}\n"
        "const p = Array.from({length: 139}, (_, i) => ({x: i * 7, y: 0, itens: [i]}));"
        "const g = agruparMarcas(p, 48);"
        "const x = g.map(a => a.x);"
        "console.log(JSON.stringify([g.reduce((t, a) => t + a.itens.length, 0),"
        " x.every((a, i) => x.every((b, j) => i === j || Math.abs(a - b) >= 48))]))"
    )
    assert json.loads(saida) == [139, True]


def test_mapa_explica_marcador_e_presenca():
    assert "não a presença física da pessoa" in HTML
    assert 'id="mapMarcasToggle"' in HTML
    assert "autoresTabela" in HTML


def test_municipios_em_tabela_ordenavel():
    corpo = HTML.split("function renderTabelaMunicipios()", 1)[1].split("\n    }\n", 1)[0]
    assert "<table" in corpo and "<caption>" in corpo and 'scope="row"' in corpo
    assert "aria-sort=" in HTML


def test_nada_de_reticencias_no_css():
    assert "text-overflow: ellipsis" not in CSS
    assert "-webkit-line-clamp" not in CSS


def test_impressao_tem_regras_proprias():
    impressao = CSS.split("@media print", 1)[1]
    for trecho in ("@page", "break-inside: avoid", "table-header-group", "background: transparent !important"):
        assert trecho in impressao
    assert "addEventListener('beforeprint'" in HTML


def test_liberacao_nao_mostra_marcacao_como_texto():
    # docRow escapa o título: marcação ali apareceria escrita na tela
    assert "docRow('gerado', '<strong>" not in HTML
    assert ".doc-row > :last-child { flex: 1; min-width: 0; overflow-wrap: anywhere; }" in CSS


def test_painel_fica_acima_do_fundo_escurecido():
    fundo = int(re.search(r"\.dto-sheet-backdrop\.open \{[^}]*z-index: (\d+)", CSS).group(1))
    # Regra comum, fora de @media: vale para a folha do celular também
    painel = int(re.search(r"\n    #munDetailDrawer \{ z-index: (\d+); overflow-y: auto", CSS).group(1))
    assert painel > fundo


def test_letra_sai_da_escala_com_piso_de_12px():
    assert re.findall(r"font-size: ?[\d.]+rem", HTML) == []
    escala = re.findall(r"--text-(?:xs|sm|base|md|lg|xl|2xl): ([\d.]+)rem", CSS)
    assert len(escala) == 7 and min(map(float, escala)) * 16 >= 12


def test_selo_da_planilha_usa_cor_medida():
    assert "#7d5a99" not in HTML


def test_tabela_larga_vira_bloco_no_celular_e_continua_tabela_para_leitor():
    assert "content: attr(data-rot)" in CSS
    for papel in ("'table'", "'rowgroup'", "'row'", "'columnheader'"):
        assert f"setAttribute('role', {papel})" in HTML


def test_painel_que_cobre_a_pagina_prende_o_foco():
    assert "_prenderFoco(e);" in HTML
    assert "setAttribute('aria-modal'" in HTML and "removeAttribute('aria-modal')" in HTML


def test_autor_volta_para_a_ficha_e_endereco_guarda_o_lugar():
    assert "Voltar para a ficha de ${voltar}" in HTML
    assert "_lembrarLugar('municipio='" in HTML and "_lembrarLugar('aba=' + name)" in HTML


def test_faixa_de_indicadores_tem_os_mesmos_seis_numeros():
    assert HTML.count("data-kpi=") == 6
    assert HTML.index('id="territorialSplitLayout"') < HTML.index('id="territorialFreshnessBar"')


def test_dado_ausente_nao_vira_valor_inventado():
    """Contrapartida sem registro fica nula; CNPJ em branco não vira CNPJ de exemplo."""
    raiz = RAIZ / "src"
    assert "00.000.000/0001-91" not in (raiz / "export_xlsx.py").read_text(encoding="utf-8")
    assert 'float(p.get("contrapartida_minima_pct") or 0.0)' not in (raiz / "fomento_sources.py").read_text(
        encoding="utf-8"
    )
