"""Testes unitários e E2E do GAP-07: Conformidade BASA Ambiental 2026,
Geodésia SIRGAS2000 (NP 440) e Formulário ASG (NP 415 — Apêndice G).
"""

import io
import zipfile
from fastapi.testclient import TestClient
import pytest

from src import credit_review, documents, export_pacote, socioambiental
from src.api import app
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs


CNPJ_VALIDO = "11222333000181"


def _gleba_valida(**overrides):
    g = {
        "nome": "Gleba 01 - Pastagem",
        "datum": "SIRGAS2000",
        "area_ha": 45.0,
        "area_nao_cultivada_ha": 2.5,
        "shapefile_url": "https://storage.local/gleba01.shp",
        "shapefile_arquivos": ["gleba01.shp", "gleba01.shx", "gleba01.dbf", "gleba01.prj"],
        "vertices_sirgas2000": [
            {"lat_6d": "-8.675342", "lon_6d": "-49.567345", "altitude_ortometrica": 157.0},
            {"lat_6d": "-8.676110", "lon_6d": "-49.568120", "altitude_ortometrica": 158.5},
            {"lat_6d": "-8.677001", "lon_6d": "-49.566990", "altitude_ortometrica": 156.2},
        ],
    }
    g.update(overrides)
    return g


def _asg_completo(**overrides):
    asg = {
        "bioma": "amazonia_cerrado",
        "reserva_legal_pct": 38.0,
        "ccir_vigente": True,
        "car_vigente": True,
        "reserva_legal_regular": True,
        "app_preservada": True,
        "tac_em_cumprimento": True,
        "manejo_florestal_regular": True,
        "licenciamento_regular": True,
        "tcfa_ibama_atualizada": True,
        "estudo_ambiental_aprovado": True,
        "avaliacao_risco_climatico": True,
        "outorga_hidrica_regular": True,
        "medidas_mitigadoras_definidas": True,
        "melhoria_desempenho_ambiental": True,
        "coleta_seletiva_residuos": True,
        "ecoeficiencia_3rs": True,
        "plano_reducao_agua_energia": True,
        "autuacoes_ambientais_2_anos": False,
        "provisao_passivo_ambiental_balanco": True,
        "direitos_trabalhistas_previdenciarios": True,
        "autuacoes_trabalhistas_2_anos": False,
        "combate_trabalho_infantil_escravo": True,
        "diversidade_nao_discriminacao": True,
        "inclusao_pcd": True,
        "combate_assedio_moral_sexual": True,
        "fornecimento_epi_epc": True,
        "saude_ocupacional_sst": True,
        "beneficios_comunidade": True,
        "mapeamento_impactos_influencia": True,
        "dialogo_comunitario": True,
        "prevencao_riscos_comunidade": True,
        "canais_atendimento_cliente": True,
        "conformidade_tributaria_nao_sonegacao": True,
        "priorizacao_fornecedores_sustentaveis": True,
        "regularidade_trabalhista_terceirizados": True,
        "programa_inducao_cadeia": True,
        "politica_socioambiental_documentada": True,
        "area_responsavel_dedicado": True,
        "codigo_etica_anticorrupcao": True,
        "relatorio_sustentabilidade_anual": True,
    }
    asg.update(overrides)
    return asg


# ---------------------------------------------------------------------------
# 1. Golden Master e retrocompatibilidade
# ---------------------------------------------------------------------------

