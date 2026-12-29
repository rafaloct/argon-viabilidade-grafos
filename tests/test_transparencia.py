"""Transparência municipal: sem rede. Portal de mentira para o contrato, e o registro de verdade para as regras."""

import asyncio
import json
import subprocess
import sys

import httpx
import pytest

from src import transparencia
from src.transparencia import adaptadores, descoberta, servico
from src.transparencia.cliente import Cliente

HOST_NG = "acessoainformacao.miracema.to.gov.br"
DOC = f"""<p>['X-NucleoGov-Services: true']</p><h3>Licitações</h3>https://{HOST_NG}/api/licitacoes_mg
<table><tr><td>acao</td><td>Valor fixo: "listar_cidadao"</td><td>Obrigatório</td></tr><tr><td>limit</td><td>Paginação</td></tr>
<tr><td>ano</td><td>Ano</td></tr><tr><td>abertas</td><td>Indicador</td></tr></table>
<h3>Ouvidoria</h3>https://{HOST_NG}/api/ouvidoria<table><tr><td>acao</td><td>Valor fixo: "relatorio"</td></tr></table>"""


def rodar(responde, chama, espera_s=0.0):
    pedidos = []

    def trata(r: httpx.Request):
        pedidos.append(r)
        return responde(r)

    async def corre():
        async with Cliente(httpx.MockTransport(trata), espera_s=espera_s) as c:
            return await chama(c)
    return asyncio.run(corre()), pedidos


def consultar(responde, *a, **k):
    return rodar(responde, lambda c: servico.consultar_dados_abertos(c, *a, **k))


# --- Registro -------------------------------------------------------------------------------------------------------

def test_registro_cobre_os_139_e_cada_situacao_se_explica():
    d = transparencia.registro()["municipios"]
    assert len(d) == 139
    for m in d.values():
        assert m["situacao"] in transparencia.SITUACOES and (m["motivo"] or m["api"])
        if m["api"]:
            assert m["evidencias"] and m["api"]["documentacao"].startswith("https://") and m["api"]["rotas"]
            assert all(r["metodo"] in {"GET", "POST"} for r in m["api"]["rotas"].values())


def test_registro_nao_guarda_credencial_nem_rota_de_pessoa():
    texto = transparencia.ARQUIVO.read_text(encoding="utf-8").lower()
    assert "eyj" not in texto and "bearer" not in texto and "tokenportal" not in texto
    rotas = {r["rota"] for m in transparencia.registro()["municipios"].values() if m["api"] for r in m["api"]["rotas"].values()}
    assert not [r for r in rotas if any(p in r for p in ("folha", "diaria", "divida", "segurado", "fiscais", "formulario", "download"))]


@pytest.mark.parametrize("pedido,nome", [("1721000", "Palmas"), ("palmas", "Palmas"), ("Paraiso", "Paraíso do Tocantins"),
                                        ("SANTA TEREZA", "Santa Tereza do Tocantins"), ("Goiânia", None), ("", None), (None, None)])
def test_acha_pelo_codigo_ou_pelo_nome(pedido, nome):
    m = transparencia.achar(pedido)
    assert (m and m["nome"]) == nome


def test_pilotos_do_checklist():
    esperado = {"Almas": "api_pendente", "Santa Tereza": "api_pendente", "Talismã": "api_pendente", "Alvorada": "confirmada",
                "Araguaína": "confirmada", "Tupirama": "confirmada", "Palmas": "confirmada", "Gurupi": "sem_adaptador"}
    assert {n: servico.obter_info_portal(n)["situacao"] for n in esperado} == esperado
    # Palmas só documenta a estrutura: não se supõe o resto.
    assert list(servico.obter_info_portal("Palmas")["api"]["recursos"]) == ["estrutura"]


def test_lista_filtra_e_recusa_filtro_inventado():
    todos = servico.listar_municipios()
    assert todos["total"] == 139 == sum(servico.listar_municipios(s)["total"] for s in transparencia.SITUACOES)
    assert 0 < servico.listar_municipios("confirmada", "NucleoGov")["total"] < servico.listar_municipios("confirmada")["total"]
    assert servico.listar_municipios("ligada")["situacao"] == servico.listar_municipios(sistema="SAP")["situacao"] == "filtro_invalido"


