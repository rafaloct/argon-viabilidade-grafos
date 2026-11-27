"""FILA-QMC-01 — sanidade CNAE × NCM e faixas setoriais (CNAE 2.0 + PIA/PAC).

Valida a tabela versionada ``src/cnae_ncm_sanidade.py`` e sua aplicação aos
casos-base do Tocantins: CNAE de referência válido na estrutura oficial,
NCM de 8 dígitos, concordância CNAE×NCM curada e coerência da faixa
setorial declarada × derivada da divisão CNAE.
"""

import pytest

from src import cnae_ncm_sanidade as san
from src import enrich
from src.presets_to import PRESETS_TO
from src.rtc_fonte import PRESET_NCM


def test_normalizar_cnae_niveis():
    assert san.normalizar_cnae("1013-9/01")["digitos"] == "1013901"
    assert san.normalizar_cnae("1013901")["normalizado"] == "1013-9/01"
    assert san.normalizar_cnae("10139")["nivel"] == "classe"
    assert san.normalizar_cnae("101")["nivel"] == "grupo"
    assert san.normalizar_cnae("10")["nivel"] == "divisao"
    assert san.normalizar_cnae("abc")["valido"] is False
    assert san.normalizar_cnae("")["valido"] is False


def test_secao_e_faixa_setorial():
    assert san.secao_cnae(10)["secao"] == "C"  # Indústrias de transformação (PIA)
    assert san.secao_cnae(1)["secao"] == "A"   # Agropecuária
    assert san.secao_cnae(43)["secao"] == "F"  # Construção
    assert san.secao_cnae(46)["secao"] == "G"  # Comércio (PAC)
    assert san.secao_cnae(97)["secao"] == "T"
    assert san.secao_cnae(0) is None and san.secao_cnae(98) is None
    assert san.setor_por_divisao(10) == "INDUSTRIA"
    assert san.setor_por_divisao(1) == "AGROPECUARIA"
    assert san.setor_por_divisao(46) == "COMERCIO"
    assert san.setor_por_divisao(43) == "SERVICOS"


def test_capitulo_ncm():
    assert san.capitulo_ncm("0210.20.00") == 2
    assert san.capitulo_ncm("85414300") == 85
    assert san.capitulo_ncm("021") is None
    assert san.capitulo_ncm(None) is None


def test_validar_cnae_ncm_conforme_e_divergente():
    v = san.validar_cnae_ncm("1013-9/01", "0210.20.00")
    assert v["concordancia"] == "conforme"
    assert v["cnae"]["divisao"] == 10 and v["ncm"]["capitulo"] == 2
    v2 = san.validar_cnae_ncm("1013-9/01", "8541.43.00")
    assert v2["concordancia"] == "divergente"
    assert v2["alertas"]
    # Divisão de serviço → informativo (mercadoria acompanha o serviço)
    v3 = san.validar_cnae_ncm("4321-5/00", "8541.43.00")
    assert v3["concordancia"] == "informativo"
    # Divisão sem curadoria → informativo/fora de escopo
    v4 = san.validar_cnae_ncm("6210-1/00", "0210.20.00")
    assert v4["concordancia"] == "informativo" and v4["regra"] == "divisao_sem_curadoria"


def test_preset_cnae_cobre_todos_os_casos_base():
    ids = {p["id"] for p in PRESETS_TO}
    assert set(san.PRESET_CNAE.keys()) == ids
    for pid, ref in san.PRESET_CNAE.items():
        norm = san.normalizar_cnae(ref["cnae"])
        assert norm["valido"], f"{pid}: CNAE {ref['cnae']} inválido"
        assert norm["nivel"] == "subclasse"
        assert ref["descricao"]


def test_presets_tem_metadado_sanidade():
    for p in PRESETS_TO:
        assert "cnae_referencia" in p, p["id"]
        s = p["sanidade_cnae_ncm"]
        assert s["presente"] is True
        assert s["versao_tabela"] == san.VERSAO_TABELA
        assert s["concordancia"] in ("conforme", "informativo")


def test_sanidade_presets_varredura_valida():
    itens = san.sanidade_presets()
    assert len(itens) == len(PRESETS_TO)
    for item in itens:
        assert item["valido"], f"{item['preset_id']}: {item.get('alertas')}"
        assert item["concordancia"] in ("conforme", "informativo")
        # Toda divergência de faixa setorial tolerada tem justificativa curada
        if item["setor_divergente"]:
            assert item["setor_divergente_tolerado"]
            assert item["justificativa_divergencia"]


def test_sanidade_setor_divergente_mel_documentado():
    item = next(i for i in san.sanidade_presets() if i["preset_id"] == "mel_abelhas")
    assert item["setor_divergente"] is True  # INDUSTRIA declarado × AGROPECUARIA derivado
    assert item["setor_divergente_tolerado"] is True
    assert "envas" in item["justificativa_divergencia"].lower()


def test_ncm_de_todo_preset_valido_e_conforme_ao_cnae():
    for pid, ref in san.PRESET_CNAE.items():
        ncm = PRESET_NCM[pid]["ncm"]
        v = san.validar_cnae_ncm(ref["cnae"], ncm)
        assert v["ncm"]["formato_valido"], pid
        assert v["concordancia"] in ("conforme", "informativo"), pid


def test_enrich_cnae_apicultura_corrigido():
    """0159801 é apicultura; 0159802 (animais de estimação) NÃO pode sugerir mel."""
    assert enrich.cadeia_from_cnae("0159801") == "mel_abelhas"
    assert enrich.cadeia_from_cnae("0159-8/01") == "mel_abelhas"
    assert enrich.cadeia_from_cnae("0159802") != "mel_abelhas"


def test_enrich_sugestao_traz_sanidade():
    data_sug = enrich.cadeia_from_cnae("1013901")
    assert data_sug == "charque_bovino"
    # validação ponta a ponta CNAE real × NCM do preset sugerido
    v = san.validar_cnae_ncm("1013-9/01", "0210.20.00")
    assert v["concordancia"] == "conforme"
