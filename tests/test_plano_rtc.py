"""Contrato do entregável TRIB-1: docs/vault/26_PLANO_RTC.md.

Auditoria pedida na fila (#audit): mapear onde alíquotas/impostos entram no
fluxo de caixa (ICSD/VPL/TIR), avaliar as calculadoras oficiais da Receita
Federal (MIT, Java 21, LC 214/2025) e decidir sidecar vs port das tabelas —
sem implementar. Este teste trava a integridade estrutural do plano: se o
documento for apagado, renomeado ou tiver a decisão/lacunas/hashes removidos,
o gate quebra.
"""
from pathlib import Path

DOC = Path(__file__).resolve().parent.parent / "docs" / "vault" / "26_PLANO_RTC.md"


def _texto() -> str:
    assert DOC.is_file(), "docs/vault/26_PLANO_RTC.md ausente — entregável TRIB-1"
    return DOC.read_text(encoding="utf-8")


def test_plano_rtc_existe_e_nao_vazio():
    assert len(_texto()) > 5_000


def test_decisao_arquitetural_declarada():
    t = _texto()
    assert "Opção C" in t or "Op\u00e7\u00e3o C" in t
    # As três alternativas avaliadas aparecem na matriz
    for opcao in ("Sidecar API", "Port das tabelas", "H\u00edbrida"):
        assert opcao in t, f"alternativa ausente na matriz de decisão: {opcao}"


def test_mapa_tributario_cobre_pontos_de_contato():
    t = _texto()
    # A auditoria precisa amarrar impostos a ICSD/VPL/TIR — os blocos e nós
    # observados no engine têm que estar nomeados.
    for termo in (
        "deducoes_vendas",
        "impostos_giro",
        "ir_pago",
        "CFADS",
        "ICSD",
        "VPL",
        "TIR",
        "aliquota_icms_vendas",
        "regime_tributario",
        "regime_consumo",
        "reforma_tributaria_consumo",
    ):
        assert termo in t, f"ponto de contato não mapeado: {termo}"


def test_lacunas_g1_a_g8_documentadas():
    t = _texto()
    for i in range(1, 9):
        assert f"G{i}" in t, f"lacuna G{i} ausente"


def test_repositorios_e_portaria_referenciados():
    t = _texto()
    for ref in (
        "calculadora-rtc-regime-regular",
        "calculadora-rtc-simples-nacional",
        "calculadora-rtc-gerador-danfse",  # fora de escopo, mas citado
        "Portaria Cotec n\u00ba 342/2026",
        "MIT",
        "Java 21",
        "aliquota-uniao",
        "aliquota-uf",
        "aliquota-municipio",
        "aliquotasNominais",
        "LC n\u00ba 214/2025",
    ):
        assert ref in t, f"referência ausente: {ref}"


def test_hashes_oficiais_da_portaria_presentes():
    t = _texto()
    # Commits SHA-1 publicados no DOU — lastro de verificação.
    assert "150cccbe414d4a5edea703e4f7a424af5aa222c7" in t  # regime-regular
    assert "c5b0f01c8351c3f0d0795cc617b29d233e9f98df" in t  # simples-nacional
    # SHA-512 do zip do regime regular (prefixo e sufixo bastam como fingerprint)
    assert "bdd0c8501b59718cca5c52778fc7607a" in t
    assert "e4f32143" in t


def test_plano_e_plano_sem_implementacao():
    t = _texto()
    # Fases futuras nomeadas e guarda de não-implementação explícita
    for f in ("F1", "F2", "F5"):
        assert f in t
    assert "sem implementar" in t.lower() or "Nenhuma linha de c\u00f3digo" in t
    # Golden Master e opt-in preservados como guardrail
    assert "Golden" in t and "opt-in" in t