def test_golden_master_intacto_apos_gap07():
    res_corr = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    assert res_corr["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(354310.08, abs=0.01)
    assert res_corr["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == pytest.approx(40.25, abs=0.01)
    assert res_corr["solvencia_bancaria"]["invariante_usos_fontes_residuo_rs"] == pytest.approx(0.0, abs=0.01)

    res_leg = FinancialViabilityDAG(MinimumViableProjectInputs(corrigir_bugs_planilha_legada=False)).evaluate()
    assert res_leg["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == pytest.approx(457413.06, abs=0.01)


# ---------------------------------------------------------------------------
# 2. Validade do protocolo BASA Ambiental (90 dias) + Agrotools
# ---------------------------------------------------------------------------

def test_protocolo_basa_ambiental_validade_90d():
    ok = socioambiental.validar_protocolo_basa_ambiental(
        {"numero": "BA-2026-001", "data_emissao": "2026-10-20", "status": "ANALISADO_E_DEFERIDO"},
        data_referencia="2026-11-22",
    )
    assert ok["valido_90d"] is True
    assert ok["vencido"] is False
    assert ok["dias_decorridos"] == 33
    assert ok["dias_restantes"] == 57
    assert ok["bloqueios"] == []

    # Limite próximo (80 dias decorridos → 10 dias restantes <= 15d)
    prox = socioambiental.validar_protocolo_basa_ambiental(
        {"numero": "BA-2026-002", "data_emissao": "2026-09-03", "status": "CONFORME"},
        data_referencia="2026-11-22",
    )
    assert prox["valido_90d"] is True
    assert prox["vencido"] is False
    assert prox["alerta_vencimento_proximo"] is True
    assert prox["alertas"]

    # Vencido (> 90 dias: 91 dias)
    venc = socioambiental.validar_protocolo_basa_ambiental(
        {"numero": "BA-2026-003", "data_emissao": "2026-08-23", "status": "CONFORME", "pronaf": True, "fotos_agrotools_sync": False},
        data_referencia="2026-11-22",
    )
    assert venc["valido_90d"] is False
    assert venc["vencido"] is True
    assert venc["dias_decorridos"] == 91
    assert any("vencida" in b.lower() for b in venc["bloqueios"])
    assert any("agrotools" in b.lower() for b in venc["bloqueios"])


# ---------------------------------------------------------------------------
# 3. Vegetação densa > 0,5 ha (Desmatamento Zero)
# ---------------------------------------------------------------------------

def test_vegetacao_densa_acima_05ha():
    ok = socioambiental.validar_vegetacao_densa({"vegetacao_densa_ha": 0.50})
    assert ok["acima_limite_05ha"] is False
    assert ok["bloqueado"] is False

    bloq = socioambiental.validar_vegetacao_densa(
        {}, glebas=[{"nome": "Gleba Mata", "vegetacao_densa_ha": 0.72}]
    )
    assert bloq["acima_limite_05ha"] is True
    assert bloq["bloqueado"] is True
    assert bloq["glebas_afetadas"][0]["gleba"] == "Gleba Mata"

    cont = socioambiental.validar_vegetacao_densa(
        {"vegetacao_densa_acima_05ha": True, "contestacao_vegetacao_densa": True}
    )
    assert cont["acima_limite_05ha"] is True
    assert cont["bloqueado"] is False
    assert cont["alertas"]


# ---------------------------------------------------------------------------
# 4. Limite PDF <= 3 MB (3.145.728 bytes)
# ---------------------------------------------------------------------------

def test_anexos_pdf_limite_3mb():
    res = socioambiental.validar_anexos_basa_ambiental([
        {"nome": "car_sicar.pdf", "tamanho_bytes": 3 * 1024 * 1024},
        {"nome": "matricula_pesada.pdf", "tamanho_bytes": 3 * 1024 * 1024 + 1},
        {"nome": "croqui.jpg", "tamanho_bytes": 500_000},
    ])
    assert res["total_anexos"] == 3
    assert res["todos_conformes"] is False
    assert res["rejeitados_qtd"] == 2
    nomes_rej = {r["nome"] for r in res["rejeitados"]}
    assert nomes_rej == {"matricula_pesada.pdf", "croqui.jpg"}


def test_documents_verificar_limite_pdf_basa_ambiental():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO)
    res = FinancialViabilityDAG(inp).evaluate()
    pdf_def = documents.render_pdf(res, inp, definitivo=True)
    chk = documents.verificar_limite_pdf_basa_ambiental(pdf_def, "Projeto_Definitivo.pdf")
    assert chk["conforme"] is True
    assert chk["tamanho_bytes"] <= 3 * 1024 * 1024

    chk_big = documents.verificar_limite_pdf_basa_ambiental(b"x" * (3 * 1024 * 1024 + 100), "Grande.pdf")
    assert chk_big["conforme"] is False
    assert chk_big["alertas"]


# ---------------------------------------------------------------------------
# 5. 3 Dispensas de CAR + 3 CAR Coletivos
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("tipo_disp", [
    "PESCADOR_ARTESANAL",
    "EXTRATIVISTA_SEM_PROPRIEDADE",
    "INDIGENA_TERRA_INDIGENA",
])
def test_tres_dispensas_car_oficiais(tipo_disp):
    pkt = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {"tipo_imovel": "rural", "dispensa_car_tipo": tipo_disp}
    })
    car = next(c for c in pkt["criterios"] if c["codigo"] == "CAR")
    assert car["status"] == "ok"
    assert pkt["conformidade_basa_2026"]["car_detalhado"]["dispensa_car_tipo"] == tipo_disp


