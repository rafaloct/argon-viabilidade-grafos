"""Testes do motor de pré-check socioambiental (BASA Ambiental / CMN 4.327).

Contrato do plano M93: determinístico, sem I/O/rede; 11 critérios em três
classes (restritivo/condicional/informativo); status honesto —
``ok`` só com autodeclaração explícita e coerente, ausência de declaração
nunca vira ``ok``; gating rural/urbano; mapa CNAE→licenciamento conservador.
"""

import pytest

from src.socioambiental import (
    DISCLAIMER_PRE_CHECK,
    build_pre_check_socioambiental,
    render_socioambiental_md,
)


def _crit(packet, codigo):
    for c in packet["criterios"]:
        if c["codigo"] == codigo:
            return c
    raise AssertionError(f"critério {codigo} ausente")


def _status(packet, codigo):
    return _crit(packet, codigo)["status"]


def _rural_completo(**extra):
    decl = {
        "tipo_imovel": "rural",
        "embargos_conhecidos": False,
        "consta_lista_suja": False,
        "sobreposicao_territorial": False,
        "possui_car": True,
        "car_numero": "TO-1234567-ABCD.EF01.GH23.IJ45.KL67.MN89.OP01",
        "coordenadas_declaradas": True,
        "app_rl_regular": True,
        "usa_agua": True,
        "possui_outorga": True,
        "possui_licenca_ambiental": True,
        "possui_ctf": True,
        # FILA-SOCIO-01: declaração de enquadramento completa (entidade
        # individual + inexistência de vínculos de grupo declarada).
        "tipo_entidade_rural": "INDIVIDUAL",
        "possui_empresas_coligadas": False,
    }
    decl.update(extra)
    return {"municipio": "Palmas", "uf": "TO", "socioambiental": decl}


CODIGOS_ESPERADOS = [
    "EMBARGOS",
    "TRABALHO_ESCRAVO",
    "SOBREPOSICAO_TERRITORIAL",
    "CAR",
    "GEODESICAS",
    "LICENCA_AMBIENTAL",
    "APP_RL",
    "OUTORGA_AGUA",
    "CTF_IBAMA",
    "DISPENSA_DOCUMENTAL",
    "GRUPOS_RABAP",
]


# ---------------------------------------------------------------------------
# Estrutura e defaults honestos
# ---------------------------------------------------------------------------

def test_estrutura_11_criterios_na_ordem_do_plano():
    packet = build_pre_check_socioambiental({})
    assert [c["codigo"] for c in packet["criterios"]] == CODIGOS_ESPERADOS
    for c in packet["criterios"]:
        assert c["classe"] in ("restritivo", "condicional", "informativo")
        assert c["status"] in (
            "ok", "pendente", "atencao", "nao_verificado", "nao_se_aplica"
        )
        assert c["titulo"]
        assert c["detalhe"]
        assert c["onde_verificar"]
        assert c["fonte_legal"]
    assert set(packet["resumo"]) == {
        "restritivos_abertos", "condicionais_abertos", "informativos",
        "nao_se_aplica",
    }
    assert packet["derivado_de"]["tipo_imovel"] == "nao_declarado"
    assert packet["disclaimer"] == DISCLAIMER_PRE_CHECK


def test_classes_conforme_plano():
    packet = build_pre_check_socioambiental({})
    classes = {c["codigo"]: c["classe"] for c in packet["criterios"]}
    assert classes["EMBARGOS"] == "restritivo"
    assert classes["TRABALHO_ESCRAVO"] == "restritivo"
    assert classes["SOBREPOSICAO_TERRITORIAL"] == "restritivo"
    assert classes["CAR"] == "condicional"
    assert classes["GEODESICAS"] == "condicional"
    assert classes["LICENCA_AMBIENTAL"] == "condicional"
    assert classes["APP_RL"] == "condicional"
    assert classes["OUTORGA_AGUA"] == "condicional"
    assert classes["CTF_IBAMA"] == "condicional"
    assert classes["DISPENSA_DOCUMENTAL"] == "informativo"
    assert classes["GRUPOS_RABAP"] == "condicional"


