"""Testes da camada opt-in de depreciação IN RFB nº 1.700/2017 (Anexo III).

Invariante: metodo_depreciacao="agregado_legado" (default) não altera
nenhum valor do resultado — o bloco "depreciacao_in1700" nem é emitido e
o Golden Master certificado (VPL R$ 354.310,08 / TIR 40,25% / payback
2,92) permanece intacto.

Aceite da fila: a depreciação mensal confere com o cálculo manual
(valor × taxa / 12) e o pro-rata respeita o mês de entrada em operação.
"""

import pytest

from src import depreciacao_in1700 as in1700
from src import presets_to
from src.engine import (
    FinancialViabilityDAG,
    MinimumViableProjectInputs,
)

GOLDEN = {"vpl": 354310.08, "tir": 40.25, "payback": 2.92}


def _evaluate(**kwargs):
    return FinancialViabilityDAG(MinimumViableProjectInputs(**kwargs)).evaluate()


# -----------------------------------------------------------------------------
# Tabela versionada — integridade das classes exigidas pela tarefa
# -----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "classe,taxa,vida",
    [
        ("edificacoes", 0.04, 25),
        ("instalacoes", 0.10, 10),
        ("moveis_utensilios", 0.10, 10),
        ("maquinas_equipamentos", 0.10, 10),
        ("maquinas_equipamentos_quimica", 0.20, 5),
        ("informatica_ti", 0.20, 5),
        ("veiculos_passageiros", 0.20, 5),
        ("veiculos_carga", 0.25, 4),
        ("tratores", 0.25, 4),
        ("onibus", 0.25, 4),
        ("motocicletas", 0.25, 4),
        ("veiculos_uso_especial", 0.25, 4),
        ("veiculos_internos", 0.10, 10),
        ("maquinas_movimentacao_carga", 0.10, 10),
        ("maquinas_construcao", 0.25, 4),
        ("aves_producao", 0.50, 2),
        ("animais_producao", 0.20, 5),
        ("terreno", 0.0, None),
        ("pre_operacional", 0.0, None),
    ],
)
def test_tabela_versionada_classes_e_taxas(classe, taxa, vida):
    cfg = in1700.CLASSES_DEPRECIACAO[classe]
    assert cfg["taxa_anual"] == pytest.approx(taxa)
    assert cfg["vida_util_anos"] == vida
    assert cfg["referencia"]
    assert in1700.DEPRECIACAO_TABELA_VERSAO
    assert "1.700/2017" in in1700.DEPRECIACAO_FONTE


def test_coef_turnos_rir323():
    assert in1700.COEF_TURNOS_8H == {1: 1.0, 2: 1.5, 3: 2.0}
    assert in1700.coef_turnos_valido(2) == 1.5
    assert in1700.coef_turnos_valido(3) == 2.0
    # Fora de {1,2,3} → conservador: sem aceleração indevida.
    assert in1700.coef_turnos_valido(4) == 1.0
    assert in1700.coef_turnos_valido("x") == 1.0


# -----------------------------------------------------------------------------
# Aceite central: quota mensal confere o cálculo manual + pro-rata
# -----------------------------------------------------------------------------

def test_quota_mensal_calculo_manual():
    # Máquina de R$ 120.000 a 10% a.a. → R$ 12.000/ano → R$ 1.000/mês.
    assert in1700.quota_mensal(120_000.0, "maquinas_equipamentos") == pytest.approx(1_000.0)
    # Caminhão de R$ 200.000 a 25% a.a. → R$ 50.000/ano → R$ 4.166,67/mês.
    assert in1700.quota_mensal(200_000.0, "veiculos_carga") == pytest.approx(4_166.6667, abs=1e-3)
    # Aves de R$ 12.000 a 50% a.a. → R$ 6.000/ano → R$ 500/mês.
    assert in1700.quota_mensal(12_000.0, "aves_producao") == pytest.approx(500.0)
    # Edificação de R$ 500.000 a 4% a.a. → R$ 20.000/ano → R$ 1.666,67/mês.
    assert in1700.quota_mensal(500_000.0, "edificacoes") == pytest.approx(1_666.6667, abs=1e-3)
    # Terreno nunca deprecia.
    assert in1700.quota_mensal(80_000.0, "terreno") == 0.0


def test_serie_anual_prorata_mes7():
    # Entrada em operação no mês 7 do Ano 1 → 6 quotas no Ano 1, 12 nos demais.
    s = in1700.serie_anual_item(120_000.0, "maquinas_equipamentos", mes_inicio_operacao=7, n_years=6)
    assert s[0] == pytest.approx(6_000.0)
    for x in s[1:]:
        assert x == pytest.approx(12_000.0)


