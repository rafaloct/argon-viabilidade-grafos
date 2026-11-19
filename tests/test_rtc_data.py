"""Contrato do snapshot TRIB-4 / fatia F1 (docs/vault/26_PLANO_RTC.md, §7-F1).

``src/rtc_data/*.json`` é o snapshot versionado das tabelas oficiais da
Calculadora RTC — Regime Regular da Receita Federal (commit pinado
150cccbe…, Portaria Cotec nº 342/2026), gerado por
``scripts/extract_rtc_tables.py``. O motor consome esses arquivos offline
(fatia F2 — ``src/rtc_tables.py``): **nenhum fetch em runtime**.

Este teste trava o schema e a integridade do snapshot: se um JSON sumir,
perder o ``_meta`` de lastro, for regenerado de um commit/fonte diferente
ou tiver conteúdo corrompido, o gate quebra.
"""

import json
import re
from pathlib import Path

import pytest

from src.rtc_fonte import PRESET_NCM

RTC_DIR = Path(__file__).resolve().parent.parent / "src" / "rtc_data"

COMMIT_DOU = "150cccbe414d4a5edea703e4f7a424af5aa222c7"
SHA512_ZIP_DOU = (
    "bdd0c8501b59718cca5c52778fc7607aa262b746dff6815eef9b4d2271b86d9e45"
    "feb04e8add7efcda1fd3f3d3dbf4201023f67fce73c470c29e757be4f32143"
)

# Conjunto mínimo cobrindo o escopo da fatia F1
# (ALIQUOTA_* / SITUACAO_TRIBUTARIA / CLASSIF_TRIBUTARIA / NCM) e as
# dependências diretas do modo de transição F2 (jurisdição, tratamento,
# redução, fundamentação, vigência da base).
TABELAS_OBRIGATORIAS = {
    "tributo",
    "uf",
    "municipio",
    "aliquota_referencia",
    "aliquota_padrao",
    "aliquota_ad_valorem",
    "aliquota_ad_rem",
    "situacao_tributaria",
    "classificacao_tributaria",
    "tratamento_tributario",
    "tratamento_classificacao",
    "percentual_reducao",
    "fundamentacao_legal",
    "fundamentacao_classificacao",
    "ncm",
    "nbs",
    "ncm_aplicavel",
    "excecao_ncm_aplicavel",
    "anexo",
    "indicador_operacao_ibs_cbs",
    "versao_base_dado",
}

META_CAMPOS = {"fonte", "repo", "commit", "sha512_zip", "portaria", "gerado_em"}


def _arquivos():
    assert RTC_DIR.is_dir(), "src/rtc_data ausente — rodar scripts/extract_rtc_tables.py"
    arquivos = sorted(RTC_DIR.glob("*.json"))
    assert arquivos, "src/rtc_data sem JSONs — snapshot F1 não gerado"
    return arquivos


