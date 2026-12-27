"""Folha do recorte do Radar: uma página A4, com os mesmos dados que o app calculou."""

import json
import mimetypes
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
CHAVE = "desenvolveto.radar.folha.v1"
AVISO = "Confirme na fonte se cada linha ainda recebe pedido."


def _folha(linhas: int, total: int) -> dict:
    return {
        "titulo": f"{total} emendas impedidas de mais de R$ 5 milhões",
        "escopo": f"{total} de 196 registros da base, lidos em 26/12/2026 às 11:00",
        "data": "26/12/2026 às 11:00",
        "numeros": [["Na lista", str(total)], ["Valor parado", "R$ 6.312.347,62"]],
        "colunas": ["Emenda", "Valor", "Próxima ação", "Responsável", "Prazo"],
        "linhas": [
            [
                f"Município Fictício {i}: Construção de unidade de atenção especializada em saúde",
                "R$ 1.980.000,00",
                "Pedir ao órgão o parecer que rejeitou o plano de trabalho e corrigir o que ele aponta.",
                "a definir",
                "a definir",
            ]
            for i in range(linhas)
        ],
        "total": total,
        "fontes": "Transferegov: 116 itens, 26/12/2026 às 11:00",
        "aviso": AVISO,
        "link": "https://exemplo.invalid/?aba=municipios&lista=impedidas",
    }


@pytest.fixture(scope="module")
def navegador():
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


def _abrir(navegador, folha):
    pagina = navegador.new_context(locale="pt-BR").new_page()
    erros: list[str] = []
    pagina.on("pageerror", lambda e: erros.append(str(e)))

    def servir(rota):
        caminho = urlparse(rota.request.url).path
        arquivo = SRC / ("static_index.html" if caminho == "/equipe" else caminho.lstrip("/"))
        if arquivo.is_file():
            tipo = mimetypes.guess_type(arquivo.name)[0] or "application/octet-stream"
            rota.fulfill(body=arquivo.read_bytes(), content_type=tipo)
        else:
            rota.fulfill(status=404, body="{}", content_type="application/json")

    pagina.route("**/*", servir)
    pagina.add_init_script(
        "window.print = () => { window.imprimiu = true };"
        f"localStorage.setItem({json.dumps(CHAVE)}, {json.dumps(folha)});"
    )
    pagina.goto("http://folha.test/equipe#folha-recorte")
    pagina.wait_for_function("window.imprimiu === true", timeout=15000)
    assert erros == []
    pdf = pagina.pdf(prefer_css_page_size=True, format="A4")
    return pagina, len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf))


@pytest.mark.parametrize(("linhas", "total"), [(1, 1), (9, 9), (40, 133)])
def test_sempre_uma_folha_com_os_dados_do_app(navegador, linhas, total):
    f = _folha(linhas, total)
    pagina, paginas = _abrir(navegador, json.dumps(f))
    assert paginas == 1
    texto = pagina.inner_text("#folha")
    for parte in (f["titulo"], f["escopo"], f["fontes"], f["link"], AVISO, "R$ 6.312.347,62"):
        assert parte in texto
    assert "Data-base: 26/12/2026 às 11:00" in texto
    na_folha = pagina.locator(".folha-corta tbody tr").count()
    assert 1 <= na_folha <= linhas
    # O que não coube é dito, com a conta certa.
    fora = total - na_folha
    assert (f"Mais {fora} na lista completa" in texto) == (fora > 0)
    # Valor e prazo nunca quebram no meio.
    altura = "e => e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).fontSize)"
    assert pagina.locator(".folha-corta thead th").last.evaluate(altura) < 2.4


@pytest.mark.parametrize("guardado", ["{estragado", "{}", '{"titulo":"x","linhas":"y"}'])
def test_sem_folha_guardada_explica_o_que_fazer(navegador, guardado):
    pagina, paginas = _abrir(navegador, guardado)
    assert paginas == 1
    assert "toque em “Resumo em 1 folha”" in pagina.inner_text("#folha")


def test_texto_da_fonte_nao_vira_codigo(navegador):
    f = _folha(1, 1)
    f["linhas"][0][0] = "<img src=x onerror='window.furou=1'>"
    pagina, _ = _abrir(navegador, json.dumps(f))
    assert pagina.evaluate("window.furou") is None
    assert pagina.locator("#folha img").count() == 0
