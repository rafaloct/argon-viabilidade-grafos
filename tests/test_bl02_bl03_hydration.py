"""Regressão BL-02 + BL-03: hidratação única de mvps_inputs preservando _respostas_coletadas e socioambiental."""
import dataclasses
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src import api, db, despacho_agencia, documents
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


def _sample_project_row():
    inp = MinimumViableProjectInputs(
        razao_social="Agroindústria Hidratação Teste Ltda",
        cnpj_ou_cpf="11.222.333/0001-81",
        municipio="Palmas",
        produto_principal="Charque (kg)",
    )
    kpis = FinancialViabilityDAG(inp).evaluate(include_stress=False)
    mvps = dataclasses.asdict(inp)
    mvps["_respostas_coletadas"] = {
        "origem": "whatsapp",
        "telefone": "5563999990000",
        "respostas": {"municipio": "Palmas"},
    }
    mvps["socioambiental"] = {
        "tipo_imovel": "rural",
        "possui_car": True,
        "car_numero": "TO-1721000-1234567890",
        "data_protocolo_basa_ambiental": "2020-01-01",
        "embargos_conhecidos": True,
        "coproprietarios_car": [
            {
                "nome": "Coproprietário Pendente",
                "cpf_cnpj": "12345678909",
                "cadastrado_basa_ambiental": False,
                "assinou_lgpd": False,
            }
        ],
        "lgpd_assinaturas": {
            "proponente": True,
            "projetista": False,
            "proprietario_car": False,
            "proprietario_imovel": False,
        },
    }
    return {
        "id": "11111111-1111-1111-1111-111111111111",
        "mvps_inputs": mvps,
        "calculated_kpis": kpis,
        "documentacao_status": {},
    }


class _FakeDbClient:
    def __init__(self, row):
        self._row = row

    def select(self, table, params=None):
        if table == "projects":
            return [self._row]
        return []


def test_bl02_respostas_coletadas_so_vale_para_dado_do_banco():
    mvps = _sample_project_row()["mvps_inputs"]
    inp = api._parse_inputs(mvps, armazenado=True)
    assert inp._respostas_coletadas == mvps["_respostas_coletadas"]
    assert inp.socioambiental == mvps["socioambiental"]

    # Vinda de fora, a chave da coleta é campo desconhecido.
    with pytest.raises(HTTPException) as exc:
        api._parse_inputs(mvps)
    assert exc.value.status_code == 422
    assert "_respostas_coletadas" in exc.value.detail

    # Campo realmente desconhecido continua 422 mesmo no dado do banco.
    with pytest.raises(HTTPException) as exc:
        api._parse_inputs(dict(mvps, campo_inventado_xyz=123), armazenado=True)
    assert exc.value.status_code == 422


@pytest.mark.parametrize("rota", [
    "/projects/evaluate?persist=true",
    "/projects/evaluate?persist_graph=true",
    "/projects/evaluate",
    "/projects/credit-review",
    "/projects/agency-dispatch",
    "/projects/export/xlsx",
    "/projects/sensitivity",
])
def test_bl02_rotas_que_recebem_inputs_recusam_a_chave_da_coleta(rota, auth_ok, monkeypatch):
    gravados = []

    class _Grava(_FakeDbClient):
        def insert(self, tabela, linhas):
            gravados.append((tabela, linhas))
            return [{"id": "novo"}]

    monkeypatch.setattr(db, "get_client", lambda: _Grava(None))
    corpo = {"inputs": {"_respostas_coletadas": {"_meta": {"origem": "externa"}}}}
    resp = TestClient(api.app).post(rota, json=corpo)
    assert resp.status_code == 422, resp.text
    assert gravados == []


def test_bl02_memorial_e_despacho_processo_com_respostas_coletadas_nao_quebram_422(
    auth_ok, monkeypatch
):
    row = _sample_project_row()
    proc = {
        "id": "22222222-2222-2222-2222-222222222222",
        "numero": "DTO-2026-TEST01",
        "status": "em_analise",
        "responsavel": "Operador Teste",
        "project_id": row["id"],
        "projeto": row,
        "anexos": [],
        "movimentacoes": [],
    }
    monkeypatch.setattr(api, "_detalhar_processo_visivel", lambda pid, ctx: proc)

    client = TestClient(api.app)
    resp_mem = client.get(f"/processos/{proc['id']}/memorial?kind=definitivo")
    assert resp_mem.status_code == 200, resp_mem.text

    resp_desp = client.get(f"/processos/{proc['id']}/despacho-preparado?formato=json")
    assert resp_desp.status_code == 200, resp_desp.text


