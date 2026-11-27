"""Testes do FILA-GARANT-01: piso de garantia FNO 130% + escada NBR 14.653 +
dedução SCR no CFADS resolvidos no ruleset versionado
``rules/fno/garantias_comprometimento_basa.json``.

Semântica rules-as-code (mesma de ``fno2026`` / test_rules_fno.py):
- ruleset vigente → parâmetro da regra aplicado;
- indisponível ou regra expirada → baseline ``legal.py`` (fail-open);
- hash/schema divergente → ``RulesIntegrityError`` (fail-closed);
- valores versionados espelham o baseline → Golden Master intacto.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from src import checkup_basa, despacho_agencia, rules_fno
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs
from src.legal import (
    LIMIAR_INADIMPLENCIA_MUNICIPIO_PRONAF_PCT,
    LIMIAR_PRONAF_FAIXA1_RS,
    LIMIAR_PRONAF_FAIXA2_RS,
    PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT,
    PISO_COBERTURA_GARANTIA_FNO_PCT,
    PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT,
    TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT,
    TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT,
)

RULES_DIR = rules_fno.RULES_DIR_DEFAULT
RULE_FILE = "garantias_comprometimento_basa.json"
CNPJ_TESTE = "11.222.333/0001-81"


@pytest.fixture(autouse=True)
def _limpa_cache():
    rules_fno.reset_cache()
    yield
    rules_fno.reset_cache()


def _copiar_rules(tmp_path: Path) -> Path:
    dest = tmp_path / "fno"
    shutil.copytree(RULES_DIR, dest)
    return dest


def _rehash_manifest(rdir: Path, nome: str) -> None:
    manifest = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))
    manifest["arquivos"][nome] = hashlib.sha256((rdir / nome).read_bytes()).hexdigest()
    (rdir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _mutar_parametro(rdir: Path, caminho: list, valor) -> None:
    """Altera ``parametros.<caminho>`` da regra de garantias e rehasheia o manifest."""
    path = rdir / RULE_FILE
    rule = json.loads(path.read_text(encoding="utf-8"))
    node = rule["parametros"]
    for parte in caminho[:-1]:
        node = node[parte]
    node[caminho[-1]] = valor
    path.write_text(json.dumps(rule, ensure_ascii=False, indent=1), encoding="utf-8")
    _rehash_manifest(rdir, RULE_FILE)


# -----------------------------------------------------------------------------
# 1. Invariante espelho — parâmetros versionados == baseline legal
# -----------------------------------------------------------------------------

def test_parametros_garantia_espelham_baseline_legal():
    """Todos os parâmetros do ruleset coincidem com o baseline usado pelo motor —
    invariante que garante o Golden Master intacto."""
    assert despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO", financiamento_base_rs=225_000.0
    )["piso_final_pct"] == PISO_COBERTURA_GARANTIA_FNO_PCT == 130.0

    regra = rules_fno.regra_vigente("fno.garantia_pisos_comprometimento_basa")
    assert regra is not None
    par = regra["parametros"]
    assert par["piso_cobertura_garantia"]["fno_geral_pct"] == PISO_COBERTURA_GARANTIA_FNO_PCT
    assert par["piso_cobertura_garantia"]["custeio_hipoteca_integral_pct"] == (
        PISO_COBERTURA_GARANTIA_CUSTEIO_HIPOTECA_PCT
    )
    assert par["piso_cobertura_garantia"]["outras_fontes_nao_fno_pct"] == (
        PISO_COBERTURA_GARANTIA_OUTRAS_FONTES_PCT
    )
    assert par["pronaf_faixas"]["limiar_faixa1_rs"] == LIMIAR_PRONAF_FAIXA1_RS
    assert par["pronaf_faixas"]["limiar_faixa2_rs"] == LIMIAR_PRONAF_FAIXA2_RS
    assert par["pronaf_faixas"]["limiar_inadimplencia_municipio_pct"] == (
        LIMIAR_INADIMPLENCIA_MUNICIPIO_PRONAF_PCT
    )
    assert par["deducao_garantias_responsabilidades_em_ser_fator"] == 1.3
    assert par["escada_avaliacao_garantia"]["rov_teto_rs"] == 500_000.0
    assert par["escada_avaliacao_garantia"]["laudo_nbr_14653_acima_rs"] == 500_000.0
    assert par["escada_avaliacao_garantia"]["validacao_basa_acima_rs"] == 1_000_000.0
    assert par["teto_comprometimento_disponibilidade_pct"]["fno"] == (
        TETO_COMPROMETIMENTO_DISPONIBILIDADE_FNO_PCT
    )
    assert par["teto_comprometimento_disponibilidade_pct"]["pronaf"] == (
        TETO_COMPROMETIMENTO_DISPONIBILIDADE_PRONAF_PCT
    )
    assert par["dscr_minimo_equivalente"]["fno"] == 1.43
    assert par["dscr_minimo_equivalente"]["pronaf"] == 1.25


# -----------------------------------------------------------------------------
# 2. Piso 130% FNO via ruleset — vigente aplica, expirada/indisponível cai no baseline
# -----------------------------------------------------------------------------

def test_piso_fno_130pct_resolvido_no_ruleset():
    """Piso normativo FNO 130% (relações Inicial e Final) resolvido via ruleset."""
    piso = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO", financiamento_base_rs=225_000.0
    )
    assert piso["piso_inicial_pct"] == 130.0
    assert piso["piso_final_pct"] == 130.0
    assert piso["regra_codigo"] == "FNO_GERAL_130PCT"
    assert "130%" in piso["descricao"]


def test_override_piso_vigente_aplicado(tmp_path):
    """Regra vigente com piso alterado é aplicada pelo resolver."""
    rdir = _copiar_rules(tmp_path)
    _mutar_parametro(rdir, ["piso_cobertura_garantia", "fno_geral_pct"], 150.0)
    piso = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO", financiamento_base_rs=225_000.0, rules_dir=rdir
    )
    assert piso["piso_final_pct"] == 150.0
    assert "150%" in piso["descricao"]


def test_regra_expirada_cai_no_baseline(tmp_path):
    """Regra fora de vigência é ignorada — o baseline legal (130%) permanece."""
    rdir = _copiar_rules(tmp_path)
    _mutar_parametro(rdir, ["piso_cobertura_garantia", "fno_geral_pct"], 150.0)
    path = rdir / RULE_FILE
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["effective_to"] = "2020-01-01"
    path.write_text(json.dumps(rule, ensure_ascii=False, indent=1), encoding="utf-8")
    _rehash_manifest(rdir, RULE_FILE)

    piso = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO", financiamento_base_rs=225_000.0, rules_dir=rdir
    )
    assert piso["piso_final_pct"] == 130.0


def test_ruleset_indisponivel_cai_no_baseline(tmp_path):
    piso = despacho_agencia.resolver_piso_garantia_por_linha(
        programa_fomento="FNO", financiamento_base_rs=225_000.0,
        rules_dir=tmp_path / "inexistente",
    )
    assert piso["piso_final_pct"] == 130.0


def test_integridade_divergente_fail_closed_no_resolver(tmp_path):
    """Ruleset adulterado (sem rehash do manifest) propaga RulesIntegrityError —
    nunca resolve piso sobre base normativa corrompida."""
    rdir = _copiar_rules(tmp_path)
    path = rdir / RULE_FILE
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["parametros"]["piso_cobertura_garantia"]["fno_geral_pct"] = 200.0
    path.write_text(json.dumps(rule, ensure_ascii=False, indent=1), encoding="utf-8")

    with pytest.raises(rules_fno.RulesIntegrityError):
        despacho_agencia.resolver_piso_garantia_por_linha(
            programa_fomento="FNO", financiamento_base_rs=225_000.0, rules_dir=rdir
        )


# -----------------------------------------------------------------------------
# 3. Escada ROV / Laudo NBR 14.653 / Validação BASA via ruleset
# -----------------------------------------------------------------------------

def test_escada_avaliacao_limiares_via_ruleset():
    """Fronteiras oficiais: ROV ≤ R$ 500k rural; NBR 14.653 > R$ 500k; BASA > R$ 1M."""
    rov = despacho_agencia.classificar_avaliacao_garantia_imovel(
        500_000.0, imovel_rural=True
    )
    assert rov["tipo_avaliacao_exigida"] == "ROV_ATE_500K"
    assert rov["exige_laudo_nbr_14653"] is False

    laudo = despacho_agencia.classificar_avaliacao_garantia_imovel(
        500_000.01, imovel_rural=True
    )
    assert laudo["tipo_avaliacao_exigida"] == "LAUDO_NBR_14653"
    assert laudo["exige_laudo_nbr_14653"] is True

    basa = despacho_agencia.classificar_avaliacao_garantia_imovel(
        1_000_000.01, imovel_rural=True
    )
    assert basa["tipo_avaliacao_exigida"] == "VALIDACAO_BASA_1M"
    assert basa["exige_validacao_tecnica_basa"] is True


def test_override_limiar_escada_aplicado(tmp_path):
    """Override vigente do teto ROV altera a fronteira da escada."""
    rdir = _copiar_rules(tmp_path)
    _mutar_parametro(rdir, ["escada_avaliacao_garantia", "rov_teto_rs"], 100_000.0)
    _mutar_parametro(rdir, ["escada_avaliacao_garantia", "laudo_nbr_14653_acima_rs"], 100_000.0)

    av = despacho_agencia.classificar_avaliacao_garantia_imovel(
        100_000.01, imovel_rural=True, rules_dir=rdir
    )
    assert av["tipo_avaliacao_exigida"] == "LAUDO_NBR_14653"
    # Baseline preservado quando o ruleset não é repassado.
    av_base = despacho_agencia.classificar_avaliacao_garantia_imovel(
        100_000.01, imovel_rural=True
    )
    assert av_base["tipo_avaliacao_exigida"] == "ROV_ATE_500K"


# -----------------------------------------------------------------------------
# 4. Fator de dedução 1,3× em ser via ruleset + teto de comprometimento no checkup
# -----------------------------------------------------------------------------

def test_fator_deducao_em_ser_via_ruleset(tmp_path):
    inp = {
        "programa_fomento": "FNO",
        "responsabilidades_em_ser_basa_rs": 200_000.0,
        "garantias_estruturadas": [
            {"tipo": "TERRENO", "valor_avaliado_rs": 500_000.0, "fase_garantia": "PREEXISTENTE"},
        ],
    }
    kpis = {"usos_e_fontes": {"financiamento_fomento_rs": 225_000.0}}

    gar = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp, kpis)
    em_ser = gar["responsabilidades_em_ser_basa"]
    assert em_ser["fator_deducao_basa"] == 1.3
    assert em_ser["garantias_comprometidas_130pct_rs"] == 260_000.0

    rdir = _copiar_rules(tmp_path)
    _mutar_parametro(rdir, ["deducao_garantias_responsabilidades_em_ser_fator"], 1.5)
    gar_ov = despacho_agencia.avaliar_cobertura_garantias_bancarias(
        inp, kpis, rules_dir=rdir
    )
    em_ser_ov = gar_ov["responsabilidades_em_ser_basa"]
    assert em_ser_ov["fator_deducao_basa"] == 1.5
    assert em_ser_ov["garantias_comprometidas_130pct_rs"] == 300_000.0


def test_checkup_teto_comprometimento_e_dscr_via_ruleset(tmp_path):
    """Teto de comprometimento (70% FNO ≡ DSCR 1,43×) resolvido no ruleset."""
    inp = MinimumViableProjectInputs(cnpj_ou_cpf=CNPJ_TESTE)
    res = FinancialViabilityDAG(inp).evaluate()

    ck = checkup_basa.build_checkup_basa(res, inp)
    assert ck["teto_comprometimento_pct"] == 70.0
    assert ck["dscr_minimo_basa_equivalente"] == 1.43

    rdir = _copiar_rules(tmp_path)
    _mutar_parametro(rdir, ["teto_comprometimento_disponibilidade_pct", "fno"], 50.0)
    _mutar_parametro(rdir, ["dscr_minimo_equivalente", "fno"], 2.0)
    ck_ov = checkup_basa.build_checkup_basa(res, inp, rules_dir=rdir)
    assert ck_ov["teto_comprometimento_pct"] == 50.0
    assert ck_ov["dscr_minimo_basa_equivalente"] == 2.0


# -----------------------------------------------------------------------------
# 5. E2E — SCR deduz CFADS + piso 130% validado + Golden Master intacto
# -----------------------------------------------------------------------------

def test_e2e_scr_deduz_cfads_e_piso_130_golden_master():
    """Caso-base: dívida prévia SCR deduz CFADS (opt-in), piso FNO 130% validado
    no pacote de garantias e indicadores certificados preservados."""
    divida_pesada = {
        "banco": "Banco da Amazônia S.A. (BASA)",
        "num_contrato": "FNO-2024-009812",
        "valor_contratado_rs": 500_000.0,
        "taxa_juros": 10.5,
        "num_parcelas": 48,
        "valor_parcela_rs": 11_000.0,
        "saldo_devedor_rs": 420_000.0,
        "basa_sn": True,
        "vencido_rs": 0.0,
        "prejuizo_rs": 0.0,
    }
    inp = MinimumViableProjectInputs(
        cnpj_ou_cpf=CNPJ_TESTE,
        dividas_existentes_scr=[divida_pesada],
        deduzir_divida_previa_cfads=True,
    )
    res = FinancialViabilityDAG(inp).evaluate()

    sol = res["solvencia_bancaria"]
    assert sol["deducao_scr_ativa"] is True
    assert sol["servico_divida_previa_scr_rs"] == [132_000.0, 132_000.0, 132_000.0, 132_000.0, 0.0, 0.0]
    for t in range(4):
        assert sol["cfads_rs"][t] == round(sol["cfads_antes_scr_rs"][t] - 132_000.0, 2)

    gar = despacho_agencia.avaliar_cobertura_garantias_bancarias(inp, res)
    assert gar["piso_por_linha"]["regra_codigo"] == "FNO_GERAL_130PCT"
    assert gar["piso_por_linha"]["piso_final_pct"] == 130.0
    assert gar["piso_normativo_fno_basa_pct"] == 130.0

    # Golden Master: VPL/TIR/Usos==Fontes certificados não mudam com a dedução.
    assert res["indicadores_viabilidade"]["vpl_liquido_12aa_rs"] == 417_339.34
    assert res["indicadores_viabilidade"]["tir_interna_6_anos_pct"] == 42.42
    assert sol["invariante_usos_fontes_residuo_rs"] == 0.0
