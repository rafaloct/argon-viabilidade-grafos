"""Cada arquivo gerado vai para o bucket com um gêmeo legível por IA, sem atrapalhar quem gerou."""
import csv
import hashlib
import io
import json

import openpyxl
import pytest
from fastapi.testclient import TestClient

from src import api, arquivos, auth, db, r2

PID = "11111111-2222-3333-4444-555555555555"
EMPRESA, CNPJ, FONE = "Queijaria Serra Azul Ltda", "11.222.333/0001-81", "63999990000"
cliente = TestClient(api.app)
OBRIGATORIOS = ("run_id", "tipo", "gerado_em", "versao_motor", "commit", "sha256", "qualidade")


class _Balde:
    """O bucket em memória, com a troca condicional do R2."""

    def __init__(self):
        self.objetos, self.meta, self.recusa, self.fora, self.corridas = {}, {}, (), False, 0
        self.objetos[arquivos.MANIFESTO] = b'{"versao":1,"objetos":[]}'

    def grava(self, chave, corpo, tipo, metadados=None, se_etag=None):
        if self.fora or any(chave.endswith(x) for x in self.recusa):
            raise r2.FalhaR2(0 if self.fora else 500, chave)
        if se_etag and self.corridas:
            self.corridas -= 1
            raise r2.FalhaR2(412, chave)
        if se_etag and se_etag != hashlib.md5(self.objetos[chave]).hexdigest():
            raise r2.FalhaR2(412, chave)
        self.objetos[chave], self.meta[chave] = corpo, metadados or {}

    def le(self, chave):
        if self.fora:
            raise r2.FalhaR2(0, chave)
        return self.objetos[chave], hashlib.md5(self.objetos[chave]).hexdigest(), {}

    @property
    def manifesto(self):
        return json.loads(self.objetos[arquivos.MANIFESTO])["objetos"]


@pytest.fixture
def balde(monkeypatch, tmp_path):
    b = _Balde()
    monkeypatch.setattr(r2, "do_ambiente", lambda: b)
    monkeypatch.setattr(arquivos.time, "sleep", lambda s: None)
    monkeypatch.setenv("ARQUIVOS_PENDENTES_PATH", str(tmp_path / "pendentes.json"))
    monkeypatch.setenv("ARQUIVOS_AMBIENTE", "teste")
    return b


@pytest.fixture
def projeto(monkeypatch):
    entradas = {"razao_social": EMPRESA, "cnpj_ou_cpf": CNPJ, "telefone_contato": FONE, "municipio": "Gurupi",
                "regime_tributario": "lucro_real", "produto_principal": "Queijo coalho (kg)"}
    corpo = api.EvaluateRequest(inputs=entradas)
    inp, _, resultado = api._avaliar(corpo)
    linha = json.loads(json.dumps({"id": PID, "updated_at": "2026-12-20T10:00:00Z", **api._linha_do_projeto(corpo, inp, resultado)}))

    class _Banco:
        def select(self, tabela, params=None):
            return [linha] if tabela == "projects" else []
    monkeypatch.setattr(db, "get_client", lambda *a, **k: _Banco())
    ctx = auth.AuthCtx(user={}, operador={"papel": "operador"}, token="t", client=_Banco())
    for papel in ("leitor", "operador"):
        monkeypatch.setitem(api.app.dependency_overrides, auth.require_project(papel), lambda: ctx)
        monkeypatch.setitem(api.app.dependency_overrides, auth.require_role(papel), lambda: ctx)
    return linha


def _espera():
    arquivos._fila.submit(lambda: None).result(60)


