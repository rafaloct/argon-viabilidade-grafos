"""FILA-SOCIO-01 — Pré-check de enquadramento Grupo Econômico / Cooperativas
(ROB/RABAP): regras determinísticas com saída conformidade + evidência.

Casos conforme / não-conforme / pendente / nao_se_aplica sobre as 5 regras:
GRUPO_ECONOMICO (>=10% ou ingerência), COOPERATIVA_70 (regra dos 70% +
contaminação por 1 associado Grande), CONDOMINIO_MAIOR_RBA,
RABAP_REDUTOR_50 (6 atividades elegíveis) e RBA_ULTIMO_EXERCICIO
(finalidades de histórico). O critério ``GRUPOS_RABAP`` agrega o pior
status e o bloco ``enquadramento_grupos_rabap`` carrega a evidência e o
enquadramento calculado pelo mesmo motor oficial (src/legal.py).
"""

import pytest

from src import credit_review, socioambiental
from src.socioambiental import (
    avaliar_enquadramento_grupos_rabap,
    build_pre_check_socioambiental,
    render_socioambiental_md,
)


def _crit(packet, codigo="GRUPOS_RABAP"):
    for c in packet["criterios"]:
        if c["codigo"] == codigo:
            return c
    raise AssertionError(f"critério {codigo} ausente")


def _status(packet, codigo="GRUPOS_RABAP"):
    return _crit(packet, codigo)["status"]


def _regra(bloco, codigo):
    for r in bloco["regras"]:
        if r["codigo"] == codigo:
            return r
    raise AssertionError(f"regra {codigo} ausente")


# ---------------------------------------------------------------------------
# Defaults honestos
# ---------------------------------------------------------------------------

def test_payload_vazio_criterio_pendente_sem_ok():
    bloco = avaliar_enquadramento_grupos_rabap({})
    assert bloco["informado"] is False
    assert bloco["status_criterio"] == "pendente"
    assert bloco["enquadramento_calculado"] is None
    statuses = {r["status"] for r in bloco["regras"]}
    assert statuses <= {"pendente", "nao_se_aplica"}
    assert bloco["pendencias"]


def test_tipo_individual_sem_vinculos_nao_se_aplica():
    """MVPS default (asdict): INDIVIDUAL sem nenhum campo de grupo declarado
    → regra de consolidação não se aplica (não confunde com 'esquecido')."""
    bloco = avaliar_enquadramento_grupos_rabap({"tipo_entidade_rural": "INDIVIDUAL"})
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "nao_se_aplica"
    assert _regra(bloco, "COOPERATIVA_70")["status"] == "nao_se_aplica"
    assert _regra(bloco, "CONDOMINIO_MAIOR_RBA")["status"] == "nao_se_aplica"
    assert bloco["status_criterio"] == "nao_se_aplica"


def test_tipo_invalido_nao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({"tipo_entidade_rural": "galpao"})
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "nao_conforme"
    assert bloco["status_criterio"] == "atencao"
    assert bloco["nao_conformidades"]


# ---------------------------------------------------------------------------
# R1 — Grupo Econômico
# ---------------------------------------------------------------------------

def test_grupo_coligada_qualificada_conforme_e_reenquadra():
    packet = build_pre_check_socioambiental({
        "tipo_entidade_rural": "INDIVIDUAL",
        "rob_ano1_rs": 200_000.0,
        "empresas_grupo_economico": [
            {"razao_social": "Holding X", "cnpj": "11.111.111/0001-11",
             "pct_participacao": 30.0, "rob_anual_rs": 5_000_000.0},
            {"razao_social": "Minor Y", "pct_participacao": 5.0,
             "rob_anual_rs": 9_999_999.0},
        ],
    })
    bloco = packet["enquadramento_grupos_rabap"]
    r1 = _regra(bloco, "GRUPO_ECONOMICO")
    assert r1["status"] == "conforme"
    assert r1["evidencia"]["qualificadas_qtd"] == 1
    assert r1["evidencia"]["desconsideradas_qtd"] == 1
    assert r1["evidencia"]["rob_coligadas_qualificadas_rs"] == 5_000_000.0
    # ROB 200k + coligada 5M → enquadramento por grupo em 5,2M (PEQUENO_MEDIO)
    enq = bloco["enquadramento_calculado"]
    assert enq["porte_fno_codigo"] == "PEQUENO_MEDIO"
    assert enq["criterio_determinante"] == "GRUPO_ECONOMICO"
    assert enq["reenquadrado"] is True
    assert _status(packet) == "ok"


def test_grupo_coligada_qualificada_sem_rob_nao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "empresas_grupo_economico": [
            {"razao_social": "Coligada S/ROB", "pct_participacao": 40.0},
        ],
    })
    r1 = _regra(bloco, "GRUPO_ECONOMICO")
    assert r1["status"] == "nao_conforme"
    assert "Coligada S/ROB" in r1["detalhe"]
    assert bloco["nao_conformidades"]
    assert bloco["status_criterio"] == "atencao"


