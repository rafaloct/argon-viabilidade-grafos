"""Entidade & Motor Opt-in de Endividamento Prévio SCR (Quadro 12 Colunas)
e Restritivos na Data do Protocolo — BASA / SFN (GAP-05).

Fontes oficiais:
- ``obsidian-vault/Desenvolve TO/conhecimento/05-planilha-projeto-economico-e-roteiros-basa.md §4``
  (Quadro de Endividamento SCR — 12 colunas oficiais + inclusão de contratos BASA);
- ``docs/design/MOTOR-OFICIAL-BASA.md §5`` (``M_IntegraçãoRestritiva.bas``,
  ``ENDIV.CALC``, regra ``If (vlr_Prejuizo + vlr_Vencido) > 0 Then SCR_SN = "Sim"``)
  e ``§6.1 / §6.3`` (Travas 09/11/19/25, reconsulta no dia do protocolo e redutor
  de limite por rating de risco ``AA..H``).

Invariante Golden Master:
- Defaults vazios (``dividas_existentes_scr=[]``, ``restritivos={}``) produzem
  serviço prévio anual ``[0.0, ...]`` e ``ativo=False``, preservando bit a bit o
  Golden Master do ``FinancialViabilityDAG`` e o parecer padrão.
"""

from __future__ import annotations

import math
import unicodedata
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Tuple

from src import datas, numparse

# 12 colunas oficiais do Quadro de Endividamento — SCR (Quadro_de_endividamento_SCR.xlsx)
COLUNAS_QUADRO_SCR_OFICIAIS: Tuple[str, ...] = (
    "BANCO",
    "Nº CONTRATO",
    "VALOR (R$)",
    "TAXA DE JUROS",
    "FINALIDADE",
    "IMÓVEL OBJETO DO CRÉDITO",
    "GARANTIAS VINCULADAS",
    "NÚMERO DE PARCELAS",
    "VALOR DA PARCELA",
    "DATA PRÓX. PARCELA",
    "SALDO DEVEDOR",
    "DATA VENCIMENTO FINAL",
)

# Colunas adicionais de governança/crítica BASA (MOTOR-OFICIAL-BASA §5.2)
COLUNAS_GOVERNANCA_BASA: Tuple[str, ...] = (
    "BASA (S/N)",
    "VENCIDO (R$)",
    "PREJUÍZO (R$)",
)

# Rating de risco BASA (FCR.xlsm::PRINCIP!A436:D446 — MOTOR-OFICIAL-BASA §6.3B)
RATING_RISCO_BASA_ORDEM: Tuple[str, ...] = ("AA", "A", "B", "C", "D", "E", "F", "G", "H")
RATING_RISCO_BASA_REDUTOR: Dict[str, float] = {
    "AA": 1.00,
    "A": 0.95,
    "B": 0.90,
    "C": 0.85,
    "D": 0.00,
    "E": 0.00,
    "F": 0.00,
    "G": 0.00,
    "H": 0.00,
}
RATINGS_BLOQUEADOS = frozenset({"D", "E", "F", "G", "H"})

# Escala numérica PIOR_RISCO do motor oficial (1=AA … 9=H — MOTOR §6.1/§6.3)
RATING_RISCO_BASA_NUMERICO: Dict[int, str] = {
    i + 1: letra for i, letra in enumerate(RATING_RISCO_BASA_ORDEM)
}

# Textos que o BASA registra quando o titular ainda não tem risco calculado
# (normalização sem acento/caixa — MOTOR §6.1 #09/#25).
_RATINGS_SEM_RISCO_TXT = frozenset({
    "s/r", "src", "nc", "n/c", "nao calculado", "sem rating", "sem classificacao",
})

PERIODICIDADE_PARCELAS_ANO: Dict[str, int] = {
    "mensal": 12,
    "bimestral": 6,
    "trimestral": 4,
    "quadrimestral": 3,
    "semestral": 2,
    "anual": 1,
}

FONTE_NORMATIVA_SCR = (
    "Quadro de Endividamento SCR (BASA — 12 colunas oficiais, conhecimento/05 §4); "
    "Res. CMN nº 5.037/2022 (SCR); MOTOR-OFICIAL-BASA.md §5 "
    "(M_IntegraçãoRestritiva.bas, ENDIV.CALC) e §6.1/§6.3 "
    "(Travas 09/11/19/25, reconsulta na data do protocolo e Rating AA–H)"
)