def test_serie_anual_prorata_mes1_e_mes12():
    # mês 1 → ano cheio; mês 12 → uma única quota no Ano 1.
    s1 = in1700.serie_anual_item(120_000.0, "maquinas_equipamentos", 1, 6)
    assert s1[0] == pytest.approx(12_000.0)
    s12 = in1700.serie_anual_item(120_000.0, "maquinas_equipamentos", 12, 6)
    assert s12[0] == pytest.approx(1_000.0)
    assert s12[1] == pytest.approx(12_000.0)


def test_vida_util_aves_para_no_mes24():
    # Aves (2 anos): quota de R$ 500/mês para no 24º mês — Ano 3 em diante = 0.
    s = in1700.serie_anual_item(12_000.0, "aves_producao", 1, 6)
    assert s[0] == pytest.approx(6_000.0)
    assert s[1] == pytest.approx(6_000.0)
    assert s[2:] == [0.0, 0.0, 0.0, 0.0]
    assert sum(s) == pytest.approx(12_000.0)


def test_prorata_respingo_no_ano_seguinte():
    # Caminhão (4 anos) entrando no mês 7: 6 quotas no A1, 12 no A2/A3/A4
    # e as 6 restantes no A5 — total exato da base, nunca excede o valor.
    s = in1700.serie_anual_item(200_000.0, "veiculos_carga", 7, 6)
    assert s[0] == pytest.approx(25_000.0)
    assert s[1:4] == [pytest.approx(50_000.0)] * 3
    assert s[4] == pytest.approx(25_000.0)
    assert s[5] == 0.0
    assert sum(s) == pytest.approx(200_000.0)


def test_turnos_aceleram_taxa_e_encurtam_vida():
    # Máquina (10 anos) em 2 turnos: quota ×1,5 → vida efetiva 80 meses
    # (6 anos × R$ 18.000 + 8 meses × R$ 1.500 no Ano 7).
    s = in1700.serie_anual_item(120_000.0, "maquinas_equipamentos", 1, 8, coef_turnos=1.5)
    assert s[0] == pytest.approx(18_000.0)
    assert s[5] == pytest.approx(18_000.0)
    assert s[6] == pytest.approx(12_000.0)
    assert s[7] == 0.0
    assert sum(s) == pytest.approx(120_000.0)


def test_cronograma_mensal_residual_e_corte():
    linhas = in1700.cronograma_mensal_item(12_000.0, "aves_producao", 7, 36)
    assert len(linhas) == 36
    assert linhas[0]["depreciacao_mensal_rs"] == 0.0      # antes da entrada
    assert linhas[6]["depreciacao_mensal_rs"] == 500.0    # mês 7 (início)
    assert linhas[29]["depreciacao_mensal_rs"] == 500.0   # último mês da vida útil
    assert linhas[30]["depreciacao_mensal_rs"] == 0.0     # vida útil esgotada
    assert linhas[30]["valor_residual_rs"] == 0.0
    assert sum(l["depreciacao_mensal_rs"] for l in linhas) == pytest.approx(12_000.0)


# -----------------------------------------------------------------------------
# Classificação item → classe (mapeamento capex_extract / presets TO)
# -----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "categoria,descricao,esperada",
    [
        ("veiculo", "Caminhão baú refrigerado 3/4", "veiculos_carga"),
        ("veiculo", "Caminhonete pickup cabine dupla", "veiculos_carga"),
        ("veiculo", "Trator agrícola 75cv", "tratores"),
        ("veiculo", "Automóvel de passeio", "veiculos_passageiros"),
        ("veiculo", "Motocicleta 150cc", "motocicletas"),
        ("veiculo", "Caminhão guindaste munck", "veiculos_uso_especial"),
        ("maquinas_equipamentos", "Computador + servidor local", "informatica_ti"),
        ("maquinas_equipamentos", "Empilhadeira elétrica 2t", "maquinas_movimentacao_carga"),
        ("maquinas_equipamentos", "Galinhas poedeiras lote 5.000", "aves_producao"),
        ("maquinas_equipamentos", "Vacas leiteiras em lactação", "animais_producao"),
        ("obras_civis", "Galpão industrial 400m²", "edificacoes"),
        ("instalacoes", "Instalação elétrica trifásica", "instalacoes"),
        ("terreno", "Lote gleba 12", "terreno"),
        ("ensaios_operacionais", "Comissionamento linha", "pre_operacional"),
        ("categoria_estranha", "bem diverso", "outros_bens"),
    ],
)
def test_classificacao_item_para_classe(categoria, descricao, esperada):
    classe, _fb = in1700.classificar_item(categoria, descricao)
    assert classe == esperada