def test_dispensa_car_pescador_sem_documento_orgao_gera_atencao():
    pkt = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {
            "tipo_imovel": "rural",
            "dispensa_car_tipo": "PESCADOR_ARTESANAL",
            "documento_orgao_pesca": False,
        }
    })
    car = next(c for c in pkt["criterios"] if c["codigo"] == "CAR")
    assert car["status"] == "atencao"


@pytest.mark.parametrize("tipo_col", [
    "UC_USO_SUSTENTAVEL",
    "QUILOMBOLA_TERRITORIO_COLETIVO",
    "ASSENTAMENTO_REFORMA_AGRARIA",
])
def test_tres_car_coletivos_oficiais(tipo_col):
    pkt = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {
            "tipo_imovel": "rural",
            "car_coletivo_tipo": tipo_col,
            "car_numero": "TO-COLETIVO-0001",
        }
    })
    car = next(c for c in pkt["criterios"] if c["codigo"] == "CAR")
    assert car["status"] == "ok"
    assert pkt["conformidade_basa_2026"]["car_detalhado"]["car_coletivo_tipo"] == tipo_col

    # Sem número nem confirmação de desenho de perímetro → pendente
    pkt_pend = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {"tipo_imovel": "rural", "car_coletivo_tipo": tipo_col}
    })
    car_pend = next(c for c in pkt_pend["criterios"] if c["codigo"] == "CAR")
    assert car_pend["status"] == "pendente"


# ---------------------------------------------------------------------------
# 6. Coproprietários CAR + 4 Assinaturas LGPD
# ---------------------------------------------------------------------------

def test_coproprietarios_car_e_4_assinaturas_lgpd():
    pkt_bad = socioambiental.build_pre_check_socioambiental({
        "socioambiental": {
            "tipo_imovel": "rural",
            "possui_car": True,
            "car_numero": "TO-1721000-XYZ",
            "coproprietarios_car": [
                {"nome": "Maria Silva (Cônjuge)", "cpf_cnpj": "12345678909", "cadastrado_basa_ambiental": False, "assinou_lgpd": False},
            ],
            "lgpd_assinaturas": {
                "proponente": True,
                "projetista": True,
                "proprietario_car": False,
                "proprietario_imovel": False,
            },
        }
    })
    car = next(c for c in pkt_bad["criterios"] if c["codigo"] == "CAR")
    assert car["status"] == "atencao"
    conf = pkt_bad["conformidade_basa_2026"]
    assert conf["car_detalhado"]["coproprietarios"]["conforme"] is False
    assert conf["lgpd"]["assinantes_ok_qtd"] == 2
    assert conf["lgpd"]["todas_4_assinadas"] is False
    assert len(conf["lgpd"]["faltantes"]) == 2

    lgpd_ok = socioambiental.validar_lgpd_4_assinaturas({
        "lgpd_assinaturas": {
            "proponente": True,
            "projetista": True,
            "proprietario_car": True,
            "proprietario_imovel": True,
        }
    })
    assert lgpd_ok["todas_4_assinadas"] is True
    assert lgpd_ok["assinantes_ok_qtd"] == 4
    assert lgpd_ok["faltantes"] == []