def test_payload_vazio_nada_fabrica_ok():
    """Payload sem bloco socioambiental: nenhum 'ok' fabricado."""
    packet = build_pre_check_socioambiental({})
    assert all(c["status"] != "ok" for c in packet["criterios"])
    assert _status(packet, "EMBARGOS") == "nao_verificado"
    assert _status(packet, "TRABALHO_ESCRAVO") == "nao_verificado"
    # tipo_imovel não declarado → critérios rurais ficam pendentes
    for cod in ("SOBREPOSICAO_TERRITORIAL", "CAR", "GEODESICAS", "APP_RL"):
        assert _status(packet, cod) == "pendente"
    # atividade desconhecida → conservador: exige_provavel
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"
    assert _status(packet, "LICENCA_AMBIENTAL") == "pendente"
    assert _status(packet, "CTF_IBAMA") == "pendente"
    assert _status(packet, "OUTORGA_AGUA") == "pendente"
    assert _status(packet, "DISPENSA_DOCUMENTAL") == "nao_se_aplica"
    # FILA-SOCIO-01: sem declaração de enquadramento → pendente, nunca ok
    assert _status(packet, "GRUPOS_RABAP") == "pendente"


def test_resumo_payload_vazio():
    packet = build_pre_check_socioambiental({})
    r = packet["resumo"]
    # EMBARGOS, TRABALHO_ESCRAVO (nao_verificado) + SOBREPOSICAO (pendente)
    assert r["restritivos_abertos"] == 3
    # CAR, GEODESICAS, LICENCA, APP_RL, OUTORGA, CTF, GRUPOS_RABAP pendentes
    assert r["condicionais_abertos"] == 7
    assert r["informativos"] == 0
    assert r["nao_se_aplica"] == 1  # DISPENSA_DOCUMENTAL


# ---------------------------------------------------------------------------
# Gating rural/urbano
# ---------------------------------------------------------------------------

def test_gating_urbano_rurais_nao_se_aplica():
    packet = build_pre_check_socioambiental(
        {"socioambiental": {"tipo_imovel": "urbano"}}
    )
    for cod in ("SOBREPOSICAO_TERRITORIAL", "CAR", "GEODESICAS", "APP_RL"):
        assert _status(packet, cod) == "nao_se_aplica"
    # critérios sempre-on continuam verificáveis
    assert _status(packet, "EMBARGOS") == "nao_verificado"
    assert _status(packet, "TRABALHO_ESCRAVO") == "nao_verificado"
    assert packet["derivado_de"]["tipo_imovel"] == "urbano"
    assert packet["resumo"]["nao_se_aplica"] == 5  # 4 rurais + DISPENSA


def test_gating_sem_tipo_nao_pressupoe_rural():
    """Ausência de tipo_imovel não presume rural — rural-gated ficam pendentes."""
    packet = build_pre_check_socioambiental(
        {"socioambiental": {"possui_car": True, "car_numero": "TO-1"}}
    )
    assert _status(packet, "CAR") == "pendente"
    assert "tipo do imóvel" in _crit(packet, "CAR")["detalhe"].lower() or \
        "declar" in _crit(packet, "CAR")["detalhe"].lower()


def test_tipo_imovel_valor_invalido_vira_nao_declarado():
    packet = build_pre_check_socioambiental(
        {"socioambiental": {"tipo_imovel": "galpao"}}
    )
    assert packet["derivado_de"]["tipo_imovel"] == "nao_declarado"
    assert _status(packet, "CAR") == "pendente"


# ---------------------------------------------------------------------------
# Autodeclaração → ok / atencao (regra dura: só ok explícito)
# ---------------------------------------------------------------------------

def test_rural_completo_tudo_ok():
    packet = build_pre_check_socioambiental(_rural_completo())
    for cod in CODIGOS_ESPERADOS:
        if cod == "DISPENSA_DOCUMENTAL":
            continue  # informativo nao se aplica a atividade exige_provavel
        assert _status(packet, cod) == "ok", cod
    assert packet["resumo"]["restritivos_abertos"] == 0
    assert packet["resumo"]["condicionais_abertos"] == 0
    numero = _crit(packet, "CAR")["detalhe"]
    assert "TO-1234567" in numero


def test_embargos_conhecidos_true_vira_atencao():
    packet = build_pre_check_socioambiental(
        _rural_completo(embargos_conhecidos=True)
    )
    assert _status(packet, "EMBARGOS") == "atencao"
    assert packet["resumo"]["restritivos_abertos"] == 1


def test_lista_suja_true_vira_atencao():
    packet = build_pre_check_socioambiental(
        _rural_completo(consta_lista_suja=True)
    )
    assert _status(packet, "TRABALHO_ESCRAVO") == "atencao"


def test_sobreposicao_true_vira_atencao_rural():
    packet = build_pre_check_socioambiental(
        _rural_completo(sobreposicao_territorial=True)
    )
    assert _status(packet, "SOBREPOSICAO_TERRITORIAL") == "atencao"