def test_classe_explicita_override():
    classe, fb = in1700.classificar_item("veiculo", "carro utilitário", "tratores")
    assert classe == "tratores" and fb is False
    # Classe desconhecida → residual sinalizado.
    classe, fb = in1700.classificar_item("veiculo", "carro", "classe_fantasma")
    assert classe == "outros_bens" and fb is True


def test_industria_quimica_nota2():
    # Máquinas e instalações → 20%/5 anos; edificações e veículos não migram.
    assert in1700.classificar_item("maquinas_equipamentos", "reator inox", industria_quimica=True)[0] == "maquinas_equipamentos_quimica"
    assert in1700.classificar_item("instalacoes", "tubulação vapor", industria_quimica=True)[0] == "maquinas_equipamentos_quimica"
    assert in1700.classificar_item("obras_civis", "galpão", industria_quimica=True)[0] == "edificacoes"
    assert in1700.classificar_item("veiculo", "caminhão", industria_quimica=True)[0] == "veiculos_carga"


# -----------------------------------------------------------------------------
# Engine — opt-in produz bloco consultivo + série correta; default intocado
# -----------------------------------------------------------------------------

def test_default_golden_master_intacto_sem_bloco():
    res = _evaluate()
    ind = res["indicadores_viabilidade"]
    assert ind["vpl_liquido_12aa_rs"] == GOLDEN["vpl"]
    assert ind["tir_interna_6_anos_pct"] == GOLDEN["tir"]
    assert ind["payback_descontado_anos"] == GOLDEN["payback"]
    assert "depreciacao_in1700" not in res
    assert res["auditoria_grafo"]["depreciacao_metodo"] == "agregado_legado"


def test_in1700_caso_base_reconcilia_com_agregado_mes1():
    # Com os campos agregados do caso-base (obras 4% + máquinas 10% + móveis
    # 10%; veículo/instalações/montagem = 0) e entrada no mês 1, o modo
    # in1700_item reproduz exatamente a depreciação legada → mesmos KPIs.
    res = _evaluate(metodo_depreciacao="in1700_item")
    assert "depreciacao_in1700" in res
    ind = res["indicadores_viabilidade"]
    assert ind["vpl_liquido_12aa_rs"] == GOLDEN["vpl"]
    bloco = res["depreciacao_in1700"]
    # 134.221,86×4% + 78.623,50×10% + 8.064×10% = 14.037,62/ano
    assert bloco["depreciacao_anual_rs"][0] == pytest.approx(14_037.62, abs=0.01)
    assert bloco["por_classe"]["edificacoes"]["valor_base_rs"] == pytest.approx(134_221.86)
    assert bloco["por_classe"]["maquinas_equipamentos"]["valor_base_rs"] == pytest.approx(78_623.50)
    assert bloco["por_classe"]["terreno"]["valor_base_rs"] == pytest.approx(18_000.0)
    assert bloco["por_classe"]["terreno"]["depreciacao_ano1_rs"] == 0.0
    assert res["auditoria_grafo"]["depreciacao_tabela"] == in1700.DEPRECIACAO_TABELA_VERSAO


def test_in1700_prorata_mes_inicio_4_reduz_ano1():
    # Entrada no mês 4 → Ano 1 apura 9/12 da quota; anos seguintes integrais.
    res = _evaluate(metodo_depreciacao="in1700_item", mes_inicio_operacao=4)
    bloco = res["depreciacao_in1700"]
    base = 14_037.6244
    assert bloco["depreciacao_anual_rs"][0] == pytest.approx(base * 9 / 12, abs=0.01)
    assert bloco["depreciacao_anual_rs"][1] == pytest.approx(base, abs=0.01)
    # Ano 1 menor → DRE do Ano 1 muda (VPL diverge do golden — comportamento esperado).
    assert res["dre_detalhada"]["depreciacao_fiscal_rs"][0] == pytest.approx(round(base * 9 / 12, 2))


def test_in1700_itens_discriminados_caminhao_25():
    # Orçamento discriminado: caminhão 25% + galpão 4% + trator 25%.
    res = _evaluate(
        metodo_depreciacao="in1700_item",
        itens_investimento=[
            {"categoria": "veiculo", "descricao": "Caminhão baú 16t",
             "quantidade": 1, "valor_unitario": 200_000.0},
            {"categoria": "obras_civis", "descricao": "Galpão 400m²",
             "quantidade": 1, "valor_unitario": 500_000.0},
            {"categoria": "maquinas_equipamentos", "descricao": "Trator 75cv",
             "quantidade": 1, "valor_unitario": 300_000.0},
        ],
    )
    bloco = res["depreciacao_in1700"]
    classes = {i["descricao"]: i["classe"] for i in bloco["itens"]}
    assert classes["Caminhão baú 16t"] == "veiculos_carga"
    assert classes["Trator 75cv"] == "tratores"
    caminhao = next(i for i in bloco["itens"] if i["classe"] == "veiculos_carga")
    assert caminhao["quota_mensal_rs"] == pytest.approx(4_166.67, abs=0.01)
    assert caminhao["depreciacao_anual_rs"][0] == pytest.approx(50_000.0)
    # Vida útil 4 anos: depreciação zera do Ano 5 em diante.
    assert caminhao["depreciacao_anual_rs"][4:] == [0.0, 0.0]