def _to_float(
    val: Any,
    default: float = 0.0,
    errors: Optional[List[str]] = None,
    campo: str = "",
    **kw: Any,
) -> float:
    return numparse.to_float(val, default, errors=errors, campo=campo, **kw)


def _to_int(val: Any, default: int = 0) -> int:
    if val is None or isinstance(val, bool):
        return default
    try:
        return max(0, int(round(_to_float(val, float(default)))))
    except (TypeError, ValueError):
        return default


def _to_optional_bool(val: Any) -> Optional[bool]:
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    txt = str(val).strip().lower()
    if txt in ("true", "1", "sim", "s", "yes", "ok", "nada consta", "regular"):
        return True
    if txt in ("false", "0", "nao", "não", "n", "no", "restricao", "restrição", "irregular"):
        return False
    return None


def _classificar_rating_basa(raw: Any) -> Tuple[str, Optional[str]]:
    """Classifica o rating BASA informado.

    Retorna ``(status, letra)`` com ``status`` em
    ``{"ok", "ausente", "invalido", "sem_risco_calculado"}`` e ``letra`` a
    letra normalizada ``AA..H`` quando ``status == "ok"`` (``None`` demais).

    Aceita letras ``AA..H`` (case-insensitive) e a escala numérica oficial
    ``PIOR_RISCO 1..9`` (int, float inteiro como ``7.0`` ou string ``"7"``).
    Rejeita ``bool``, ``0``, ``10``, ``7.5`` e textos fora da escala.
    """
    if raw is None:
        return "ausente", None
    if isinstance(raw, bool):
        return "invalido", None
    if isinstance(raw, int):
        letra = RATING_RISCO_BASA_NUMERICO.get(raw)
        return ("ok", letra) if letra else ("invalido", None)
    if isinstance(raw, float):
        if raw.is_integer():
            letra = RATING_RISCO_BASA_NUMERICO.get(int(raw))
            if letra:
                return "ok", letra
        return "invalido", None
    txt = str(raw).strip()
    if not txt:
        return "ausente", None
    norm = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode().lower().strip()
    if "sem risco" in norm or norm in _RATINGS_SEM_RISCO_TXT:
        return "sem_risco_calculado", None
    up = txt.upper()
    if up in RATING_RISCO_BASA_REDUTOR:
        return "ok", up
    if txt.isdigit():
        letra = RATING_RISCO_BASA_NUMERICO.get(int(txt))
        return ("ok", letra) if letra else ("invalido", None)
    return "invalido", None