def test_grupo_ingerencia_qualifica_abaixo_de_10pct():
    """Ingerência qualifica mesmo com participação < 10%."""
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "empresas_grupo_economico": [
            {"razao_social": "Administra Z", "pct_participacao": 3.0,
             "ingerencia": True, "rob_anual_rs": 700_000.0},
        ],
    })
    r1 = _regra(bloco, "GRUPO_ECONOMICO")
    assert r1["status"] == "conforme"
    assert r1["evidencia"]["qualificadas_qtd"] == 1


def test_grupo_rob_consolidada_direta_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "rob_grupo_economico_rs": 8_500_000.0,
    })
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "conforme"


def test_declarou_grupo_sem_dados_nao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "socioambiental": {"possui_empresas_coligadas": True},
    })
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "nao_conforme"
    assert bloco["nao_conformidades"]


def test_declaracao_negativa_grupo_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "socioambiental": {"possui_empresas_coligadas": False},
    })
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "conforme"
    assert _regra(bloco, "GRUPO_ECONOMICO")["evidencia"]["declaracao_negativa"]
    assert bloco["status_criterio"] == "ok"


def test_contradicao_sem_grupo_mas_listou_alerta():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "empresas_grupo_economico": [
            {"razao_social": "X", "pct_participacao": 20, "rob_anual_rs": 100},
        ],
        "socioambiental": {"sem_vinculos_grupo_economico": True},
    })
    assert _regra(bloco, "GRUPO_ECONOMICO")["status"] == "conforme"
    assert any("Contradição" in a for a in bloco["alertas"])


# ---------------------------------------------------------------------------
# R2 — Cooperativa / associação rural (regra dos 70%)
# ---------------------------------------------------------------------------

def test_cooperativa_70pct_mini_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "COOPERATIVA",
        "rob_ano1_rs": 300_000.0,
        "quadro_associados_portes": {"MINI_MICRO": 7, "PEQUENO": 3},
    })
    r2 = _regra(bloco, "COOPERATIVA_70")
    assert r2["status"] == "conforme"
    assert r2["evidencia"]["porte_codigo"] == "MINI_MICRO"
    assert r2["evidencia"]["total_associados_ativos"] == 10
    assert bloco["status_criterio"] == "ok"
    assert bloco["enquadramento_calculado"]["criterio_determinante"] == "COOPERATIVA_REGRA_70"


def test_cooperativa_contaminada_por_grande_alerta():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "COOPERATIVA",
        "rob_ano1_rs": 80_000.0,
        "quadro_associados_portes": {"MINI_MICRO": 9, "GRANDE": 1},
    })
    r2 = _regra(bloco, "COOPERATIVA_70")
    assert r2["status"] == "conforme"
    assert r2["evidencia"]["porte_codigo"] == "GRANDE"
    enq = bloco["enquadramento_calculado"]
    assert enq["porte_fno_codigo"] == "GRANDE"
    assert enq["criterio_determinante"] == "COOPERATIVA_CONTAMINACAO_GRANDE"
    assert any("Contaminação" in a for a in bloco["alertas"])


def test_cooperativa_sem_quadro_pendente():
    bloco = avaliar_enquadramento_grupos_rabap({"tipo_entidade_rural": "COOPERATIVA"})
    r2 = _regra(bloco, "COOPERATIVA_70")
    assert r2["status"] == "pendente"
    assert bloco["pendencias"]
    assert bloco["status_criterio"] == "pendente"


def test_cooperativa_quadro_vazio_pendente():
    """{} (default MVPS) = não informado → pendente, não nao_conforme."""
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "ASSOCIACAO",
        "quadro_associados_portes": {},
    })
    assert _regra(bloco, "COOPERATIVA_70")["status"] == "pendente"


def test_cooperativa_quadro_invalido_nao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "COOPERATIVA",
        "quadro_associados_portes": {"porte_desconhecido": 5},
    })
    assert _regra(bloco, "COOPERATIVA_70")["status"] == "nao_conforme"
    assert bloco["nao_conformidades"]


def test_quadro_com_tipo_nao_coletivo_alerta_inconsistencia():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "quadro_associados_portes": {"MINI_MICRO": 5},
    })
    assert _regra(bloco, "COOPERATIVA_70")["status"] == "nao_se_aplica"
    assert any("regra dos 70%" in a for a in bloco["alertas"])


# ---------------------------------------------------------------------------
# R3 — Condomínio / parceria rural (maior RBA)
# ---------------------------------------------------------------------------

