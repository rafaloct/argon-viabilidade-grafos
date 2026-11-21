"""Contratos da extracao do modelo de dados oficial BASA (DTO-RE-2 / M169)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs" / "design" / "MODELO-DADOS-OFICIAL-BASA.md"
REVERSAO = ROOT / "obsidian-vault" / "fontes-oficiais" / "basa-amazonia" / "reversao"
VBA_DIR = REVERSAO / "vba"

JSON_MODELS = [
    REVERSAO
    / "payload"
    / "AmazoniaNew-out"
    / "C$"
    / "Excel"
    / "AmazoniaRuralv6"
    / "Complementos"
    / "json_FIP_CONTROPER_modelo_02.json",
    REVERSAO
    / "payload"
    / "AmazoniaNew-out"
    / "C$"
    / "Excel"
    / "AmazoniaRuralv6"
    / "Complementos"
    / "json_FIP_CONTROPER_modelo_03.json",
    REVERSAO / "payload" / "Pronaf" / "json_FIP_CONTROPER_modelo_04.json",
]

EXPECTED_FORMS = {
    "amazonia_vba.txt": [
        "Frm_Abertura.frm",
        "Frm_Ag_Mun.frm",
        "APRESENTACAO.frm",
        "CONTRATACAO.frm",
        "Frm_Participantes.frm",
        "Frm_PesquisaCnae.frm",
        "Frm_PesquisaIncra.frm",
        "frm_CertidaoINCRA.frm",
        "Frm_ProgramaFinalidade.frm",
        "Frm_Empreendimentos.frm",
        "Frm_Classificacao_Solo.frm",
        "Frm_CalendarioAgric.frm",
        "Frm_Imoveis.frm",
        "Frm_Terras.frm",
        "Frm_VincularCAR.frm",
        "Frm_ValidaGreba.frm",
        "Frm_ExigenciaGlebas.frm",
        "Frm_Garantias.frm",
        "VincGarantias.frm",
        "Frm_SubTipoGarantias.frm",
        "Frm_BensManuais.frm",
        "Frm_MargemHipot.frm",
        "ENDIVIDAMENTO.frm",
        "Frm_Endividamento_Limite.frm",
        "Frm_GerarProposta.frm",
        "Copiar_DRE.frm",
    ],
    "pronaf_vba.txt": [
        "Frm_Abertura.frm",
        "Frm_AberturaLista.frm",
        "Frm_Participantes_Outros.frm",
        "ProgramaFinalidade02.frm",
        "Frm_Empreendimentos.frm",
        "Frm_GerarFIP_Lote.frm",
        "Frm_Municip_Empreend.frm",
    ],
    "projrural_vba.txt": [
        "TIR.frm",
        "Pecuaria.frm",
        "Veiculos.frm",
        "Alcada_OpLim.frm",
    ],
    "fcr_vba.txt": [
        "ParticPatrimonio.frm",
        "EndividamentoProjetista.frm",
        "Limite.frm",
    ],
    "checklist_vba.txt": [
        "Frm_ListaPartipantes01.frm",
        "Frm_ListaBens01.frm",
        "Form_LocalEnvio.frm",
    ],
}

EXPECTED_ACCDB_TABLES = [
    "DADOS_RURAL_PARTICIPANTES",
    "DADOS_RURAL_RELACIONAMENTO",
    "BD_AGENCIAS",
    "BD_MUNICIPIOS",
    "BD_CNAE",
    "BD_BENS",
    "BD_BENS_Manuais",
    "BD_BENS_SISGARANTIAS",
    "MARGEM_GARANTIA_CALC",
    "BD_FIP01_CONTROPER",
    "BD_FIP02_CONTROPER",
    "BD_FIP03_CONTROPER",
    "BD_FIP04_CONTROPER",
    "BD_CONTRATOS_CONTROPER_DESTINACAO",
    "BD_SCR",
    "BD_SCR_CONSOLIDADO",
    "BD_SERASA",
    "BD_CADIN",
    "BD_CIOB",
    "BD_BALANCO",
    "BD_DRE",
    "BD_FATURAMENTO",
    "BD_TERRAS",
    "BD_TERRAS_CAR",
    "BD_TERRAS_IMOVEIS",
    "BD_TERRAS_GOV_RESTRICAO",
    "BD_GLEBAS_PONTOS_TERRAS",
    "DAP",
    "DAP_TITULARES",
    "PORTAL_CIDADANIA_ASSENTADO",
    "MEI_PLANO",
]


def test_dto_re2_doc_exists_and_covers_all_layers():
    assert DOC.is_file(), "docs/design/MODELO-DADOS-OFICIAL-BASA.md ausente"
    text = DOC.read_text(encoding="utf-8")
    assert len(text) > 15_000, "Documento muito curto para cobrir formularios, .accdb, JSONs e comparacao"

    for marker in [
        "Camada 1",
        "Camada 2",
        "Camada 3",
        "Camada 4",
        "Camada 5",
        "MSysObjects",
        "MSysQueries",
        "FIP_CONTROPER",
        "MinimumViableProjectInputs",
        "FcoProjectInputs",
        "generate_efno_payload",
        "domain_fco.py",
    ]:
        assert marker in text, f"Secao/referencia obrigatoria ausente: {marker}"


def test_dto_re2_all_cited_vba_forms_exist_in_dumps():
    text = DOC.read_text(encoding="utf-8")
    for dump_name, forms in EXPECTED_FORMS.items():
        dump_path = VBA_DIR / dump_name
        assert dump_path.is_file(), f"Dump VBA ausente: {dump_path}"
        dump_text = dump_path.read_text(encoding="utf-8", errors="replace")
        for frm in forms:
            assert frm in text, f"Formulario {frm} ({dump_name}) nao citado em MODELO-DADOS-OFICIAL-BASA.md"
            assert f"VBA MACRO {frm}" in dump_text, f"Formulario {frm} nao existe em {dump_name}"


def test_dto_re2_all_accdb_tables_documented_and_present_in_vba():
    text = DOC.read_text(encoding="utf-8")
    all_vba = "\n".join(
        p.read_text(encoding="utf-8", errors="replace") for p in sorted(VBA_DIR.glob("*.txt"))
    )
    for tbl in EXPECTED_ACCDB_TABLES:
        assert tbl in text, f"Tabela Access {tbl} nao documentada em MODELO-DADOS-OFICIAL-BASA.md"
        assert re.search(rf"\b{re.escape(tbl)}\b", all_vba, re.IGNORECASE), (
            f"Tabela Access {tbl} nao encontrada nos dumps VBA"
        )


def test_dto_re2_all_fip_controper_json_top_and_nested_keys_documented():
    text = DOC.read_text(encoding="utf-8")
    for jpath in JSON_MODELS:
        assert jpath.is_file(), f"Modelo JSON oficial ausente: {jpath}"
        data = json.loads(jpath.read_text(encoding="utf-8"))
        # Todas as chaves raiz do JSON oficial devem estar citadas no documento
        for key in data.keys():
            assert key in text, f"Chave raiz '{key}' de {jpath.name} nao documentada"

        # Sub-blocos criticos de destinacoes[0]
        dest = data["destinacoes"][0]
        for subkey in [
            "codigoSubPrograma",
            "siglaAtividade",
            "siglaFinalidade",
            "recorSicor",
            "glebas",
            "liberacoes",
            "amortizacoes",
            "orcamentoAplicacao",
            "vinculaComCar",
            "numeroCar",
        ]:
            assert subkey in dest, f"Esperava '{subkey}' em {jpath.name}"
            assert subkey in text, f"Subchave '{subkey}' de {jpath.name} nao documentada"

    # Garantir registro dos typos oficiais e blocos evolutivos m03/m04
    for required in [
        "receitaBrutalAgropecuaria",
        "codigofaseCiclo",
        "contestacaoSocioAmbiental",
        "percentualBonusCAR",
        "idSubtipoGarantia",
        "idExigenciaClassificacao",
        "regraComprovacao",
    ]:
        assert required in text, f"Detalhe critico FIP_CONTROPER ausente: {required}"


def test_dto_re2_no_credentials_or_passwords_leaked_in_doc():
    text = DOC.read_text(encoding="utf-8")
    for forbidden in [
        "Database Password=",
        "PWD=",
        "service_role",
        "BEGIN PRIVATE KEY",
        "client_secret",
    ]:
        assert forbidden not in text, f"Padrao sensivel '{forbidden}' nao pode constar no documento"