def _parse_date(val: Any) -> Optional[date]:
    """Interpreta datas ISO (YYYY-MM-DD) ou pt-BR (DD/MM/YYYY)."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    txt = str(val).strip()
    if not txt:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(txt[:10], fmt).date()
        except ValueError:
            continue
    return None


def _infer_basa_sn(banco: str, raw_basa_sn: Any) -> bool:
    parsed = _to_optional_bool(raw_basa_sn)
    if parsed is not None:
        return parsed
    b = banco.strip().lower()
    return ("basa" in b) or ("banco da amaz" in b)


def _projetar_servico_contrato(
    *,
    saldo_devedor_rs: float,
    taxa_juros_aa_pct: float,
    num_parcelas: int,
    valor_parcela_rs: float,
    periodicidade_parcela: str,
    desconsiderar_analise: bool,
    n_years: int,
) -> Tuple[List[float], List[float], List[float]]:
    """Projeta serviço anual (total, juros e amortização) de um contrato SCR.

    Convenção determinística (alinhada a ``ENDIV_1..20`` e ``CAPAG`` BASA):
    - Se ``desconsiderar_analise=True``: série zerada no CAPAG (mantida no quadro).
    - Se ``valor_parcela_rs > 0``: utiliza a prestação contratada para o número
      de parcelas restantes (ou estimadas via ``ceil(saldo / parcela)``),
      decompondo juros pela taxa periódica equivalente ``(1 + i_aa)^(1/m) - 1``
      e o restante em amortização do principal.
    - Se ``valor_parcela_rs == 0`` e ``saldo_devedor_rs > 0``: calcula prestação
      PRICE (ou linear se taxa 0) pelo número de parcelas restantes (fallback:
      1 ano na periodicidade informada).
    """
    zeros = [0.0] * n_years
    if desconsiderar_analise or n_years <= 0:
        return list(zeros), list(zeros), list(zeros)

    parc_por_ano = PERIODICIDADE_PARCELAS_ANO.get(periodicidade_parcela, 12)
    saldo = max(0.0, float(saldo_devedor_rs))
    v_parc = max(0.0, float(valor_parcela_rs))
    n_parc = max(0, int(num_parcelas))
    taxa_aa = max(0.0, float(taxa_juros_aa_pct)) / 100.0
    i_p = ((1.0 + taxa_aa) ** (1.0 / parc_por_ano) - 1.0) if taxa_aa > 0.0 else 0.0

    if v_parc <= 0.0 and saldo <= 0.0:
        return list(zeros), list(zeros), list(zeros)

    if n_parc <= 0:
        if v_parc > 0.0 and saldo > 0.0:
            n_parc = max(1, int(math.ceil(saldo / v_parc)))
        elif v_parc > 0.0:
            n_parc = parc_por_ano
        else:
            n_parc = parc_por_ano

    if v_parc <= 0.0:
        if i_p > 0.0:
            fator = (1.0 + i_p) ** n_parc
            v_parc = saldo * (i_p * fator) / (fator - 1.0)
        else:
            v_parc = saldo / n_parc

    servico_ano: List[float] = []
    juros_ano: List[float] = []
    amort_ano: List[float] = []

    saldo_atual = saldo
    restantes = n_parc

    for _ in range(n_years):
        if restantes <= 0:
            servico_ano.append(0.0)
            juros_ano.append(0.0)
            amort_ano.append(0.0)
            continue

        k = min(parc_por_ano, restantes)
        s_y = 0.0
        j_y = 0.0
        a_y = 0.0
        for _p in range(k):
            pagto = v_parc
            if saldo_atual > 0.0:
                juros_p = min(pagto, saldo_atual * i_p) if i_p > 0.0 else 0.0
                amort_p = min(saldo_atual, max(0.0, pagto - juros_p))
                saldo_atual = max(0.0, saldo_atual - amort_p)
            else:
                juros_p = 0.0
                amort_p = pagto
            s_y += pagto
            j_y += juros_p
            a_y += amort_p
        restantes -= k
        servico_ano.append(round(s_y, 2))
        juros_ano.append(round(j_y, 2))
        amort_ano.append(round(a_y, 2))

    return servico_ano, juros_ano, amort_ano


def normalizar_divida_scr(raw: Dict[str, Any], n_years: int = 6) -> Dict[str, Any]:
    """Normaliza uma linha do Quadro de Endividamento SCR (12 colunas oficiais + BASA)."""
    d = raw if isinstance(raw, dict) else {}
    errors: List[str] = []

    banco = str(d.get("banco") or d.get("instituicao") or "").strip()
    num_contrato = str(d.get("num_contrato") or d.get("numero_contrato") or "").strip()
    valor_contratado_rs = round(
        max(0.0, _to_float(
            d.get("valor_contratado_rs", d.get("valor_rs", 0.0)),
            errors=errors, campo="valor_contratado_rs",
        )),
        2,
    )
    taxa_juros = round(
        max(0.0, _to_float(
            d.get("taxa_juros", d.get("taxa_juros_aa", 0.0)),
            errors=errors, campo="taxa_juros", dot_thousands=False,
        )),
        4,
    )
    finalidade = str(d.get("finalidade") or "").strip()
    imovel_objeto = str(d.get("imovel_objeto") or d.get("imovel_objeto_credito") or "").strip()
    garantias_vinculadas = str(d.get("garantias_vinculadas") or "").strip()
    num_parcelas = _to_int(d.get("num_parcelas", d.get("numero_parcelas", 0)))
    valor_parcela_rs = round(
        max(0.0, _to_float(
            d.get("valor_parcela_rs", d.get("valor_parcela", 0.0)),
            errors=errors, campo="valor_parcela_rs",
        )),
        2,
    )
    data_prox_parcela = str(d.get("data_prox_parcela") or "").strip()
    saldo_devedor_rs = round(
        max(0.0, _to_float(
            d.get("saldo_devedor_rs", d.get("saldo_devedor", 0.0)),
            errors=errors, campo="saldo_devedor_rs",
        )),
        2,
    )
    data_vencimento_final = str(d.get("data_vencimento_final") or "").strip()

    basa_sn = _infer_basa_sn(banco, d.get("basa_sn"))
    vencido_rs = round(
        max(0.0, _to_float(d.get("vencido_rs", 0.0), errors=errors, campo="vencido_rs")),
        2,
    )
    prejuizo_rs = round(
        max(0.0, _to_float(d.get("prejuizo_rs", 0.0), errors=errors, campo="prejuizo_rs")),
        2,
    )

    periodicidade_raw = str(d.get("periodicidade_parcela") or "mensal").strip().lower()
    periodicidade = periodicidade_raw if periodicidade_raw in PERIODICIDADE_PARCELAS_ANO else "mensal"
    tipo_divida = str(d.get("tipo_divida") or "investimento").strip().lower()
    desconsiderar = bool(_to_optional_bool(d.get("desconsiderar_analise")) or False)

    servico_ano, juros_ano, amort_ano = _projetar_servico_contrato(
        saldo_devedor_rs=saldo_devedor_rs,
        taxa_juros_aa_pct=taxa_juros,
        num_parcelas=num_parcelas,
        valor_parcela_rs=valor_parcela_rs,
        periodicidade_parcela=periodicidade,
        desconsiderar_analise=desconsiderar,
        n_years=n_years,
    )

    return {
        # 12 colunas oficiais do Quadro de Endividamento SCR (conhecimento/05 §4)
        "banco": banco,
        "num_contrato": num_contrato,
        "valor_contratado_rs": valor_contratado_rs,
        "taxa_juros": taxa_juros,
        "finalidade": finalidade,
        "imovel_objeto": imovel_objeto,
        "garantias_vinculadas": garantias_vinculadas,
        "num_parcelas": num_parcelas,
        "valor_parcela_rs": valor_parcela_rs,
        "data_prox_parcela": data_prox_parcela,
        "saldo_devedor_rs": saldo_devedor_rs,
        "data_vencimento_final": data_vencimento_final,
        # Governança e crítica BASA (MOTOR-OFICIAL-BASA §5)
        "basa_sn": basa_sn,
        "vencido_rs": vencido_rs,
        "prejuizo_rs": prejuizo_rs,
        "periodicidade_parcela": periodicidade,
        "tipo_divida": tipo_divida,
        "desconsiderar_analise": desconsiderar,
        # Projeção anual para CFADS/CAPAG
        "servico_anual_rs": servico_ano,
        "juros_anuais_rs": juros_ano,
        "amortizacao_anual_rs": amort_ano,
        # Mensagens de parsing monetário (AUD-MET-04)
        "avisos_parse": errors,
    }


def avaliar_restritivos_protocolo(
    restritivos: Optional[Dict[str, Any]],
    *,
    total_vencido_rs: float = 0.0,
    total_prejuizo_rs: float = 0.0,
    autorizacao_scr_assinada: Optional[bool] = None,
    data_protocolo_ref: Optional[str] = None,
    fase_processo: str = "",
) -> Dict[str, Any]:
    """Avalia restritivos cadastrais (SERASA/CADIN/CIOB/SCR), regra de consulta
    na data do protocolo e trava de rating de risco BASA (AA..H).

    Regras oficiais mineradas (`MOTOR-OFICIAL-BASA.md §5.2, §6.1, §6.3B`):
    1. ``(vencido_rs + prejuizo_rs) > 0`` -> ``SCR_SN = "Sim"`` -> BLOQUEIO.
    2. ``rating_risco_basa in {"D", "E", "F", "G", "H"}`` -> redutor 0% -> BLOQUEIO
       ("PARTICIPANTE POSSUI RISCO MAIOR QUE C").
    3. ``SERASA / CADIN / CIOB`` com restrição ativa sem ``tratamento_restricao="ATENDIDO"``
       -> BLOQUEIO.
    4. ``data_protocolo > data_consulta`` -> ``consulta_vencida=True`` (exige
       reconsulta no dia da geração/protocolo — ``Frm_GerarProposta.frm`` L28856).
    """
    r = restritivos if isinstance(restritivos, dict) else {}

    # AUD-MET-16 (fail-closed): os totais vencido/prejuízo podem chegar como
    # string pt-BR ("R$ 1.500"), NaN/inf ou tipo inesperado. Passam pelo parser
    # único (numparse, AUD-MET-03); dado não finito/não parseável não pode zerar
    # a trava §5.2 silenciosamente nem estourar TypeError/500 — vira bloqueio
    # com alerta "revalidar consulta".
    parse_errors_vp: List[str] = []
    vencido_rs = round(
        max(0.0, numparse.to_float(
            total_vencido_rs, 0.0, errors=parse_errors_vp, campo="total_vencido_rs",
        )),
        2,
    )
    prejuizo_rs = round(
        max(0.0, numparse.to_float(
            total_prejuizo_rs, 0.0, errors=parse_errors_vp, campo="total_prejuizo_rs",
        )),
        2,
    )
    dados_vp_invalidos = bool(parse_errors_vp)

    informado = bool(r) or vencido_rs > 0.0 or prejuizo_rs > 0.0 or dados_vp_invalidos

    data_consulta_raw = str(r.get("data_consulta") or "").strip() or None
    dt_consulta = _parse_date(data_consulta_raw)
    data_consulta_invalida = bool(data_consulta_raw) and dt_consulta is None

    dt_protocolo = (
        _parse_date(r.get("data_protocolo"))
        or _parse_date(data_protocolo_ref)
        or datas.hoje()
    )
    data_protocolo_iso = dt_protocolo.isoformat()

    dias_defasagem: Optional[int] = None
    consulta_na_data: Optional[bool] = None
    consulta_vencida = False
    if dt_consulta is not None:
        dias_defasagem = (dt_protocolo - dt_consulta).days
        consulta_na_data = (dias_defasagem == 0)
        # AUD-MET-16: defasagem negativa (consulta no futuro) também é dado
        # inconsistente — exige revalidação, não só consulta no passado.
        consulta_vencida = (dias_defasagem != 0)
    elif data_consulta_invalida:
        # AUD-MET-16: data informada mas não parseável → fail-closed.
        consulta_vencida = True
        consulta_na_data = False

    serasa_ok = _to_optional_bool(r.get("serasa_ok"))
    cadin_ok = _to_optional_bool(r.get("cadin_ok"))
    ciob_ok = _to_optional_bool(r.get("ciob_ok"))
    scr_ok_input = _to_optional_bool(r.get("scr_ok"))

    soma_vp = round(vencido_rs + prejuizo_rs, 2)
    trava_vencido_prejuizo_ativa = soma_vp > 0.0
    scr_sn = "Sim" if trava_vencido_prejuizo_ativa or scr_ok_input is False else "Não"
    scr_ok = False if trava_vencido_prejuizo_ativa else scr_ok_input

    # Rating lido de ``rating_risco_basa`` ou, se ausente/vazio, de ``rating``
    # (None-check explícito: 0 é inválido, não ausente).
    raw_rating = r.get("rating_risco_basa")
    if raw_rating is None or (isinstance(raw_rating, str) and not raw_rating.strip()):
        raw_rating = r.get("rating")
    rating_status, rating_valido = _classificar_rating_basa(raw_rating)
    rating_pendente = rating_status != "ok"
    rating_raw = str(raw_rating).strip().upper() if raw_rating is not None else ""
    rating_invalido = rating_status == "invalido"
    rating_redutor_fator = RATING_RISCO_BASA_REDUTOR.get(rating_valido) if rating_valido else None
    rating_redutor_pct = round(rating_redutor_fator * 100.0, 1) if rating_redutor_fator is not None else None
    trava_rating_bloqueado = bool(rating_valido in RATINGS_BLOQUEADOS)

    tratamento_raw = str(r.get("tratamento_restricao") or "").strip().upper() or None
    tratamento_atendido = (tratamento_raw == "ATENDIDO")

    restricoes_cadastrais: List[str] = []
    if serasa_ok is False:
        restricoes_cadastrais.append("SERASA")
    if cadin_ok is False:
        restricoes_cadastrais.append("CADIN")
    if ciob_ok is False:
        restricoes_cadastrais.append("CIOB")

    restricoes_ativas = list(restricoes_cadastrais)
    if trava_vencido_prejuizo_ativa:
        restricoes_ativas.append("SCR (Vencido/Prejuízo)")
    elif scr_ok is False:
        restricoes_ativas.append("SCR")

    # Em fase de contratação, titular sem rating calculável bloqueia o
    # protocolo (MOTOR §6.1 #09/#25 — "titular sem risco calculado"); antes
    # disso é pendência/alerta explícito, nunca silêncio.
    fase = str(fase_processo or "").strip().lower()
    trava_rating_ausente_contratacao = bool(rating_pendente and fase == "contratacao")

    bloqueado_cadastral = bool(restricoes_cadastrais or (scr_ok is False and not trava_vencido_prejuizo_ativa)) and not tratamento_atendido
    bloqueado_protocolo = (
        trava_vencido_prejuizo_ativa
        or trava_rating_bloqueado
        or bloqueado_cadastral
        or trava_rating_ausente_contratacao
        or dados_vp_invalidos
    )

    pendencias_rating: List[str] = []
    if rating_pendente and not trava_rating_ausente_contratacao and informado:
        if rating_status == "sem_risco_calculado":
            pendencias_rating.append(
                "Titular consta 'sem risco calculado' no rating BASA — "
                "solicitar o cálculo do rating de risco (AA..H / 1..9) junto à "
                "agência antes da contratação (MOTOR §6.1 #09/#25)."
            )
        elif rating_status == "invalido":
            pendencias_rating.append(
                f"Rating de risco BASA '{rating_raw}' inválido — corrigir para a "
                "escala oficial AA..H (ou 1..9) antes da contratação (MOTOR §6.1 #09/#25)."
            )
        else:
            pendencias_rating.append(
                "Rating de risco BASA do titular não informado — pendente antes "
                "da contratação: informar rating AA..H (ou 1..9) junto à agência "
                "(MOTOR §6.1 #09/#25)."
            )

    motivos_bloqueio: List[str] = []
    if dados_vp_invalidos:
        motivos_bloqueio.append(
            "Totais de vencido/prejuízo SCR com dado inválido ou não finito "
            f"({'; '.join(parse_errors_vp)}) — a trava oficial "
            "(vencido + prejuízo) > 0 (MOTOR §5.2) não pôde ser verificada; "
            "fail-closed: revalidar a consulta SCR junto ao banco."
        )
    if trava_vencido_prejuizo_ativa:
        motivos_bloqueio.append(
            f"SCR com saldo vencido/prejuízo ativo (R$ {soma_vp:,.2f} > 0 — SCR_SN='Sim', trava BASA M_ProcessarSCR)."
        )
    if trava_rating_bloqueado and rating_valido:
        motivos_bloqueio.append(
            f"Rating de risco BASA '{rating_valido}' na faixa bloqueada D–H (redutor 0% — PARTICIPANTE POSSUI RISCO MAIOR QUE C)."
        )
    if bloqueado_cadastral:
        nomes = ", ".join(restricoes_cadastrais or ["SCR"])
        motivos_bloqueio.append(
            f"Restritivo cadastral ativo ({nomes}) sem tratamento formal 'ATENDIDO' na data do protocolo."
        )
    if trava_rating_ausente_contratacao:
        if rating_status == "sem_risco_calculado":
            motivos_bloqueio.append(
                "Titular sem risco calculado no rating BASA (MOTOR §6.1 #09/#25) — "
                "contratação bloqueada até o cálculo do rating de risco."
            )
        elif rating_status == "invalido":
            motivos_bloqueio.append(
                f"Rating de risco BASA '{rating_raw}' inválido (fora da escala oficial "
                "AA..H / 1..9) — contratação bloqueada (MOTOR §6.1 #09/#25)."
            )
        else:
            motivos_bloqueio.append(
                "Titular sem risco calculado — rating de risco BASA ausente "
                "(MOTOR §6.1 #09/#25); contratação bloqueada até informar rating AA..H (1..9)."
            )

    alertas: List[str] = []
    if dados_vp_invalidos:
        alertas.append(
            "Totais de vencido/prejuízo SCR inválidos — revalidar a consulta "
            "SCR antes de concluir a análise (MOTOR §5.2)."
        )
    if data_consulta_invalida:
        alertas.append(
            f"Data de consulta de restritivos inválida ('{data_consulta_raw}') — não foi "
            "possível confirmar a reconsulta no dia do protocolo; revalidar SERASA/CADIN/CIOB/SCR."
        )
    elif consulta_vencida and dt_consulta is not None and (dias_defasagem or 0) < 0:
        alertas.append(
            f"Data de consulta de restritivos no futuro ({dt_consulta.isoformat()} vs protocolo "
            f"{data_protocolo_iso}) — dado inconsistente; revalidar consulta SERASA/CADIN/CIOB/SCR "
            "no dia do protocolo."
        )
    elif consulta_vencida and dt_consulta is not None:
        alertas.append(
            f"Consulta de restritivos desatualizada ({dt_consulta.isoformat()} vs protocolo {data_protocolo_iso}; "
            f"{dias_defasagem} dia(s) de defasagem) — BASA exige reconsulta SERASA/CADIN/CIOB/SCR no dia do protocolo."
        )
    if autorizacao_scr_assinada is False:
        alertas.append(
            "Autorização de Consulta ao SCR (Res. CMN nº 5.037/2022) não assinada — anexo obrigatório da Carta Consulta/Projeto."
        )
    if rating_invalido:
        alertas.append(
            f"Rating informado '{rating_raw}' fora da escala oficial BASA (AA, A, B, C, D, E, F, G, H)."
        )
    if rating_valido in ("A", "B", "C") and rating_redutor_pct is not None:
        alertas.append(
            f"Rating de risco BASA '{rating_valido}' aplica redutor normativo de teto de crédito para {rating_redutor_pct:.0f}% (FCR::PRINCIP!A436:D446)."
        )
    alertas.extend(pendencias_rating)

    return {
        "informado": informado,
        "data_consulta": dt_consulta.isoformat() if dt_consulta else data_consulta_raw,
        "data_protocolo": data_protocolo_iso,
        "dias_defasagem_consulta": dias_defasagem,
        "consulta_na_data_protocolo": consulta_na_data,
        "consulta_vencida": consulta_vencida,
        "data_consulta_invalida": data_consulta_invalida,
        "totais_vencido_prejuizo_invalidos": dados_vp_invalidos,
        "serasa_ok": serasa_ok,
        "cadin_ok": cadin_ok,
        "ciob_ok": ciob_ok,
        "scr_ok": scr_ok,
        "scr_sn": scr_sn,
        "rating_risco_basa": rating_valido,
        "rating_status": rating_status,
        "rating_pendente": rating_pendente,
        "rating_informado_raw": rating_raw or None,
        "rating_redutor_fator": rating_redutor_fator,
        "rating_redutor_pct": rating_redutor_pct,
        "tratamento_restricao": tratamento_raw,
        "restricoes_ativas": restricoes_ativas,
        "trava_vencido_prejuizo_ativa": trava_vencido_prejuizo_ativa,
        "trava_rating_bloqueado": trava_rating_bloqueado,
        "trava_rating_ausente_contratacao": trava_rating_ausente_contratacao,
        "pendencias_rating": pendencias_rating,
        "bloqueado_por_restritivo_cadastral": bloqueado_cadastral,
        "bloqueado_protocolo": bloqueado_protocolo,
        "motivos_bloqueio": motivos_bloqueio,
        "alertas": alertas,
        "observacoes": str(r.get("observacoes") or "").strip() or None,
    }


def avaliar_endividamento_scr(
    dividas_existentes_scr: Optional[List[Dict[str, Any]]] = None,
    restritivos: Optional[Dict[str, Any]] = None,
    *,
    scr_data_base: Optional[str] = None,
    autorizacao_scr_assinada: Optional[bool] = None,
    n_years: int = 6,
    data_protocolo_ref: Optional[str] = None,
    deduzir_divida_previa_cfads: bool = True,
    fase_processo: str = "",
) -> Dict[str, Any]:
    """Consolida o Quadro de Endividamento SCR (12 colunas oficiais), projeção do
    serviço anual da dívida prévia para CFADS/CAPAG e avaliação de restritivos BASA."""
    lista_raw = list(dividas_existentes_scr) if isinstance(dividas_existentes_scr, (list, tuple)) else []
    dividas = [normalizar_divida_scr(item, n_years=n_years) for item in lista_raw if isinstance(item, dict)]

    qtd_contratos = len(dividas)
    qtd_basa = sum(1 for d in dividas if d["basa_sn"])
    qtd_outros = qtd_contratos - qtd_basa

    valor_contratado_total = round(sum(d["valor_contratado_rs"] for d in dividas), 2)
    saldo_devedor_total = round(sum(d["saldo_devedor_rs"] for d in dividas), 2)
    saldo_devedor_basa = round(sum(d["saldo_devedor_rs"] for d in dividas if d["basa_sn"]), 2)
    saldo_devedor_outros = round(saldo_devedor_total - saldo_devedor_basa, 2)
    total_vencido = round(sum(d["vencido_rs"] for d in dividas), 2)
    total_prejuizo = round(sum(d["prejuizo_rs"] for d in dividas), 2)
    soma_vp = round(total_vencido + total_prejuizo, 2)

    servico_anual = [
        round(sum(d["servico_anual_rs"][t] for d in dividas), 2)
        for t in range(n_years)
    ]
    juros_anuais = [
        round(sum(d["juros_anuais_rs"][t] for d in dividas), 2)
        for t in range(n_years)
    ]
    amort_anuais = [
        round(sum(d["amortizacao_anual_rs"][t] for d in dividas), 2)
        for t in range(n_years)
    ]
    servico_total_horizonte = round(sum(servico_anual), 2)
    servico_medio_anual = round(servico_total_horizonte / n_years, 2) if n_years > 0 else 0.0
    pico_servico_anual = round(max(servico_anual), 2) if servico_anual else 0.0

    rest_eval = avaliar_restritivos_protocolo(
        restritivos,
        total_vencido_rs=total_vencido,
        total_prejuizo_rs=total_prejuizo,
        autorizacao_scr_assinada=autorizacao_scr_assinada,
        data_protocolo_ref=data_protocolo_ref,
        fase_processo=fase_processo,
    )

    scr_db = str(scr_data_base or "").strip() or None
    ativo = bool(
        qtd_contratos > 0
        or rest_eval["informado"]
        or scr_db is not None
        or autorizacao_scr_assinada is not None
    )
    deducao_efetiva = bool(deduzir_divida_previa_cfads and any(v > 0.0 for v in servico_anual))

    alertas_parse = [
        f"Contrato {i + 1} ({d['banco'] or 'banco não informado'}): {msg}"
        for i, d in enumerate(dividas)
        for msg in (d.get("avisos_parse") or [])
    ]

    return {
        "alertas_parse": alertas_parse,
        "ativo": ativo,
        "deduzir_divida_previa_cfads": deducao_efetiva,
        "scr_data_base": scr_db,
        "autorizacao_scr_assinada": autorizacao_scr_assinada,
        "colunas_oficiais": list(COLUNAS_QUADRO_SCR_OFICIAIS),
        "colunas_governanca_basa": list(COLUNAS_GOVERNANCA_BASA),
        "dividas": dividas,
        "resumo": {
            "qtd_contratos": qtd_contratos,
            "qtd_contratos_basa": qtd_basa,
            "qtd_contratos_outros_bancos": qtd_outros,
            "valor_contratado_total_rs": valor_contratado_total,
            "saldo_devedor_total_rs": saldo_devedor_total,
            "saldo_devedor_basa_rs": saldo_devedor_basa,
            "saldo_devedor_outros_bancos_rs": saldo_devedor_outros,
            "total_vencido_rs": total_vencido,
            "total_prejuizo_rs": total_prejuizo,
            "soma_vencido_prejuizo_rs": soma_vp,
            "servico_anual_total_rs": servico_anual,
            "juros_anuais_previos_rs": juros_anuais,
            "amortizacao_anual_previa_rs": amort_anuais,
            "servico_total_horizonte_rs": servico_total_horizonte,
            "servico_medio_anual_rs": servico_medio_anual,
            "pico_servico_anual_rs": pico_servico_anual,
        },
        "restritivos": rest_eval,
        "fonte_normativa": FONTE_NORMATIVA_SCR,
    }