# --- Consulta -------------------------------------------------------------------------------------------------------

def test_sem_api_nao_ha_pedido():
    for nome in ("Almas", "Santa Tereza", "Gurupi", "Goiânia"):
        r, pedidos = consultar(lambda _: pytest.fail("não pode sair pedido"), nome, "licitacoes")
        assert r["situacao"] != "ok" and r["motivo"] and not pedidos and "total" not in r


def test_nucleogov_manda_o_cabecalho_e_so_o_que_a_documentacao_descreve():
    linha = {"numero": "1", "ano": 2026, "situacao": "Aberta", "descricao": "Obra. Contato: (63) 99999-0000, a@b.com, 123.456.789-09",
             "gestor_nome": "Pessoa Sintética"}
    r, (p,) = consultar(lambda _: httpx.Response(200, json={"dados": [linha], "total": 47}), "Miracema", "licitacoes", ano=2026, abertas=True, pagina=2)
    assert p.headers["x-nucleogov-services"] == "true" and p.url.path == "/api/licitacoes_mg"
    assert dict(p.url.params) == {"limit": "15,15", "ano": "2026", "abertas": "1", "acao": "listar_cidadao"}
    assert r["situacao"] == "ok" and r["total"] == 47 and r["origem"]["documentacao"].startswith("https://acessoainformacao.miracema")
    assert r["registros"] == [{"numero": "1", "ano": 2026, "situacao": "Aberta",
                               "descricao": "Obra. Contato: [contato removido], [contato removido], [cpf removido]"}]


def test_filtro_que_o_portal_nao_descreve_e_recusado_e_vazio_nao_vira_zero():
    r, pedidos = consultar(lambda _: httpx.Response(200, json=[]), "Alvorada", "licitacoes", ano=2026)
    assert r["situacao"] == "falha_no_portal" and not pedidos
    r, _ = consultar(lambda _: httpx.Response(200, json=[]), "Alvorada", "licitacoes")
    assert r["situacao"] == "ok" and r["total"] is None and "Não prova" in r["aviso"]
    r, _ = consultar(lambda _: httpx.Response(200, json=[{"numero": "1"}, {"numero": "2"}]), "Alvorada", "licitacoes")
    assert r["total"] == 2 and r["aviso"] == ""


def test_barco_digital_acha_a_situacao_aberta_pelo_nome():
    def portal(p):
        if p.url.path.endswith("/situacoes"):
            return httpx.Response(200, json=[{"id": 9, "nome": "Em Andamento"}, {"id": 4, "nome": "Aberta"}])
        return httpx.Response(200, json={"total": 1, "data": [{"numero": "3", "orgao": {"pessoa": {"nome": "FUNDO DE SAÚDE", "cpf_cnpj": "1"}},
                                                               "fornecedor": {"nome": "Pessoa Sintética"}, "objeto": "Reforma"}]})
    r, pedidos = consultar(portal, "Tupirama", "licitacoes", ano=2026, abertas=True)
    assert json.loads(pedidos[-1].content) == {"page": 1, "per_page": 15, "ano": 2026, "situacao_id": 4}
    assert pedidos[-1].method == "POST" and r["registros"] == [{"numero": "3", "orgao": "FUNDO DE SAÚDE", "objeto": "Reforma"}]


@pytest.mark.parametrize("resposta,diz", [
    (httpx.Response(403), "sem credencial"), (httpx.Response(500), "erro (500)"), (httpx.Response(200, text="<html>"), "fora do formato"),
    (httpx.Response(200, json={"message": "https://interno/?token=SEGREDO"}), "fora do formato")])
def test_erro_do_portal_nunca_vira_lista_vazia(resposta, diz):
    r, _ = consultar(lambda _: resposta, "Tupirama", "contratos")
    assert r["situacao"] == "falha_no_portal" and diz in r["motivo"] and "total" not in r and "SEGREDO" not in json.dumps(r)