# ---------------------------------------------------------------------------
# 7. Validador SIRGAS2000 (NP 440: >= 6 casas + altitude ortométrica + .shp)
# ---------------------------------------------------------------------------

def test_sirgas2000_valido():
    res = socioambiental.validar_coordenadas_sirgas2000([_gleba_valida()], area_imovel_ha=50.0)
    assert res["valido"] is True
    assert res["total_glebas"] == 1
    assert res["total_vertices"] == 3
    assert res["erros"] == []


def test_sirgas2000_rejeita_menos_de_6_casas_gms_wgs84_sem_altitude_sem_shp():
    # < 6 casas decimais
    r1 = socioambiental.validar_coordenadas_sirgas2000([
        _gleba_valida(vertices_sirgas2000=[{"lat_6d": "-8.6753", "lon_6d": "-49.567345", "altitude_ortometrica": 157.0}])
    ])
    assert r1["valido"] is False
    assert any("6 casas" in e for e in r1["erros"])

    # GMS (graus/minutos/segundos)
    r2 = socioambiental.validar_coordenadas_sirgas2000([
        _gleba_valida(vertices_sirgas2000=[{"lat_6d": "8°40'31\"S", "lon_6d": "49°34'02\"W", "altitude_ortometrica": 157.0}])
    ])
    assert r2["valido"] is False
    assert any("GMS" in e for e in r2["erros"])

    # Datum diferente de SIRGAS2000
    r3 = socioambiental.validar_coordenadas_sirgas2000([_gleba_valida(datum="WGS84")])
    assert r3["valido"] is False
    assert any("SIRGAS2000" in e for e in r3["erros"])

    # Sem altitude ortométrica
    r4 = socioambiental.validar_coordenadas_sirgas2000([
        _gleba_valida(vertices_sirgas2000=[{"lat_6d": "-8.675342", "lon_6d": "-49.567345"}])
    ])
    assert r4["valido"] is False
    assert any("ortométrica" in e.lower() for e in r4["erros"])

    # Sem shapefile (.shp)
    r5 = socioambiental.validar_coordenadas_sirgas2000([
        _gleba_valida(shapefile_url="", shapefile_arquivos=[])
    ])
    assert r5["valido"] is False
    assert any(".shp" in e.lower() for e in r5["erros"])


# ---------------------------------------------------------------------------
# 8. Bloco opt-in 7 pilares ASG (NP 415)
# ---------------------------------------------------------------------------

def test_formulario_asg_opt_in_7_pilares():
    inativo = socioambiental.avaliar_formulario_asg(None)
    assert inativo["ativo"] is False

    ok = socioambiental.avaliar_formulario_asg(_asg_completo())
    assert ok["ativo"] is True
    assert ok["total_pilares"] == 7
    assert ok["score_aderencia_pct"] == 100.0
    assert ok["bloqueios"] == []

    critico = socioambiental.avaliar_formulario_asg(_asg_completo(
        bioma="amazonia_floresta",
        reserva_legal_pct=50.0,  # abaixo de 80%
        autuacoes_ambientais_2_anos=True,
        autuacoes_ambientais_regularizadas=False,
        avaliacao_risco_climatico=False,
        codigo_etica_anticorrupcao=False,
    ))
    assert any("Reserva Legal" in b for b in critico["bloqueios"])
    assert any("Autuações" in b for b in critico["bloqueios"])
    assert any("risco climático" in a.lower() for a in critico["alertas"])
    assert any("Código de Ética" in a for a in critico["alertas"])