def test_pdf_vai_com_gemeos_metadados_e_manifesto(balde, projeto):
    r = cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    run = r.headers["X-Arquivo-Run-Id"]
    pasta = f"projetos/{PID}/{run}/"
    assert {k[len(pasta):] for k in balde.objetos if k.startswith(pasta)} == {
        "memorial.pdf", "memoria-calculo.csv", "resultado.json", "premissas.json", "fontes.json", "metadados.json"}
    assert balde.objetos[pasta + "memorial.pdf"] == r.content
    entrada, = balde.manifesto
    assert entrada["run_id"] == run and all(entrada.get(c) for c in OBRIGATORIOS if c != "commit") and "commit" in entrada
    assert entrada["sha256"] == hashlib.sha256(r.content).hexdigest()
    for g in entrada["gemeos"]:
        assert g["sha256"] == hashlib.sha256(balde.objetos[g["chave"]]).hexdigest() == balde.meta[g["chave"]]["sha256"]
    assert len(entrada["gemeos"]) == 4 and entrada["fontes"] and all(f["data"] for f in entrada["fontes"])
    assert all(balde.meta[k]["run_id"] == run for k in balde.objetos if k.startswith(pasta))


def test_numeros_do_json_e_do_csv_sao_os_do_projeto(balde, projeto):
    run = cliente.get(f"/projects/{PID}/export/xlsx").headers["X-Arquivo-Run-Id"]
    _espera()
    pasta = f"projetos/{PID}/{run}/"
    j = json.loads(balde.objetos[pasta + "resultado.json"])
    ind = projeto["calculated_kpis"]["indicadores_viabilidade"]
    valores = {i["codigo"]: i for i in j["indicadores"]}
    assert valores["vpl"]["valor"] == ind["vpl_liquido_12aa_rs"] and valores["tir"]["valor"] == ind["tir_interna_6_anos_pct"]
    assert j["calculo"]["fluxo_caixa_detalhado"] == projeto["calculated_kpis"]["fluxo_caixa_detalhado"]
    linhas = list(csv.reader(io.StringIO(balde.objetos[pasta + "memoria-calculo.csv"].decode("utf-8-sig")), delimiter=";"))
    vpl = next(x for x in linhas if x and x[0].startswith("Dinheiro que sobra"))
    assert float(vpl[1].replace(",", ".")) == ind["vpl_liquido_12aa_rs"] and vpl[3] == valores["vpl"]["texto"]
    assert ["Regime tributário", "Lucro Real"] in linhas


def test_gemeos_manifesto_e_metadados_nao_levam_identidade(balde, projeto):
    cliente.get(f"/projects/{PID}/documents?kind=carta_consulta&format=pdf")
    _espera()
    for chave, corpo in balde.objetos.items():
        if not chave.endswith(".pdf"):
            texto = corpo.decode("utf-8")
            assert EMPRESA not in texto and CNPJ not in texto and FONE not in texto, chave
    assert EMPRESA not in json.dumps(balde.meta)


def test_sem_login_o_arquivo_guardado_nao_diz_quem_e(balde):
    r = cliente.post("/projects/export/xlsx", json={"inputs": {
        "razao_social": EMPRESA, "cnpj_ou_cpf": CNPJ, "telefone_contato": FONE, "regime_tributario": "lucro_real"}})
    _espera()
    entrada, = balde.manifesto
    assert r.status_code == 200 and entrada["project_id"] is None and entrada["chave"].startswith("documentos/planilha/")

    def textos(b):
        return " ".join(str(c) for a in openpyxl.load_workbook(io.BytesIO(b)) for l in a.iter_rows(values_only=True) for c in l if c)
    assert EMPRESA in textos(r.content)  # quem baixou recebe o arquivo como sempre
    guardado = textos(balde.objetos[entrada["chave"]])
    assert EMPRESA not in guardado and CNPJ not in guardado and FONE not in guardado and len(entrada["gemeos"]) == 4


def test_falha_de_um_envio_vira_parcial_e_nao_muda_a_resposta(balde, projeto):
    balde.recusa = ("resultado.json",)
    r = cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    entrada, = balde.manifesto
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert entrada["qualidade"] == "parcial" and "envio de resultado.json" in entrada["campos_faltantes"]