def test_condominio_maior_rba_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "CONDOMINIO",
        "rob_ano1_rs": 100_000.0,
        "condominos_rba_rs": [100_000.0, 500_000.0, 250_000.0],
    })
    r3 = _regra(bloco, "CONDOMINIO_MAIOR_RBA")
    assert r3["status"] == "conforme"
    assert r3["evidencia"]["maior_rba_rs"] == 500_000.0
    enq = bloco["enquadramento_calculado"]
    assert enq["porte_fno_codigo"] == "PEQUENO"  # 500k > 360k
    assert enq["criterio_determinante"] == "CONDOMINIO_MAIOR_RBA"


def test_condominio_sem_rbas_pendente():
    bloco = avaliar_enquadramento_grupos_rabap({"tipo_entidade_rural": "PARCERIA"})
    assert _regra(bloco, "CONDOMINIO_MAIOR_RBA")["status"] == "pendente"
    assert bloco["status_criterio"] == "pendente"


def test_condominos_com_tipo_individual_alerta_inconsistencia():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "condominos_rba_rs": [100_000.0],
    })
    assert _regra(bloco, "CONDOMINIO_MAIOR_RBA")["status"] == "nao_se_aplica"
    assert any("maior RBA" in a for a in bloco["alertas"])


# ---------------------------------------------------------------------------
# R4 — Redutor de 50% do RABAP
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("atividade", [
    "pecuaria_leiteira", "PECUARIA_LEITEIRA", "avicultura_nao_integrada",
    "olericultura", "suinocultura", "piscicultura",
])
def test_rabap_atividade_elegivel_conforme(atividade):
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "atividade_rural_rabap": atividade,
        "rob_ano1_rs": 400_000.0,
    })
    r4 = _regra(bloco, "RABAP_REDUTOR_50")
    assert r4["status"] == "conforme"
    rabap = bloco["enquadramento_calculado"]["rabap_rural"]
    assert rabap["redutor_50_aplicado"] is True
    assert rabap["rabap_ajustada_rs"] == 200_000.0
    assert bloco["enquadramento_calculado"]["criterio_determinante"] == "RABAP_REDUTOR_50"


def test_rabap_flag_atividade_nao_elegivel_nao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "atividade_rural_redutor_50": True,
        "atividade_rural_rabap": "soja",
    })
    r4 = _regra(bloco, "RABAP_REDUTOR_50")
    assert r4["status"] == "nao_conforme"
    assert "soja" in r4["detalhe"]
    assert bloco["nao_conformidades"]
    assert bloco["status_criterio"] == "atencao"


def test_rabap_flag_sem_atividade_pendente():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "atividade_rural_redutor_50": True,
    })
    assert _regra(bloco, "RABAP_REDUTOR_50")["status"] == "pendente"


def test_rabap_atividade_nao_elegivel_sem_flag_nao_se_aplica():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "atividade_rural_rabap": "cafeicultura",
    })
    assert _regra(bloco, "RABAP_REDUTOR_50")["status"] == "nao_se_aplica"


def test_rabap_sem_contexto_rural_nao_se_aplica():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL", "setor": "INDUSTRIA",
    })
    assert _regra(bloco, "RABAP_REDUTOR_50")["status"] == "nao_se_aplica"
    assert bloco["modo_rural_rabap"] is False


# ---------------------------------------------------------------------------
# R5 — RBA do último exercício (finalidades de histórico)
# ---------------------------------------------------------------------------

def test_rba_ultimo_ampliacao_conforme():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "finalidade_projeto_rural": "AMPLIACAO",
        "rba_ultimo_exercicio_rs": 900_000.0,
        "rob_ano1_rs": 50_000.0,
    })
    r5 = _regra(bloco, "RBA_ULTIMO_EXERCICIO")
    assert r5["status"] == "conforme"
    rabap = bloco["enquadramento_calculado"]["rabap_rural"]
    assert rabap["usou_rba_ultimo_exercicio"] is True
    assert rabap["rabap_bruta_rs"] == 900_000.0


@pytest.mark.parametrize("finalidade", ["AMPLIACAO", "MODERNIZACAO", "REFORMA"])
def test_rba_ultimo_ausente_finalidade_historica_pendente(finalidade):
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "finalidade_projeto_rural": finalidade,
    })
    assert _regra(bloco, "RBA_ULTIMO_EXERCICIO")["status"] == "pendente"


def test_rba_ultimo_implantacao_nao_se_aplica_e_alerta():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "setor": "AGROPECUARIA",
        "finalidade_projeto_rural": "IMPLANTACAO",
        "rba_ultimo_exercicio_rs": 500_000.0,
    })
    assert _regra(bloco, "RBA_ULTIMO_EXERCICIO")["status"] == "nao_se_aplica"
    assert any("IMPLANTACAO" in a for a in bloco["alertas"])