def _carregar(nome: str):
    return json.loads((RTC_DIR / f"{nome}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def manifest():
    return _carregar("manifest")


def test_snapshot_existe_e_cobre_tabelas_da_fatia_f1():
    nomes = {p.stem for p in _arquivos()}
    faltando = TABELAS_OBRIGATORIAS - nomes
    assert not faltando, f"tabelas F1 ausentes do snapshot: {sorted(faltando)}"


def test_todo_json_tem_meta_de_lastro_completo():
    for arq in _arquivos():
        payload = json.loads(arq.read_text(encoding="utf-8"))
        meta = payload.get("_meta")
        assert meta, f"{arq.name} sem _meta"
        faltando = META_CAMPOS - set(meta)
        assert not faltando, f"{arq.name}: _meta sem {sorted(faltando)}"
        assert meta["commit"] == COMMIT_DOU, f"{arq.name}: commit != DOU"
        assert meta["sha512_zip"] == SHA512_ZIP_DOU, f"{arq.name}: sha512_zip != DOU"
        assert "342/2026" in meta["portaria"]
        assert "Receita Federal" in meta["fonte"]
        assert meta["repo"] == "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular"
        verificacao = meta.get("verificacao", {})
        assert verificacao.get("commit_sha1_conferido") is True
        assert verificacao.get("sha512_zip_conferido") in (True, None)


def test_schema_colunas_dados_consistentes():
    for arq in _arquivos():
        if arq.stem == "manifest":
            continue
        payload = json.loads(arq.read_text(encoding="utf-8"))
        meta, colunas, dados = payload["_meta"], payload["colunas"], payload["dados"]
        assert meta["tabela"] == arq.stem.upper(), f"{arq.name}: tabela != nome do arquivo"
        assert meta["linhas"] == len(dados), f"{arq.name}: _meta.linhas != len(dados)"
        assert colunas, f"{arq.name}: sem colunas"
        for i, reg in enumerate(dados[:200]):
            assert set(reg) == set(colunas), (
                f"{arq.name} linha {i}: chaves {sorted(reg) - set(colunas)} fora do schema"
            )
        ids = [c for c in colunas if c.endswith("_ID") or c.endswith("_CD")]
        assert ids, f"{arq.name}: nenhuma coluna de identificação"


def test_manifest_consistente_com_arquivos(manifest):
    esperado = {p.stem.upper() for p in _arquivos() if p.stem != "manifest"}
    assert set(manifest["tabelas"]) == esperado
    for tabela, n in manifest["tabelas"].items():
        payload = _carregar(tabela.lower())
        assert payload["_meta"]["linhas"] == n, f"{tabela}: manifest diverge do JSON"
    assert manifest["total_tabelas"] == len(manifest["tabelas"])
    assert manifest["total_linhas"] == sum(manifest["tabelas"].values())


def test_versao_base_e_procedencia(manifest):
    meta = manifest["_meta"]
    assert meta["versao_base_dado"] == "V0059"
    assert meta["versao_produto"] == "1.6.1"
    vers = _carregar("versao_base_dado")
    ultima = vers["dados"][-1]
    assert ultima["VRBD_VERSAO_BASE_DADO"] == "V0059"


def test_tributos_is_cbs_ibs_uf_municipio():
    dados = _carregar("tributo")["dados"]
    siglas = {r["TBTO_SIGLA"]: r for r in dados}
    assert set(siglas) == {"IS", "CBS", "IBSUF", "IBSMun"}
    assert siglas["IS"]["TBTO_ENTE_FEDERATIVO"] == "UNIÃO"
    assert siglas["IBSUF"]["TBTO_ENTE_FEDERATIVO"] == "ESTADO"
    assert siglas["IBSMun"]["TBTO_ENTE_FEDERATIVO"] == "MUNICÍPIO"


def test_aliquota_referencia_ano_teste_2026():
    """Alíquotas do ano-teste (LC 214 art. 343): CBS 0,9% + IBS 0,1%."""
    dados = _carregar("aliquota_referencia")["dados"]
    por_tributo = {r["ALRE_TBTO_ID"]: r for r in dados}
    assert por_tributo[2]["ALRE_VALOR"] == pytest.approx(0.9)   # CBS
    assert por_tributo[3]["ALRE_VALOR"] == pytest.approx(0.1)   # IBSUF
    assert por_tributo[4]["ALRE_VALOR"] == pytest.approx(0.0)   # IBSMun
    for r in dados:
        assert r["ALRE_INICIO_VIGENCIA"] == "2026-01-01"


def test_jurisdicao_uf_e_municipios_to():
    uf = {r["UF_SIGLA"]: r for r in _carregar("uf")["dados"]}
    assert uf["TO"]["UF_CD"] == 17
    assert "EX" in uf  # exterior
    municipios = _carregar("municipio")["dados"]
    assert len({r["MUNI_CD"] for r in municipios}) == len(municipios)
    to = [r for r in municipios if r["MUNI_UF_CD"] == 17]
    assert len(to) == 139, "139 municípios TO esperados (alinhamento observatório)"
    assert any(r["MUNI_CD"] == 1721000 and r["MUNI_NOME"] == "Palmas" for r in to)


def test_ncm_codigos_oficiais():
    dados = _carregar("ncm")["dados"]
    assert len(dados) > 10_000
    for r in dados:
        assert re.fullmatch(r"\d{2,8}", r["NCM_CD"]), f"NCM inválido: {r['NCM_CD']}"
        assert r["NCM_DESCRICAO"].strip()


def test_presets_to_ncm_curados_existem_na_tabela_oficial():
    """Cruzamento TRIB-3×TRIB-4: todo NCM curado dos casos-base TO deve
    existir na tabela oficial do Fisco (senão a curadoria está errada)."""
    codigos = {r["NCM_CD"] for r in _carregar("ncm")["dados"]}
    for preset, info in PRESET_NCM.items():
        digitos = re.sub(r"\D", "", info["ncm"])
        assert digitos in codigos, f"preset {preset}: NCM {info['ncm']} ausente da tabela RFB"


def test_cst_e_cclasstrib_populados_e_indexaveis():
    sit = _carregar("situacao_tributaria")["dados"]
    assert len(sit) >= 20
    assert any(r["SITR_CD"] == "000" for r in sit), "CST 000 (tributação integral) ausente"
    cltr = _carregar("classificacao_tributaria")["dados"]
    assert len(cltr) >= 150
    cds = {r["CLTR_CD"] for r in cltr}
    assert "000001" in cds, "cClassTrib 000001 ausente"
    ids = {r["CLTR_ID"] for r in cltr}
    trcl = _carregar("tratamento_classificacao")["dados"]
    assert all(r["TRCL_CLTR_ID"] in ids for r in trcl), "TRCL→CLTR quebrado"


def test_zero_fetch_em_runtime():
    """O snapshot é dado estático versionado — nenhum import de rede pode
    existir em src/rtc_data (garante o guardrail art. 6º: nunca fetch)."""
    for arq in RTC_DIR.iterdir():
        assert arq.suffix == ".json", f"arquivo inesperado no snapshot: {arq.name}"