def test_car_false_rural_pendente():
    packet = build_pre_check_socioambiental(_rural_completo(possui_car=False))
    assert _status(packet, "CAR") == "pendente"
    assert "SICAR" in _crit(packet, "CAR")["detalhe"].upper()


def test_app_rl_irregular_vira_atencao():
    packet = build_pre_check_socioambiental(
        _rural_completo(app_rl_regular=False)
    )
    assert _status(packet, "APP_RL") == "atencao"


def test_usa_agua_sem_outorga_pendente():
    packet = build_pre_check_socioambiental(
        _rural_completo(possui_outorga=False)
    )
    assert _status(packet, "OUTORGA_AGUA") == "pendente"


def test_sem_uso_agua_outorga_nao_se_aplica():
    packet = build_pre_check_socioambiental(_rural_completo(usa_agua=False))
    assert _status(packet, "OUTORGA_AGUA") == "nao_se_aplica"


def test_booleanos_em_string_sao_aceitos():
    packet = build_pre_check_socioambiental(
        {"socioambiental": {"tipo_imovel": "urbano",
                            "embargos_conhecidos": "nao"}}
    )
    assert _status(packet, "EMBARGOS") == "ok"


# ---------------------------------------------------------------------------
# Malformado → tratar como ausente
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bloco", ["rural", 123, ["a"], None, True])
def test_bloco_malformado_tratado_como_ausente(bloco):
    packet = build_pre_check_socioambiental({"socioambiental": bloco})
    assert packet["derivado_de"]["tipo_imovel"] == "nao_declarado"
    assert all(c["status"] != "ok" for c in packet["criterios"])


@pytest.mark.parametrize("payload", [None, "abc", 42, []])
def test_payload_malformado(payload):
    packet = build_pre_check_socioambiental(payload)
    assert [c["codigo"] for c in packet["criterios"]] == CODIGOS_ESPERADOS
    assert all(c["status"] != "ok" for c in packet["criterios"])


# ---------------------------------------------------------------------------
# Mapa atividade→licenciamento
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cnae", ["10.12-1", "10", "1041400", "20.74-2/00",
                                  "31.01-2/01", "CNAE 15"])
def test_cnae_manufatura_exige_provavel(cnae):
    packet = build_pre_check_socioambiental({"cnae_principal": cnae})
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


@pytest.mark.parametrize("cnae", ["47.11-0", "45", "4623100", "62.01-5/00",
                                  "85.99-6", "56.20-1/01"])
def test_cnae_baixo_impacto_possivel_dispensa(cnae):
    packet = build_pre_check_socioambiental({"cnae_principal": cnae})
    assert packet["derivado_de"]["atividade_licenciamento"] == "possivel_dispensa"


@pytest.mark.parametrize("cnae", ["abc", "", None, "99.00-0"])
def test_cnae_desconhecido_conservador(cnae):
    packet = build_pre_check_socioambiental({"cnae_principal": cnae})
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


def test_fallback_produto_keyword_exige():
    packet = build_pre_check_socioambiental(
        {"produto_principal": "Abate e desossa de bovinos — frigorífico"}
    )
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


def test_fallback_produto_laticinio_exige():
    packet = build_pre_check_socioambiental(
        {"produto_principal": "Laticínio — queijo coalho"}
    )
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


def test_fallback_setor_comercio_possivel_dispensa():
    packet = build_pre_check_socioambiental(
        {"setor": "COMERCIO", "produto_principal": "revenda de peças"}
    )
    assert packet["derivado_de"]["atividade_licenciamento"] == "possivel_dispensa"


def test_fallback_setor_servicos_possivel_dispensa():
    packet = build_pre_check_socioambiental({"setor": "SERVICOS"})
    assert packet["derivado_de"]["atividade_licenciamento"] == "possivel_dispensa"


def test_fallback_setor_industria_exige():
    packet = build_pre_check_socioambiental({"setor": "INDUSTRIA"})
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


def test_keyword_exige_vence_setor_comercio():
    """Produto industrial prevalece sobre setor comércio (conservador)."""
    packet = build_pre_check_socioambiental(
        {"setor": "COMERCIO", "produto_principal": "beneficiamento de caju"}
    )
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


def test_cnae_baixo_impacto_nao_esconde_produto_industrial():
    """CNAE de comércio + produto agroindustrial → exige_provavel.

    A divisão CNAE baixo-impacto não pode "furar" o conservadorismo: o
    texto cnae+produto+setor é sempre varrido por keywords de exigência.
    """
    packet = build_pre_check_socioambiental({
        "cnae_principal": "47.11-0",
        "produto_principal": "abate e desossa de bovinos",
    })
    assert packet["derivado_de"]["atividade_licenciamento"] == "exige_provavel"