def test_queda_passageira_tenta_de_novo_e_depois_usa_a_memoria():
    vezes = []

    def portal(_):
        vezes.append(1)
        if len(vezes) == 1:
            raise httpx.ConnectError("fora")
        return httpx.Response(503) if len(vezes) == 2 else httpx.Response(200, json={"total": 0, "data": []})

    async def duas(c):
        return [await servico.consultar_dados_abertos(c, "Tupirama", "contratos") for _ in range(2)]
    (a, b), pedidos = rodar(portal, duas)
    assert a["situacao"] == b["situacao"] == "ok" and len(pedidos) == 3
    assert (a["origem"]["da_memoria"], b["origem"]["da_memoria"]) == (False, True) and a["origem"]["lido_em"] == b["origem"]["lido_em"]


def test_no_maximo_dois_pedidos_por_portal():
    agora = maximo = 0

    async def trata(_):
        nonlocal agora, maximo
        agora += 1
        maximo = max(maximo, agora)
        await asyncio.sleep(0.01)
        agora -= 1
        return httpx.Response(200, json={"total": 0, "data": []})

    async def corre():
        async with Cliente(httpx.MockTransport(trata)) as c:
            await asyncio.gather(*[servico.consultar_dados_abertos(c, "Tupirama", "contratos", pagina=n) for n in range(1, 9)])
    asyncio.run(corre())
    assert maximo == 2


# --- Endpoint customizado -------------------------------------------------------------------------------------------

@pytest.mark.parametrize("rota", ["publico/transparencia/folha-pagamento", "publico/transparencia/divida-ativa/filtrar", "../admin",
                                  "https://outro.exemplo/api", "publico/formularios/x/responder", ""])
def test_rota_fora_do_registro_nao_sai(rota):
    r, pedidos = rodar(lambda _: pytest.fail("não pode sair pedido"), lambda c: servico.chamar_endpoint_customizado(c, "Araguaína", rota))
    assert r["situacao"] == "rota_nao_documentada" and not pedidos


def test_customizado_confere_parametro_e_limpa_pessoa():
    rota = "publico/transparencia/siconfi/rreo"
    r, pedidos = rodar(lambda _: pytest.fail("x"), lambda c: servico.chamar_endpoint_customizado(c, "Araguaína", rota, {"cpf": 1}))
    assert r["situacao"] == "parametro_nao_documentado" and not pedidos
    r, _ = rodar(lambda _: httpx.Response(200, json=[{"conta": "Receita", "responsavel": {"nome": "Pessoa"}, "e_mail": "a@b.com"}]),
                 lambda c: servico.chamar_endpoint_customizado(c, "Araguaína", rota, {"ano": 2026, "periodo": 1}))
    assert r["dados"] == [{"conta": "Receita"}] and r["origem"]["url"].endswith(rota)


# --- Descoberta -----------------------------------------------------------------------------------------------------

def descobrir(nome, paginas):
    def web(p):
        corpo = paginas.get(f"{p.url.host}{p.url.path}")
        return httpx.Response(404) if corpo is None else httpx.Response(200, json=corpo) if isinstance(corpo, dict) else httpx.Response(200, text=corpo)
    return rodar(web, lambda c: descoberta.descobrir(c, nome))[0]


MEGA = "/api/configuracao/carregamento-inicial"


def test_le_as_rotas_da_documentacao():
    r = descoberta.ler_doc_nucleogov(DOC, HOST_NG)
    assert r["licitacoes"] == {"rota": "licitacoes_mg", "metodo": "GET", "fixos": {"acao": "listar_cidadao"}, "parametros": ["limit", "ano", "abertas"]}
    assert r["ouvidoria"]["fixos"] == {"acao": "relatorio"}
    assert descoberta.ler_doc_nucleogov("página sem a API", HOST_NG) == {}


def test_cidade_de_mesmo_nome_em_goias_nao_vale():
    goias = {"cidade": "Maurilândia", "uf": "GO", "linkDoSiteDoOrgao": "https://maurilandia.go.gov.br"}
    assert descobrir("Maurilândia do Tocantins", {f"maurilandia.megasofttransparencia.com.br{MEGA}": goias}) is None
    assert not descoberta.e_da_cidade({"cidade": "Implantacao", "uf": "TO"}, "Pium")
    assert descoberta.e_da_cidade({"cidade": "Esperantina - To", "uf": "TO"}, "Esperantina")