# ---------------------------------------------------------------------------
# 9. Integração E2E: Pre-check + Documents + Pacote ZIP + Credit Review + API
# ---------------------------------------------------------------------------

def test_e2e_documents_pacote_credit_review_e_api():
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_VALIDO, municipio="Palmas", uf="TO")
    inp.socioambiental = {
        "tipo_imovel": "rural",
        "embargos_conhecidos": False,
        "consta_lista_suja": False,
        "sobreposicao_territorial": False,
        "possui_car": True,
        "car_numero": "TO-1721000-ABCD",
        "coproprietarios_car": [
            {"nome": "João da Silva", "cpf_cnpj": "12345678909", "cadastrado_basa_ambiental": True, "assinou_lgpd": True},
        ],
        "lgpd_4_assinaturas_ok": True,
        "protocolo_basa_ambiental": {
            "numero": "BASA-AMB-2026-999",
            "data_emissao": "2026-08-01",  # > 90 dias em 2026-11-22 -> vencido
            "status": "CONFORME",
            "vegetacao_densa_acima_05ha": True,
        },
        "data_referencia": "2026-11-22",
        "glebas": [_gleba_valida()],
        "formulario_asg": _asg_completo(),
    }

    res = FinancialViabilityDAG(inp).evaluate()

    # HTML Projeto Definitivo preserva Seção 26 Auditoria do Grafo e adiciona Seção 31
    html_def = documents.render_projeto_definitivo(res, inp)
    assert '<h2><span class="sec-num">26.</span> Auditoria do Grafo</h2>' in html_def
    assert "Conformidade BASA Ambiental, Geodésia SIRGAS2000 e ASG" in html_def
    assert "BASA-AMB-2026-999" in html_def
    assert "SIRGAS2000" in html_def

    # PDF Definitivo <= 3 MB e inclui bloco socioambiental
    pdf_bytes = documents.render_pdf(res, inp, definitivo=True)
    assert len(pdf_bytes) <= 3 * 1024 * 1024

    # Payload e-FNO inclui conformidade_socioambiental_basa
    efno = documents.generate_efno_payload(res, inp)
    assert "conformidade_socioambiental_basa" in efno
    conf = efno["conformidade_socioambiental_basa"]["conformidade_basa_2026"]
    assert conf["protocolo_basa_ambiental"]["vencido"] is True
    assert conf["vegetacao_densa"]["bloqueado"] is True
    assert conf["geodesia_sirgas2000"]["valido"] is True
    assert conf["formulario_asg"]["ativo"] is True

    # ZIP pacote valida PDFs <= 3 MB no MANIFESTO.md e renderiza Pre_Check_Socioambiental.md
    zbytes = export_pacote.build_pacote_zip(res, inp)
    zf = zipfile.ZipFile(io.BytesIO(zbytes))
    manifesto = zf.read("MANIFESTO.md").decode("utf-8")
    assert "CONFORME (<= 3 MB)" in manifesto
    precheck_md = zf.read("04_LICENCIAMENTO/Pre_Check_Socioambiental.md").decode("utf-8")
    assert "SIRGAS2000" in precheck_md
    assert "Formulário ASG (NP 415 — 7 Pilares)" in precheck_md

    # Credit Review trava quando protocolo > 90d ou vegetação > 0,5 ha
    rev = credit_review.build_credit_review(res, inp)
    assert rev["parecer"] == credit_review.PARECER_TRAVAR
    assert any("BASA Ambiental" in b["item"] for b in rev["bloqueadores"])

    # API /projects/socioambiental-pre-check
    client = TestClient(app)
    r = client.post(
        "/projects/socioambiental-pre-check",
        json={"inputs": {"socioambiental": inp.socioambiental}},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["conformidade_basa_2026"]["geodesia_sirgas2000"]["valido"] is True
    assert body["conformidade_basa_2026"]["formulario_asg"]["total_pilares"] == 7
