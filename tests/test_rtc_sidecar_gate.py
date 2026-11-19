"""Contrato/tripwire do gatilho F5 — sidecar ``desenvolveto-rtc``
(docs/vault/26_PLANO_RTC.md §6/§7-F5; ADR-007; TRIB-8 da fila).

A fila TRIB-8 condiciona a implementação do sidecar à fidelidade total
ao motor oficial ser exigida — default: pular e registrar a decisão.
Este teste trava os **dois lados** dessa decisão:

1. Estado atual (snapshot pinado ``150cccbe``, v1.6.1): nenhum gatilho
   atendido → ``adiar_fatia_f5``. É um TRIPWIRE deliberado: se o
   snapshot for regerado de um release RFB que publique alíquota com
   vigência pós-2026 (``ALIQUOTA_REFERENCIA``) ou popule
   ``ALIQUOTA_PADRAO``, o contrato quebra — **não "consertar" o teste**:
   é o sinal para reavaliar/executar a fatia F5 (ver §7-F5 e ADR-007).
2. Lógica do gate: gatilhos (ii)/(iii) de produto e a simulação do
   gatilho (i) disparam ``executar_fatia_f5``; snapshot ausente nunca
   quebra a avaliação (padrão fail-safe do projeto).
"""

import pytest

from src import rtc_sidecar_gate as gate


# ---------------------------------------------------------------------------
# Estado do snapshot pinado — tripwire do gatilho (i)
# ---------------------------------------------------------------------------
def test_snapshot_pinado_nao_dispara_gatilho_i():
    """TRIPWIRE: se quebrar após regeração do snapshot, a RFB publicou
    alíquotas oficiais pós-2026 → reavaliar a fatia F5 (não ajustar o
    teste para passar)."""
    res = gate.avaliar_gatilhos_f5()
    assert res["gatilhos"]["i_aliq_oficiais_pos_2026_na_base"] is False
    assert res["evidencias"]["aliquota_padrao_linhas"] == 0
    assert res["evidencias"]["aliquota_referencia_pos_2026_linhas"] == 0


def test_vigencia_max_do_snapshot_e_o_ano_teste():
    res = gate.avaliar_gatilhos_f5()
    assert res["evidencias"]["aliquota_referencia_vigencia_fim_max"] == "2026-12-31"


def test_decisao_atual_e_adior_f5_com_lastro():
    res = gate.avaliar_gatilhos_f5()
    assert res["sidecar_necessario"] is False
    assert res["decisao"] == "adiar_fatia_f5"
    ev = res["evidencias"]
    assert ev["snapshot_commit"] == "150cccbe414d4a5edea703e4f7a424af5aa222c7"
    assert "342/2026" in (ev["snapshot_portaria"] or "")
    assert "26_PLANO_RTC" in res["fonte"]
    assert "capacity check" in res["condicao_adicional"]


# ---------------------------------------------------------------------------
# Lógica do gate — gatilho (i) simulado
# ---------------------------------------------------------------------------
def _fake_load_factory(referencia=None, padrao=None):
    def _fake(nome):
        return {
            "aliquota_referencia": referencia or [],
            "aliquota_padrao": padrao or [],
        }.get(nome, [])

    return _fake


def test_gatilho_i_aliquota_referencia_pos_2026(monkeypatch):
    ref = [
        {"ALRE_FIM_VIGENCIA": "2026-12-31", "ALRE_INICIO_VIGENCIA": "2026-01-01"},
        {"ALRE_FIM_VIGENCIA": "2027-12-31", "ALRE_INICIO_VIGENCIA": "2027-01-01"},
    ]
    monkeypatch.setattr(gate, "load_table", _fake_load_factory(referencia=ref))
    res = gate.avaliar_gatilhos_f5()
    assert res["gatilhos"]["i_aliq_oficiais_pos_2026_na_base"] is True
    assert res["evidencias"]["aliquota_referencia_pos_2026_linhas"] == 1
    assert res["sidecar_necessario"] is True
    assert res["decisao"] == "executar_fatia_f5"


def test_gatilho_i_vigencia_estendida_alem_do_teste(monkeypatch):
    ref = [{"ALRE_FIM_VIGENCIA": "2028-12-31", "ALRE_INICIO_VIGENCIA": "2026-01-01"}]
    monkeypatch.setattr(gate, "load_table", _fake_load_factory(referencia=ref))
    res = gate.avaliar_gatilhos_f5()
    assert res["gatilhos"]["i_aliq_oficiais_pos_2026_na_base"] is True


def test_gatilho_i_aliquota_padrao_populada(monkeypatch):
    padrao = [{"ALPD_UF_CD": 17, "ALPD_VALOR": 0.1}]
    monkeypatch.setattr(gate, "load_table", _fake_load_factory(padrao=padrao))
    res = gate.avaliar_gatilhos_f5()
    assert res["gatilhos"]["i_aliq_oficiais_pos_2026_na_base"] is True
    assert res["evidencias"]["aliquota_padrao_linhas"] == 1


def test_ano_teste_isolado_nao_dispara(monkeypatch):
    ref = [{"ALRE_FIM_VIGENCIA": "2026-12-31", "ALRE_INICIO_VIGENCIA": "2026-01-01"}]
    monkeypatch.setattr(gate, "load_table", _fake_load_factory(referencia=ref))
    res = gate.avaliar_gatilhos_f5()
    assert res["gatilhos"]["i_aliq_oficiais_pos_2026_na_base"] is False


# ---------------------------------------------------------------------------
# Gatilhos (ii)/(iii) — decisões de produto
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "kwargs, chave",
    [
        ({"exigir_cclasstrib_oficial": True}, "ii_veredito_cclasstrib_oficial_exigido"),
        (
            {"exigir_calculo_assinado_memorial": True},
            "iii_calculo_assinado_rfb_no_memorial",
        ),
    ],
)
def test_gatilhos_de_produto_disparam_f5(monkeypatch, kwargs, chave):
    monkeypatch.setattr(gate, "load_table", _fake_load_factory())
    res = gate.avaliar_gatilhos_f5(**kwargs)
    assert res["gatilhos"][chave] is True
    assert res["sidecar_necessario"] is True
    assert res["decisao"] == "executar_fatia_f5"


def test_flags_falsas_nao_disparam(monkeypatch):
    monkeypatch.setattr(gate, "load_table", _fake_load_factory())
    res = gate.avaliar_gatilhos_f5(
        exigir_cclasstrib_oficial=False, exigir_calculo_assinado_memorial=False
    )
    assert res["sidecar_necessario"] is False
    assert res["decisao"] == "adiar_fatia_f5"


# ---------------------------------------------------------------------------
# Robustez — padrão fail-safe do projeto
# ---------------------------------------------------------------------------
def test_snapshot_ausente_nao_levanta(monkeypatch):
    monkeypatch.setattr(gate, "load_table", _fake_load_factory())
    monkeypatch.setattr(gate, "snapshot_provenance", lambda: {})
    res = gate.avaliar_gatilhos_f5()
    assert res["decisao"] == "adiar_fatia_f5"
    assert res["evidencias"]["snapshot_commit"] is None
    assert res["evidencias"]["aliquota_referencia_vigencia_fim_max"] is None