# ---------------------------------------------------------------------------
# Licenciamento / CTF / dispensa coerentes com o mapa
# ---------------------------------------------------------------------------

def test_licenca_exige_provavel_sem_declaracao_pendente():
    packet = build_pre_check_socioambiental({"cnae_principal": "10.12-1"})
    c = _crit(packet, "LICENCA_AMBIENTAL")
    assert c["status"] == "pendente"
    assert "licenciamento" in c["detalhe"].lower()


def test_licenca_possivel_dispensa_ainda_pendente():
    packet = build_pre_check_socioambiental({"cnae_principal": "47.11-0"})
    c = _crit(packet, "LICENCA_AMBIENTAL")
    assert c["status"] == "pendente"
    assert "dispensa" in c["detalhe"].lower()


def test_licenca_declarada_ok_mesmo_baixo_impacto():
    packet = build_pre_check_socioambiental({
        "cnae_principal": "47.11-0",
        "socioambiental": {"possui_licenca_ambiental": True},
    })
    assert _status(packet, "LICENCA_AMBIENTAL") == "ok"


def test_ctf_nao_se_aplica_em_baixo_impacto():
    packet = build_pre_check_socioambiental({"cnae_principal": "47.11-0"})
    assert _status(packet, "CTF_IBAMA") == "nao_se_aplica"


def test_dispensa_documental_aplicavel_em_baixo_impacto():
    packet = build_pre_check_socioambiental({"cnae_principal": "47.11-0"})
    c = _crit(packet, "DISPENSA_DOCUMENTAL")
    assert c["classe"] == "informativo"
    assert c["status"] == "pendente"
    assert packet["resumo"]["informativos"] == 1


def test_links_oficiais_gov_br():
    packet = build_pre_check_socioambiental({})
    links = {c["codigo"]: c["onde_verificar"] for c in packet["criterios"]}
    assert "ibama.gov.br" in links["EMBARGOS"]
    assert "gov.br" in links["TRABALHO_ESCRAVO"]
    assert "car.gov.br" in links["CAR"]
    assert "naturatins" in links["LICENCA_AMBIENTAL"].lower() or \
        "gov.br" in links["LICENCA_AMBIENTAL"]
    assert "incra" in links["GEODESICAS"].lower() or \
        "sigef" in links["GEODESICAS"].lower()


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

def test_render_md_contem_disclaimer_e_criterios():
    packet = build_pre_check_socioambiental(_rural_completo())
    md = render_socioambiental_md(packet)
    assert "PRÉ-CHECK" in md.upper() or "PRÉ-CHECKLIST" in md.upper()
    assert "EMBARGOS" in md
    assert "TRABALHO_ESCRAVO" in md
    assert "CAR" in md
    assert DISCLAIMER_PRE_CHECK in md
    assert "não substitui" in md.lower()


def test_render_md_packet_vazio_nao_quebra():
    md = render_socioambiental_md({})
    assert DISCLAIMER_PRE_CHECK in md
    md_none = render_socioambiental_md(None)
    assert DISCLAIMER_PRE_CHECK in md_none


def test_render_md_marca_status():
    packet = build_pre_check_socioambiental({})
    md = render_socioambiental_md(packet)
    assert "nao_verificado" in md
    assert "pendente" in md


# ---------------------------------------------------------------------------
# Reconciliação resumo↔criterios
# ---------------------------------------------------------------------------

def test_resumo_reconcilia_com_criterios():
    """As somas do resumo devem bater exatamente com a lista de critérios."""
    packet = build_pre_check_socioambiental(
        _rural_completo(embargos_conhecidos=True, possui_car=False)
    )
    abertos = {"pendente", "atencao", "nao_verificado"}
    criterios = packet["criterios"]
    r = packet["resumo"]
    assert r["restritivos_abertos"] == sum(
        1 for c in criterios
        if c["classe"] == "restritivo" and c["status"] in abertos
    )
    assert r["condicionais_abertos"] == sum(
        1 for c in criterios
        if c["classe"] == "condicional" and c["status"] in abertos
    )
    assert r["informativos"] == sum(
        1 for c in criterios
        if c["classe"] == "informativo" and c["status"] != "nao_se_aplica"
    )
    assert r["nao_se_aplica"] == sum(
        1 for c in criterios if c["status"] == "nao_se_aplica"
    )


# ---------------------------------------------------------------------------
# Determinismo
# ---------------------------------------------------------------------------

def test_deterministico():
    a = build_pre_check_socioambiental(_rural_completo())
    b = build_pre_check_socioambiental(_rural_completo())
    assert a == b