def test_megasoft_fica_pendente_e_o_token_nao_e_guardado():
    r = descobrir("Almas", {"almas.to.gov.br/": "<html>", f"almas.megasofttransparencia.com.br{MEGA}": {
        "cidade": "Almas", "uf": "TO", "tokenPortal": "SEGREDO", "responsavelPeloSite": {"nome": "Pessoa"}}})
    assert r["situacao"] == "api_pendente" and "gestor do órgão" in r["motivo"]
    assert "SEGREDO" not in json.dumps(r) and "Pessoa" not in json.dumps(r)


def test_api_documentada_vale_mais_que_o_sistema_sem_api():
    r = descobrir("Miracema do Tocantins", {f"{HOST_NG}/cidadao/outras_informacoes/acesso_automatizado": DOC, f"miracema.megasofttransparencia.com.br{MEGA}": {
        "cidade": "Miracema do Tocantins", "uf": "TO"}})
    assert r["situacao"] == "confirmada" and r["sistemas"] == ["nucleogov", "megasoft"] and r["api"]["base"] == f"https://{HOST_NG}/api"


def test_barco_digital_so_com_o_titulo_da_propria_prefeitura():
    pagina = '<script>window._={"VITE_API":"https://api-x.barcodigital.com.br/api/","VITE_APP_TITULO":"Prefeitura Municipal de %s"}</script>'
    assert descobrir("Tupirama", {"tupirama.to.gov.br/": pagina % "Tupirama - TO"})["api"]["base"] == "https://api-x.barcodigital.com.br/api"
    assert descobrir("Tupirama", {"tupirama.to.gov.br/": pagina % "Exemplo"})["situacao"] == "sem_adaptador"


def test_contrato_openapi_entra_so_com_leitura_sem_credencial_e_sem_pessoa():
    contrato = {"servers": [{"url": "/v1"}], "paths": {
        "/licitacoes": {"get": {"parameters": [{"name": "ano", "in": "query"}]}, "post": {}}, "/servidor/folha": {"get": {}},
        "/fechada": {"get": {"security": [{"chave": []}]}}, "/licitacoes/{id}": {"get": {}}}}
    r = descobrir("Tupirama", {"tupirama.to.gov.br/": '{"url_api_swagger":"https://api.exemplo/doc.json"}', "api.exemplo/doc.json": contrato})
    assert r["api"]["base"] == "https://api.exemplo/v1" and list(r["api"]["rotas"]) == ["licitacoes"]
    assert adaptadores.rotas_openapi({"security": [{"chave": []}], "paths": {"/x": {"get": {}}}}) == {}


# --- MCP ------------------------------------------------------------------------------------------------------------

def test_servidor_mcp_pelo_protocolo():
    """Processo de verdade, por entrada e saída padrão, sem tocar na rede."""
    pytest.importorskip("mcp.server.mcpserver")
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    async def corre():
        async with stdio_client(StdioServerParameters(command=sys.executable, args=["-m", "integrations.mcp_transparencia.servidor"],
                                                      cwd=str(transparencia.ARQUIVO.parents[2]))) as (le, escreve), ClientSession(le, escreve) as s:
            await s.initialize()
            nomes = {t.name for t in (await s.list_tools()).tools}
            r = await s.call_tool("consultar_dados_abertos", {"municipio": "Almas", "recurso": "licitacoes"})
            return nomes, json.loads(r.content[0].text)
    nomes, r = asyncio.run(asyncio.wait_for(corre(), 30))
    assert nomes == {"listar_municipios", "obter_info_portal", "consultar_dados_abertos", "chamar_endpoint_customizado"}
    assert r["situacao"] == "api_pendente" and r["nome"] == "Almas"


def test_a_imagem_nao_precisa_da_biblioteca_mcp():
    codigo = "import sys; sys.modules['mcp'] = None; import src.transparencia.servico"
    subprocess.run([sys.executable, "-c", codigo], check=True, cwd=transparencia.ARQUIVO.parents[2])


def test_reconciliacao_bate_com_o_registro():
    prova = json.loads((transparencia.ARQUIVO.parents[2] / "docs/evidence/transparencia/reconciliacao.json").read_text(encoding="utf-8"))
    confirmados = {int(i): m["api"]["base"] for i, m in transparencia.registro()["municipios"].items() if m["api"]}
    assert {x["codigo_ibge"]: x["api"] for x in prova} == confirmados and len(set(confirmados.values())) == len(prova)
    assert all(x["nome_confere"] and "sem resposta" not in x["prova"] for x in prova)