def test_bucket_fora_do_ar_guarda_o_registro_e_envia_depois(balde, projeto):
    balde.fora = True
    r = cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    espera, = arquivos._le_pendentes()
    assert espera["qualidade"] == "parcial" and "envio de memorial.pdf" in espera["campos_faltantes"]
    balde.fora = False
    assert arquivos.painel()["esperando_envio"] == 1
    cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    assert [o["run_id"] for o in balde.manifesto][0] == espera["run_id"] and len(balde.manifesto) == 2
    assert arquivos._le_pendentes() == []


def test_erro_ao_montar_o_gemeo_nao_derruba_e_fica_registrado(balde, projeto, monkeypatch):
    monkeypatch.setattr(arquivos, "memoria_csv", lambda *a: 1 / 0)
    assert cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf").status_code == 200
    _espera()
    entrada, = balde.manifesto
    assert entrada["qualidade"] == "parcial" and "arquivo não guardado" in entrada["campos_faltantes"] and entrada["gemeos"] == []


def test_corrida_no_manifesto_nao_perde_registro(balde, projeto):
    balde.corridas = 3
    cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    assert len(balde.manifesto) == 1


def test_projeto_que_nao_se_paga_diz_o_mesmo_que_a_tela():
    textos = {i["codigo"]: i["texto"] for i in arquivos.indicadores({"indicadores_viabilidade": {"vpl_liquido_12aa_rs": -10.5}})}
    assert textos["payback"] == "não recupera" and textos["vpl"] == "-R$ 10,50"


def test_qualidade():
    assert arquivos.qualidade_de([], ["f"], []) == "completo"
    assert arquivos.qualidade_de(["x"], ["f"], []) == arquivos.qualidade_de([], ["f"], ["y"]) == "parcial"
    assert arquivos.qualidade_de([], [], []) == "sem-fonte"


def test_painel_conta_sem_identificar_projeto(balde, projeto):
    for url in (f"/projects/{PID}/documents?kind=definitivo&format=pdf", f"/projects/{PID}/export/xlsx"):
        cliente.get(url)
    _espera()
    balde.objetos[arquivos.MANIFESTO] = json.dumps({"versao": 1, "objetos": [
        *balde.manifesto, {**balde.manifesto[0], "run_id": "outro", "ambiente": "producao"}]}).encode()
    r = cliente.get("/arquivos/qualidade").json()
    assert r["total"] == 2 and sum(r["por_qualidade"].values()) == 2 and r["sem_gemeo"] == 0  # só o próprio ambiente
    assert {t["tipo"] for t in r["por_tipo"]} == {"projeto-definitivo", "planilha"}
    assert PID not in json.dumps(r) and EMPRESA not in json.dumps(r) and "projetos/" not in json.dumps(r)
    assert all(c["nome"] for c in r["campos_faltantes"])


def test_painel_exige_login():
    assert cliente.get("/arquivos/qualidade").status_code in (401, 503)


def test_sem_bucket_configurado_nada_muda(projeto, monkeypatch):
    for v in r2._VARIAVEIS:
        monkeypatch.delenv(v, raising=False)
    r = cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    assert r.status_code == 200 and "X-Arquivo-Run-Id" not in r.headers and cliente.get("/arquivos/qualidade").json() == {"ligado": False}


def test_erro_do_bucket_nao_mostra_credencial():
    import httpx

    def cai(pedido):
        raise httpx.ConnectError("falhou " + pedido.headers["authorization"])
    b = r2.R2("https://x.example", "b", "ACESSO", "SEGREDO", httpx.Client(transport=httpx.MockTransport(cai)))
    with pytest.raises(r2.FalhaR2) as e:
        b.le("a")
    assert "ACESSO" not in str(e.value) and "SEGREDO" not in str(e.value) and e.value.__cause__ is None