# ---------------------------------------------------------------------------
# Enquadramento calculado + ROB base
# ---------------------------------------------------------------------------

def test_rob_base_fallback_capacidade_x_preco():
    """Payload persistido (asdict MVPS) deriva ROB base de capacidade×preço."""
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "capacidade_instalada_anual_kg": 2_000_000.0,
        "preco_venda_principal_kg": 2.20,
    })
    assert bloco["rob_base_rs"] == 4_400_000.0
    assert bloco["rob_base_fonte"] == "capacidade_x_preco_estimativa"
    assert bloco["enquadramento_calculado"]["porte_fno_codigo"] == "PEQUENO"


def test_rob_base_informada_prevalece():
    bloco = avaliar_enquadramento_grupos_rabap({
        "tipo_entidade_rural": "INDIVIDUAL",
        "rob_ano1_rs": 123_000.0,
        "capacidade_instalada_anual_kg": 2_000_000.0,
        "preco_venda_principal_kg": 2.20,
    })
    assert bloco["rob_base_rs"] == 123_000.0
    assert bloco["rob_base_fonte"] == "rob_ano1_rs"


def test_sem_rob_enquadramento_none():
    bloco = avaliar_enquadramento_grupos_rabap({"tipo_entidade_rural": "COOPERATIVA"})
    assert bloco["rob_base_rs"] is None
    assert bloco["enquadramento_calculado"] is None


# ---------------------------------------------------------------------------
# Integração no packet + documentos + MD + credit_review
# ---------------------------------------------------------------------------

def test_packet_carrega_bloco_e_criterio():
    packet = build_pre_check_socioambiental({
        "tipo_entidade_rural": "COOPERATIVA",
        "quadro_associados_portes": {"MINI_MICRO": 8, "PEQUENO": 2},
        "rob_ano1_rs": 300_000.0,
    })
    assert _status(packet) == "ok"
    bloco = packet["enquadramento_grupos_rabap"]
    assert bloco["informado"] is True
    assert {r["codigo"] for r in bloco["regras"]} == {
        "GRUPO_ECONOMICO", "COOPERATIVA_70", "CONDOMINIO_MAIOR_RBA",
        "RABAP_REDUTOR_50", "RBA_ULTIMO_EXERCICIO",
    }
    assert bloco["fonte_normativa"]
    docs = {d.get("criterio") for d in packet["documentos_referenciados"]}
    assert "GRUPOS_RABAP" in docs


def test_render_md_secao_grupos():
    packet = build_pre_check_socioambiental({
        "tipo_entidade_rural": "COOPERATIVA",
        "quadro_associados_portes": {"MINI_MICRO": 8, "GRANDE": 1},
        "rob_ano1_rs": 80_000.0,
    })
    md = render_socioambiental_md(packet)
    assert "Enquadramento — Grupo Econômico / Cooperativas (ROB/RABAP)" in md
    assert "COOPERATIVA_70" in md
    assert "GRANDE" in md


def test_credit_review_propaga_nao_conformidade():
    """Não-conformidade de enquadramento vira verificação prioritária."""

    class _Inp:
        pass

    inp = _Inp()
    inp.socioambiental = {"possui_empresas_coligadas": True}
    # build direto do pacote para validar a passagem do bloco
    packet = build_pre_check_socioambiental({
        "socioambiental": {"possui_empresas_coligadas": True},
    })
    verifs = credit_review._build_verificacoes(
        {}, {}, {}, {}, {}, {}, socio_packet=packet,
    )
    assert any(
        "Enquadramento grupo/cooperativa" in v["item"] for v in verifs
    )


def test_deterministico():
    payload = {
        "tipo_entidade_rural": "COOPERATIVA",
        "quadro_associados_portes": {"MINI_MICRO": 7, "GRANDE": 1},
        "empresas_grupo_economico": [
            {"razao_social": "X", "pct_participacao": 15, "rob_anual_rs": 10},
        ],
        "setor": "AGROPECUARIA",
        "atividade_rural_rabap": "pecuaria_leiteira",
        "finalidade_projeto_rural": "AMPLIACAO",
        "rba_ultimo_exercicio_rs": 900_000.0,
        "rob_ano1_rs": 100_000.0,
    }
    a = avaliar_enquadramento_grupos_rabap(payload)
    b = avaliar_enquadramento_grupos_rabap(payload)
    assert a == b


@pytest.mark.parametrize("payload", [None, "abc", 42, [], {"socioambiental": "lixo"}])
def test_payload_malformado_degrada_honesto(payload):
    bloco = avaliar_enquadramento_grupos_rabap(payload)
    assert bloco["status_criterio"] in {"pendente", "atencao", "nao_se_aplica"}
    packet = build_pre_check_socioambiental(payload)
    assert _crit(packet)["status"] != "ok"
