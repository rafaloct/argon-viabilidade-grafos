"""Testes do ruleset versionado de regras FNO — FILA-RULES-01.

Escopo (spec docs/AGENDA-PESQUISA-2026-11-26.md §FILA-RULES-01):
- regras em ``rules/fno/*.json`` com ``effective_from``/``effective_to`` e
  SHA-256 dos atos oficiais arquivados (``rules/fno/atos/``);
- loader (``src/rules_fno.py``) valida vigência — regra expirada ignorada;
- integridade fail-closed — hash divergente / arquivo adulterado / schema
  violado → ``RulesIntegrityError``;
- wiring real: ``src/fno2026.py`` resolve parâmetros no ruleset com
  fallback ao baseline ``legal.py``; ``auditoria_grafo`` reporta o status.

Invariante: parâmetros vigentes == baseline ``legal.py`` → Golden Master
intacto (VPL R$ 354.310,08 / TIR 40,25%).
"""

import hashlib
import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from src import fno2026
from src import legal
from src import rules_fno
from src.engine import FinancialViabilityDAG, MinimumViableProjectInputs

RULES_DIR = rules_fno.RULES_DIR_DEFAULT
GOLDEN = {"vpl": 354310.08, "tir": 40.25}


@pytest.fixture(autouse=True)
def _limpa_cache():
    rules_fno.reset_cache()
    yield
    rules_fno.reset_cache()


def _copiar_rules(tmp_path: Path) -> Path:
    """Cópia mutável do ruleset real para testes de adulteração/override."""
    dest = tmp_path / "fno"
    shutil.copytree(RULES_DIR, dest)
    return dest