def test_tela_do_painel_mostra_as_contagens_e_escapa_o_que_vem_da_api():
    from test_login_equipe import HTML, _funcao, _roda_js
    import re
    prefixo = re.search(r"    const _RAW_HTML = [^\n]*\n", HTML).group(0) + "".join(
        _funcao(f) + "\n" for f in ("escapeHtml", "rawHtml", "html"))
    dados = {"ligado": True, "total": 4, "por_qualidade": {"completo": 1, "parcial": 3, "sem-fonte": 0}, "sem_gemeo": 1,
             "campos_faltantes": [{"campo": "x", "nome": "<img src=x>", "vezes": 3}], "esperando_envio": 2,
             "por_tipo": [{"tipo": "carta-consulta", "total": 4, "completos": 1}], "ultimo_em": "2026-12-29T01:00:00-03:00"}
    tela = _roda_js(prefixo + _funcao("_qualidadeHtml") + f"console.log(JSON.stringify([_qualidadeHtml({json.dumps(dados)}), _qualidadeHtml({{ligado: false}}), _qualidadeHtml({{ligado: true, total: 0}})]));")
    assert "75%" in tela[0] and "carta consulta" in tela[0] and "<img" not in tela[0] and "&lt;img" in tela[0]
    assert "desligado" in tela[1] and "Nenhum arquivo" in tela[2]


def test_le_sem_compressao_para_a_troca_condicional_valer():
    """O R2 comprime a partir de certo tamanho e devolve W/"etag", que nunca casa no If-Match."""
    import httpx

    def servidor(pedido):
        fraca = "gzip" in pedido.headers.get("accept-encoding", "")
        if pedido.method == "GET":
            return httpx.Response(200, content=b"{}", headers={"etag": 'W/"abc"' if fraca else '"abc"'})
        return httpx.Response(200 if pedido.headers.get("if-match") == '"abc"' else 412)
    b = r2.R2("https://x.example", "b", "A", "S", httpx.Client(transport=httpx.MockTransport(servidor)))
    _, etag, _ = b.le("index/manifest.json")
    b.grava("index/manifest.json", b"{}", "application/json", se_etag=etag)


def test_valor_herdado_do_exemplo_nao_sai_completo(balde, projeto):
    """O projeto salvo vem preenchido com o exemplo; número que ninguém informou tem de aparecer como falta."""
    cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    entrada, = balde.manifesto
    assert entrada["qualidade"] == "parcial" and "preco_venda_principal_kg" in entrada["campos_faltantes"]


def test_projeto_todo_informado_sai_completo(balde, projeto):
    from src.engine import _TEMPLATE_SENSITIVE_FIELDS
    for i, campo in enumerate(_TEMPLATE_SENSITIVE_FIELDS):
        projeto["mvps_inputs"][campo] = "Soro" if campo == "subproduto_nome" else 1.5 + i
    cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf")
    _espera()
    entrada, = balde.manifesto
    assert (entrada["qualidade"], entrada["campos_faltantes"]) == ("completo", [])


def test_painel_fala_o_nome_de_todo_campo_herdado():
    from src.engine import _TEMPLATE_SENSITIVE_FIELDS
    assert set(_TEMPLATE_SENSITIVE_FIELDS) <= set(api._NOME_DO_CAMPO) | set(api._NODE_SHORT_LABELS)


def test_quadro_de_pessoal_conta_como_folha_informada(balde, projeto):
    """Sem cargo administrativo, a folha administrativa continua vindo do exemplo e continua sendo falta."""
    projeto["mvps_inputs"]["quadro_pessoal"] = [{"funcao": "Queijeiro", "quantidade": 3, "salario_mensal": 2200, "tipo": "MOD"}]
    run = cliente.get(f"/projects/{PID}/documents?kind=definitivo&format=pdf").headers["X-Arquivo-Run-Id"]
    _espera()
    entrada, = balde.manifesto
    assert "folha_direta_anual_rs" not in entrada["campos_faltantes"] and "folha_indireta_anual_rs" in entrada["campos_faltantes"]
    pasta = f"projetos/{PID}/{run}/"
    assert json.loads(balde.objetos[pasta + "premissas.json"])["entradas"]["folha_direta_anual_rs"] == 3 * 2200 * 13
    assert b"folha_direta_anual_rs;85800,0" in balde.objetos[pasta + "memoria-calculo.csv"]