def test_in1700_industria_quimica_20pct():
    res = _evaluate(
        metodo_depreciacao="in1700_item",
        industria_quimica=True,
    )
    bloco = res["depreciacao_in1700"]
    assert bloco["industria_quimica"] is True
    # Máquinas migram para a nota 2 (20%); edificações permanecem 4%.
    assert bloco["por_classe"]["maquinas_equipamentos_quimica"]["depreciacao_ano1_rs"] == pytest.approx(
        78_623.50 * 0.20, abs=0.01)
    assert "maquinas_equipamentos" not in bloco["por_classe"]


def test_in1700_turnos_2_quota_x15():
    res = _evaluate(metodo_depreciacao="in1700_item", turnos_trabalho_8h=2)
    bloco = res["depreciacao_in1700"]
    assert bloco["coef_turnos_global"] == 1.5
    maq = next(i for i in bloco["itens"] if i["classe"] == "maquinas_equipamentos")
    assert maq["quota_mensal_rs"] == pytest.approx(78_623.50 * 0.10 * 1.5 / 12, abs=0.01)


def test_in1700_aviso_item_sem_classe():
    res = _evaluate(
        metodo_depreciacao="in1700_item",
        itens_investimento=[
            {"categoria": "categoria_nao_mapeada", "descricao": "equipamento exótico",
             "quantidade": 1, "valor_unitario": 10_000.0},
        ],
    )
    bloco = res["depreciacao_in1700"]
    assert bloco["itens"][0]["classe"] == "outros_bens"
    assert bloco["avisos"]


# -----------------------------------------------------------------------------
# Validação de domínio (fail-closed, mesma disciplina AUD-MET-01)
# -----------------------------------------------------------------------------

@pytest.mark.parametrize(
    "kwargs",
    [
        {"metodo_depreciacao": "inexistente"},
        {"metodo_depreciacao": "in1700_item", "mes_inicio_operacao": 0},
        {"metodo_depreciacao": "in1700_item", "mes_inicio_operacao": 13},
        {"metodo_depreciacao": "in1700_item", "turnos_trabalho_8h": 4},
        {"metodo_depreciacao": "in1700_item", "turnos_trabalho_8h": 0},
    ],
)
def test_validacao_dominio_rejeita_entradas_invalidas(kwargs):
    with pytest.raises(ValueError):
        _evaluate(**kwargs)


# -----------------------------------------------------------------------------
# Mapeamento dos presets TO (campos agregados → classes do Anexo III)
# -----------------------------------------------------------------------------

def test_mapear_capex_presets_to():
    for preset in presets_to.PRESETS_TO:
        mapa = in1700.mapear_capex_in1700(preset["inputs"])
        campos = {m.get("campo"): m["classe"] for m in mapa if m["origem"] == "campo_agregado"}
        # Todo preset com CAPEX agregado mapeia para classes conhecidas.
        for m in mapa:
            assert m["classe"] in in1700.CLASSES_DEPRECIACAO
        if "terreno_realizado_rs" in campos:
            assert campos["terreno_realizado_rs"] == "terreno"
        if "obras_civis_total_rs" in campos:
            assert campos["obras_civis_total_rs"] == "edificacoes"
        if "maquinas_equipamentos_total_rs" in campos:
            assert campos["maquinas_equipamentos_total_rs"] == "maquinas_equipamentos"


def test_mapear_capex_preset_charque_especifico():
    preset = next(p for p in presets_to.PRESETS_TO if p["id"] == "charque_bovino")
    mapa = in1700.mapear_capex_in1700(preset["inputs"])
    por_campo = {m["campo"]: m for m in mapa}
    assert por_campo["terreno_realizado_rs"]["classe"] == "terreno"
    assert por_campo["obras_civis_total_rs"]["classe"] == "edificacoes"
    assert por_campo["maquinas_equipamentos_total_rs"]["classe"] == "maquinas_equipamentos"
    assert por_campo["moveis_utensilios_total_rs"]["classe"] == "moveis_utensilios"