def _rehash_manifest(rdir: Path, nome: str) -> None:
    """Regrava o manifest apontando o sha256 de ``nome`` para o conteúdo atual.

    Usado quando o teste altera uma regra *sem* quebrar a integridade do
    manifest (override de parâmetro) — divergência proposital fica só no
    conteúdo da regra/ato, nunca na âncora.
    """
    manifest = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))
    manifest["arquivos"][nome] = hashlib.sha256((rdir / nome).read_bytes()).hexdigest()
    (rdir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _regra_minima(rdir: Path, nome: str, rule: dict) -> None:
    """Escreve uma regra sintética + manifest consistente num dir de teste."""
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / nome).write_text(
        json.dumps(rule, ensure_ascii=False), encoding="utf-8"
    )
    manifest = {
        "schema": rules_fno.SCHEMA_MANIFEST,
        "ruleset": "fno",
        "versao": "teste",
        "emitido_em": "2026-11-27",
        "arquivos": {nome: hashlib.sha256((rdir / nome).read_bytes()).hexdigest()},
        "atos": {},
    }
    (rdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")


REGRA_BASE = {
    "schema": rules_fno.SCHEMA_RULE,
    "rule_id": "teste.regra",
    "titulo": "Regra sintética",
    "effective_from": "2020-01-01",
    "effective_to": "2030-01-01",
    "ato_oficial": {"tipo": "teste", "nome": "Ato sintético", "url": None,
                    "arquivo_local": None, "sha256": None},
    "parametros": {"valor": 0.42, "aninhado": {"profundo": 7}},
}


# -----------------------------------------------------------------------------
# 1. Carregamento e vigência do ruleset real
# -----------------------------------------------------------------------------

def test_ruleset_real_carrega_e_vigente_em_2026():
    data = rules_fno.load_rules(on_date="2026-06-15")
    esperados = {
        "fno.programacao_financeira_2026",
        "fno.bonus_adimplencia",
        "fno.tarifas_basa",
        "fundos_constitucionais.uf_fundo_agente",
        "fno.garantia_pisos_comprometimento_basa",
    }
    assert set(data["vigentes"]) == esperados
    assert data["ignoradas"] == []
    assert data["integridade"]["total"] == 8  # 5 regras + 3 atos


def test_regra_expirada_ignorada_apos_fim_de_vigencia():
    data = rules_fno.load_rules(on_date="2028-03-01")
    assert "fno.programacao_financeira_2026" not in data["vigentes"]
    assert "fno.tarifas_basa" not in data["vigentes"]
    motivos = {i["rule_id"]: i["motivo"] for i in data["ignoradas"]}
    assert motivos["fno.programacao_financeira_2026"] == "expirada"
    assert motivos["fno.tarifas_basa"] == "expirada"
    # Regras de vigência aberta seguem ativas.
    assert "fno.bonus_adimplencia" in data["vigentes"]


def test_fronteira_effective_to_exclusivo():
    # effective_to = 2027-01-01 é exclusivo (semântica tstzrange [)).
    assert "fno.programacao_financeira_2026" in rules_fno.load_rules(
        on_date="2026-12-31"
    )["vigentes"]
    assert "fno.programacao_financeira_2026" not in rules_fno.load_rules(
        on_date="2027-01-01"
    )["vigentes"]


def test_fronteira_effective_from_inclusivo():
    # Bônus vigente a partir de 2001-01-12 (publicação da Lei nº 10.177/2001).
    assert "fno.bonus_adimplencia" in rules_fno.load_rules(
        on_date="2001-01-12"
    )["vigentes"]
    data = rules_fno.load_rules(on_date="2001-01-11")
    assert "fno.bonus_adimplencia" not in data["vigentes"]
    assert {i["rule_id"]: i["motivo"] for i in data["ignoradas"]}[
        "fno.bonus_adimplencia"
    ] == "antes_do_inicio"


def test_parametro_resolve_e_default_em_expirada_ou_ausente():
    assert rules_fno.parametro(
        "fno.bonus_adimplencia", "parametros.percentual_reducao_encargos",
        on_date="2026-01-01",
    ) == pytest.approx(0.15)
    assert rules_fno.parametro(
        "fno.programacao_financeira_2026",
        "parametros.faixas_porte.MINI_MICRO.fator_programa_investimento",
        on_date="2026-01-01",
    ) == pytest.approx(0.7)
    # Expirada → default do chamador.
    assert rules_fno.parametro(
        "fno.programacao_financeira_2026",
        "parametros.faixas_porte.GRANDE.fator_programa_investimento",
        default=9.9, on_date="2028-01-01",
    ) == pytest.approx(9.9)
    # Caminho inexistente / rule_id desconhecido → default.
    assert rules_fno.parametro(
        "fno.bonus_adimplencia", "parametros.campo_inexistente",
        default="x", on_date="2026-01-01",
    ) == "x"
    assert rules_fno.parametro("regra.inexistente", "parametros.x",
                               default="y", on_date="2026-01-01") == "y"


def test_parametros_espelham_baseline_legal():
    """Paridade ruleset × legal.py — o que garante Golden Master intacto."""
    # As regras de 2026 são conferidas dentro da vigência delas; em 2027 vale a reserva de legal.py, com os mesmos números.
    em_2026 = {"on_date": "2026-12-31"}
    assert rules_fno.parametro(
        "fno.bonus_adimplencia", "parametros.percentual_reducao_encargos"
    ) == pytest.approx(legal.BONUS_ADIMPLENCIA_FNO_PCT)
    for codigo, faixa in legal.FAIXAS_PORTE_POR_CODIGO.items():
        for chave in (
            "fator_programa_investimento", "fator_programa_giro_isolado",
            "limite_fomento_pct", "limite_giro_fno_baixa_renda_rs",
            "limite_giro_fno_outras_loc_rs",
        ):
            val = rules_fno.parametro(
                "fno.programacao_financeira_2026",
                f"parametros.faixas_porte.{codigo}.{chave}", **em_2026
            )
            assert val == pytest.approx(faixa[chave]), f"{codigo}.{chave}"
    assert rules_fno.parametro(
        "fno.tarifas_basa", "parametros.taxa_analise_credito_max_pct", **em_2026
    ) == pytest.approx(legal.TAXA_ANALISE_CREDITO_BASA_MAX_PCT)
    assert rules_fno.parametro(
        "fno.tarifas_basa", "parametros.teto_taxa_avaliacao_rs", **em_2026
    ) == pytest.approx(legal.TETO_TAXA_AVALIACAO_GARANTIAS_BASA_RS)
    assert rules_fno.parametro(
        "fundos_constitucionais.uf_fundo_agente", "parametros.uf_fundo_agente.TO.fundo"
    ) == "FNO"
    assert rules_fno.parametro(
        "fno.garantia_pisos_comprometimento_basa",
        "parametros.piso_cobertura_garantia.fno_geral_pct",
    ) == pytest.approx(legal.PISO_COBERTURA_GARANTIA_FNO_PCT)


# -----------------------------------------------------------------------------
# 2. Integridade fail-closed — hash divergente / adulterações
# -----------------------------------------------------------------------------

def test_hash_divergente_em_arquivo_de_regra_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    alvo = rdir / "bonus_adimplencia_lei10177.json"
    alvo.write_bytes(alvo.read_bytes() + b" ")
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_hash_divergente_em_ato_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    ato = rdir / "atos" / "lei_10177_2001_planalto.htm"
    ato.write_bytes(ato.read_bytes() + b" ")
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_arquivo_declarado_ausente_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    (rdir / "tarifas_basa.json").unlink()
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_arquivo_nao_listado_no_manifest_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    (rdir / "regra_intrusa.json").write_text("{}", encoding="utf-8")
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_manifest_adulterado_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    manifest = json.loads((rdir / "manifest.json").read_text(encoding="utf-8"))
    manifest["arquivos"]["tarifas_basa.json"] = "0" * 64
    (rdir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_manifest_ausente_rejeitado(tmp_path):
    rdir = _copiar_rules(tmp_path)
    (rdir / "manifest.json").unlink()
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_sha256_do_ato_divergente_do_declarado_rejeitado(tmp_path):
    """Ato intacto no manifest, mas a regra declara hash divergente."""
    rdir = _copiar_rules(tmp_path)
    path = rdir / "bonus_adimplencia_lei10177.json"
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["ato_oficial"]["sha256"] = "a" * 64
    path.write_text(json.dumps(rule, ensure_ascii=False), encoding="utf-8")
    _rehash_manifest(rdir, "bonus_adimplencia_lei10177.json")
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_schema_violado_rejeitado(tmp_path):
    rdir = tmp_path / "r1"
    rule = dict(REGRA_BASE, effective_to="2019-01-01")  # to < from
    _regra_minima(rdir, "r.json", rule)
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_sha256_malformado_rejeitado(tmp_path):
    rdir = tmp_path / "r2"
    rule = json.loads(json.dumps(REGRA_BASE))
    rule["ato_oficial"]["arquivo_local"] = "atos/x.pdf"
    rule["ato_oficial"]["sha256"] = "zzz"
    _regra_minima(rdir, "r.json", rule)
    with pytest.raises(rules_fno.RulesIntegrityError):
        rules_fno.load_rules(rules_dir=rdir)


def test_rules_dir_inexistente_fail_open_disponibilidade(tmp_path):
    with pytest.raises(rules_fno.RulesNotAvailableError):
        rules_fno.load_rules(rules_dir=tmp_path / "inexistente")


def test_regras_status_nunca_levanta(tmp_path):
    ok = rules_fno.regras_status(on_date="2026-06-15")
    assert ok["disponivel"] is True and ok["integridade_ok"] is True
    assert "fno.bonus_adimplencia" in ok["vigentes"]

    ausente = rules_fno.regras_status(rules_dir=tmp_path / "nada")
    assert ausente["disponivel"] is False and ausente["integridade_ok"] is None

    adulterado = _copiar_rules(tmp_path / "t")
    alvo = adulterado / "tarifas_basa.json"
    alvo.write_bytes(alvo.read_bytes() + b" ")
    st = rules_fno.regras_status(rules_dir=adulterado)
    assert st["integridade_ok"] is False and st["erro"]


# -----------------------------------------------------------------------------
# 3. Wiring fno2026 — rules-as-code efetivo
# -----------------------------------------------------------------------------

def test_resolver_taxa_usa_ruleset_e_baseline_identico():
    assert fno2026.resolver_taxa_juros_efetiva(0.10, True) == pytest.approx(0.085)
    assert fno2026.resolver_taxa_juros_efetiva(0.10, False) == pytest.approx(0.10)


def test_override_vigente_do_ruleset_aplicado(tmp_path):
    """Regra vigente alterada (com manifest rehasheado) → novo parâmetro vale."""
    rdir = _copiar_rules(tmp_path)
    path = rdir / "bonus_adimplencia_lei10177.json"
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["parametros"]["percentual_reducao_encargos"] = 0.20
    path.write_text(json.dumps(rule, ensure_ascii=False), encoding="utf-8")
    _rehash_manifest(rdir, "bonus_adimplencia_lei10177.json")
    assert fno2026.resolver_taxa_juros_efetiva(
        0.10, True, rules_dir=rdir
    ) == pytest.approx(0.08)


def test_regra_expirada_ignorada_no_wiring(tmp_path):
    """Override de 20% EXPIRADO → ignora a regra e cai no baseline de 15%."""
    rdir = _copiar_rules(tmp_path)
    path = rdir / "bonus_adimplencia_lei10177.json"
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["parametros"]["percentual_reducao_encargos"] = 0.20
    rule["effective_to"] = "2020-01-01"  # expirada
    path.write_text(json.dumps(rule, ensure_ascii=False), encoding="utf-8")
    _rehash_manifest(rdir, "bonus_adimplencia_lei10177.json")
    assert fno2026.resolver_taxa_juros_efetiva(
        0.10, True, rules_dir=rdir
    ) == pytest.approx(0.085)


def test_ruleset_indisponivel_cai_no_baseline(tmp_path):
    vazio = tmp_path / "sem_rules"
    assert fno2026.resolver_taxa_juros_efetiva(
        0.10, True, rules_dir=vazio
    ) == pytest.approx(0.085)


def test_integridade_divergente_fail_closed_no_wiring(tmp_path):
    rdir = _copiar_rules(tmp_path)
    alvo = rdir / "tarifas_basa.json"
    alvo.write_bytes(alvo.read_bytes() + b" ")
    with pytest.raises(rules_fno.RulesIntegrityError):
        fno2026.resolver_taxa_juros_efetiva(0.10, True, rules_dir=rdir)


def test_fator_programa_via_ruleset():
    assert fno2026.fator_programa("MINI_MICRO", "investimento") == pytest.approx(0.7)
    assert fno2026.fator_programa("MEDIO_II", "giro_isolado") == pytest.approx(2.0)
    assert fno2026.fator_programa("GRANDE", "inovacao", 500_000.0) == pytest.approx(0.5)
    assert fno2026.fator_programa("PEQUENO", "infraestrutura") == pytest.approx(0.8)


def test_fator_programa_expirado_usa_baseline(tmp_path):
    rdir = _copiar_rules(tmp_path)
    path = rdir / "fno2026_programacao_financeira.json"
    rule = json.loads(path.read_text(encoding="utf-8"))
    rule["parametros"]["faixas_porte"]["MINI_MICRO"]["fator_programa_investimento"] = 9.9
    rule["effective_from"] = "2019-01-01"
    rule["effective_to"] = "2020-01-01"
    path.write_text(json.dumps(rule, ensure_ascii=False), encoding="utf-8")
    _rehash_manifest(rdir, "fno2026_programacao_financeira.json")
    # Expirada → baseline legal (0,7), nunca o 9,9 adulterado.
    assert fno2026.fator_programa(
        "MINI_MICRO", "investimento", rules_dir=rdir
    ) == pytest.approx(0.7)


# -----------------------------------------------------------------------------
# 4. Integração no motor — auditoria_grafo + Golden Master
# -----------------------------------------------------------------------------

def test_auditoria_grafo_reporta_regras_fno():
    res = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    st = res["auditoria_grafo"]["regras_fno"]
    assert st["disponivel"] is True
    assert st["integridade_ok"] is True
    assert st["erro"] is None
    assert "fno.bonus_adimplencia" in st["vigentes"]


def test_golden_master_intacto_com_ruleset():
    res = FinancialViabilityDAG(MinimumViableProjectInputs()).evaluate()
    ind = res["indicadores_viabilidade"]
    assert ind["vpl_liquido_12aa_rs"] == pytest.approx(GOLDEN["vpl"], abs=0.05)
    assert ind["tir_interna_6_anos_pct"] == pytest.approx(GOLDEN["tir"], abs=0.05)
    # Toggle do bônus continua aplicando 0,85 via ruleset.
    res2 = FinancialViabilityDAG(
        MinimumViableProjectInputs(aplicar_bonus_adimplencia=True)
    ).evaluate()
    bloco = res2["fno_2026"]["bonus_adimplencia"]
    assert bloco["percentual"] == pytest.approx(0.15)
    assert bloco["taxa_juros_efetiva_aa"] == pytest.approx(0.08 * 0.85)


def test_env_rules_fno_dir_override(tmp_path, monkeypatch):
    rdir = _copiar_rules(tmp_path)
    monkeypatch.setenv(rules_fno.RULES_FNO_DIR_ENV, str(rdir))
    data = rules_fno.load_rules(on_date="2026-06-15")
    assert data["vigentes"]
    monkeypatch.setenv(rules_fno.RULES_FNO_DIR_ENV, str(tmp_path / "nada"))
    with pytest.raises(rules_fno.RulesNotAvailableError):
        rules_fno.load_rules()


def test_teto_do_giro_vem_do_ruleset_e_cai_no_baseline_quando_expira():
    from src import fno2026
    assert fno2026.teto_giro(on_date="2026-12-28") == pytest.approx(1 / 3)
    assert fno2026.teto_giro(on_date="2027-06-01") == pytest.approx(1 / 3)  # legal.TETO_GIRO_FNO
    assert rules_fno.parametro("fno.programacao_financeira_2026", "parametros.giro_associado.teto_denominador",
                               on_date="2026-12-28") == legal.TETO_GIRO_FNO[1]


def test_virada_de_2026_para_2027_nao_muda_numero():
    """A regra de 2026 vence, e quem calcula passa para a reserva. O plano de 2027 entra como regra nova."""
    vencidas = {i["rule_id"]: i["motivo"] for i in rules_fno.load_rules(on_date="2027-01-01")["ignoradas"]}
    assert vencidas == {"fno.programacao_financeira_2026": "expirada", "fno.tarifas_basa": "expirada"}
    for codigo, faixa in legal.FAIXAS_PORTE_POR_CODIGO.items():
        caminho = f"parametros.faixas_porte.{codigo}.limite_fomento_pct"
        antes, depois = (rules_fno.parametro("fno.programacao_financeira_2026", caminho, default=faixa["limite_fomento_pct"], on_date=d)
                         for d in ("2026-12-31", "2027-01-01"))
        assert antes == depois