def test_memorial_do_processo_usa_o_resultado_salvo(auth_ok, monkeypatch):
    """PDF e planilha usam o resultado salvo; o memorial do mesmo processo não pode trazer outro número."""
    row = _sample_project_row()
    row["calculated_kpis"]["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] = 123456.78
    proc = {"id": "22222222-2222-2222-2222-222222222222", "numero": "DTO-2026-TEST02", "status": "em_analise",
            "responsavel": "Teste", "project_id": row["id"], "projeto": row, "anexos": [], "movimentacoes": []}
    monkeypatch.setattr(api, "_detalhar_processo_visivel", lambda pid, ctx: proc)
    rota = f"/processos/{proc['id']}/memorial?kind=definitivo"
    assert "123.456,78" in TestClient(api.app).get(rota).text
    row["calculated_kpis"] = None
    resp = TestClient(api.app).get(rota)
    assert resp.status_code == 200 and "123.456,78" not in resp.text


def test_bl03_credit_review_persistido_preserva_bloqueio_socioambiental(
    auth_ok, monkeypatch
):
    row = _sample_project_row()
    monkeypatch.setattr(db, "get_client", lambda: _FakeDbClient(row))

    client = TestClient(api.app)
    resp = client.get(f"/projects/{row['id']}/credit-review")
    assert resp.status_code == 200, resp.text
    review = resp.json()
    # Antes do BL-03, socio_decl era None e conformidade_basa_ambiental retornava None
    assert review.get("conformidade_basa_ambiental") is not None
    assert review["conformidade_basa_ambiental"]["lgpd"]["todas_4_assinadas"] is False
    assert review["parecer"] == "travar"
    bloqueadores_txt = " ".join(b.get("item", "") for b in review["bloqueadores"]).lower()
    assert "basa ambiental" in bloqueadores_txt


def test_bl03_endpoints_persistidos_preservam_socioambiental_na_hidratacao(
    auth_ok, monkeypatch
):
    row = _sample_project_row()
    monkeypatch.setattr(db, "get_client", lambda: _FakeDbClient(row))
    captured = {}

    orig_dispatch = despacho_agencia.build_agency_dispatch_package
    def _spy_dispatch(kpis, inp, **kw):
        captured["agency_dispatch"] = getattr(inp, "socioambiental", None)
        return orig_dispatch(kpis, inp, **kw)
    monkeypatch.setattr(despacho_agencia, "build_agency_dispatch_package", _spy_dispatch)

    orig_efno = documents.generate_efno_payload
    def _spy_efno(kpis, inp, **kw):
        captured.setdefault("efno", []).append(getattr(inp, "socioambiental", None))
        return orig_efno(kpis, inp, **kw)
    monkeypatch.setattr(documents, "generate_efno_payload", _spy_efno)

    client = TestClient(api.app)
    r1 = client.get(f"/projects/{row['id']}/agency-dispatch?formato=json")
    assert r1.status_code == 200, r1.text
    assert captured["agency_dispatch"] == row["mvps_inputs"]["socioambiental"]

    r2 = client.get(f"/projects/{row['id']}/export/e-fno?confirmar_sem_cnpj=true")
    assert r2.status_code == 200, r2.text
    r3 = client.get(f"/projects/{row['id']}/export/e-fno/campos?confirmar_sem_cnpj=true")
    assert r3.status_code == 200, r3.text
    assert len(captured["efno"]) == 2
    assert all(s == row["mvps_inputs"]["socioambiental"] for s in captured["efno"])


def test_bl03_hydrate_stored_inputs_helper():
    row = _sample_project_row()
    inp = api._hydrate_stored_inputs(row["mvps_inputs"])
    assert getattr(inp, "socioambiental", None) == row["mvps_inputs"]["socioambiental"]
    assert getattr(inp, "_respostas_coletadas", None) == row["mvps_inputs"]["_respostas_coletadas"]
