"""Motor de revisão pré-protocolo — porte pt-BR do FinClaw credit-DD-review.

Simula deterministicamente a due diligence de crédito que o gestor da linha de
fomento (BASA/FNO, BNDES, Pronampe, FINEP…) executaria sobre o resultado do
motor de viabilidade, antes de aceitar o protocolo do projeto empresarial.

``build_credit_review`` consome o dict retornado por
``FinancialViabilityDAG.evaluate`` (``kpis``) e os inputs MVPS (dataclass ou
dict) e produz um pacote estruturado em pt-BR com três severidades —
``bloqueadores`` (impedem o protocolo), ``verificacoes_prioritarias``
(ressalvas a resolver em análise) e ``atencao_geral`` (acompanhamento) — além
de gaps de evidência documental (checklist por linha), complementos
solicitados, perguntas ao cliente e mitigação sugerida.

Parecer final: ``travar`` se houver qualquer bloqueador;
``seguir_com_ressalvas`` se houver verificação prioritária; senão ``seguir``.

Padrão portado de
``.agents/skills/bank-t123-credit-dd-review/scripts/corporate_credit_review_points.py``
(dedupe preservando ordem, severidades, fail-visible): as mensagens são pt-BR
e cada achado carrega ``por_que_importa`` + ``como_resolver``.
"""

from __future__ import annotations

import dataclasses
import math
import os
from typing import Any, Dict, List, Optional, Tuple

from src.checklist_documental import (
    CHECKLIST_DOCUMENTAL,
    aplicar_checklist,
    resolver_linhas_do_projeto,
)
from src.checkup_basa import build_checkup_basa
from src.endividamento_scr import avaliar_endividamento_scr
from src.engine import (
    detect_missing_human_inputs,
    detect_template_default_inheritance,
)
from src.participantes_societario import avaliar_estrutura_societaria
from src.score_credito_5cs import build_score_prontidao_5cs
from src.socioambiental import build_pre_check_socioambiental

PARECER_SEGUIR = "seguir"
PARECER_RESSALVAS = "seguir_com_ressalvas"
PARECER_TRAVAR = "travar"

_ROTULOS_PARECER = {
    PARECER_SEGUIR: "SEGUIR PARA PROTOCOLO",
    PARECER_RESSALVAS: "SEGUIR COM RESSALVAS",
    PARECER_TRAVAR: "NÃO PROTOCOLAR",
}

DISCLAIMER_PARECER = (
    "Este parecer pré-protocolo é uma simulação automatizada de due diligence "
    "de crédito gerada pela plataforma Desenvolve TO. Não substitui a análise "
    "e a decisão do gestor da linha de fomento nem constitui compromisso de "
    "concessão de crédito. Confirme cada verificação e gap documental com o "
    "proponente antes do protocolo. Projetos cujo comprometimento do lucro "
    "operacional excede o teto oficial da linha (FNO 70% / PRONAF 80%, "
    "CRÍTICA!AB13) e cujo DSCR mínimo é inferior a 1,00 recebem o parecer "
    "\"NÃO PROTOCOLAR\"; com DSCR entre 1,00 e o equivalente ao teto, a "
    "verificação é uma ressalva forte."
)

# Feature flag (padrão ligada): AUD-MET-11 — comprometimento > teto E DSCR < 1
# vira bloqueador. Defina CREDIT_REVIEW_TRAVA_INSOLVENCIA=0 para restaurar o
# comportamento anterior (apenas ressalva) sem alterar fluxos existentes.
_FLAG_TRAVA_INSOLVENCIA = "CREDIT_REVIEW_TRAVA_INSOLVENCIA"
_VALORES_FLAG_DESLIGADA = {"0", "false", "off", "no", "nao", "não"}

# Ordem de apresentação das fases do processo de crédito nos gaps de evidência.
_ORDEM_FASES = ("cadastro", "projeto", "garantia", "licenciamento", "contratacao")

_PISO_DSCR_DEFAULT = 1.30
_CONTRAPARTIDA_MINIMA_PCT = 0.15
_TOLERANCIA_RESIDUO_USOS_FONTES = 0.01

# Seções núcleo do resultado do motor — ausência de conteúdo em todas indica
# que o projeto não foi efetivamente avaliado (fail-visible, nunca "seguir").
_SECOES_MOTOR = ("solvencia_bancaria", "indicadores_viabilidade", "usos_e_fontes")

# Fases do processo em que garantia abaixo do piso deixa de ser ressalva e vira bloqueador.
_FASES_GARANTIA_BLOQUEANTE = ("garantia", "contratacao")
_CODIGOS_GARANTIA = ("garantia_inicial_financiamento", "garantia_final_financiamento")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _inputs_dict(inp: Any) -> Dict[str, Any]:
    """Normaliza ``inp`` (dataclass MVPS ou dict) em dict de payload."""
    if inp is None:
        return {}
    if dataclasses.is_dataclass(inp):
        try:
            return dataclasses.asdict(inp)
        except Exception:
            return {}
    try:
        return dict(inp)
    except (TypeError, ValueError):
        return {}


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _nao_finito(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and not math.isfinite(v)


_KPIS_NUCLEO = (
    ("indicadores_viabilidade", "vpl_liquido_12aa_rs"),
    ("indicadores_viabilidade", "tir_interna_6_anos_pct"),
    ("indicadores_viabilidade", "vp_fluxos_descontados_rs"),
    ("solvencia_bancaria", "media_icsd_cfads"),
    ("solvencia_bancaria", "invariante_usos_fontes_residuo_rs"),
    ("usos_e_fontes", "financiamento_fomento_rs"),
    ("usos_e_fontes", "usos_total_rs"),
    ("usos_e_fontes", "fontes_total_rs"),
)


def _kpis_nao_finitos(result: Dict[str, Any]) -> List[str]:
    achados: List[str] = []
    for secao, chave in _KPIS_NUCLEO:
        if _nao_finito(_as_dict(result.get(secao)).get(chave)):
            achados.append(f"{secao}.{chave}")
    solv = _as_dict(result.get("solvencia_bancaria"))
    if _nao_finito(_as_dict(solv.get("politica")).get("dscr_minimo_observado")):
        achados.append("solvencia_bancaria.politica.dscr_minimo_observado")
    for chave in ("icsd_cfads_ano_a_ano", "icsd_ano_a_ano"):
        if any(_nao_finito(v) for v in _as_list(solv.get(chave))):
            achados.append(f"solvencia_bancaria.{chave}")
    return achados


def _as_dict(v: Any) -> Dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _as_list(v: Any) -> List[Any]:
    return list(v) if isinstance(v, (list, tuple)) else []


def _brl(valor: Any) -> str:
    """Formata em R$ pt-BR: separador de milhar '.', decimal ','."""
    if not _num(valor):
        return "—"
    return f"{float(valor):,.2f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _fmt_num(valor: Any, casas: int = 2) -> str:
    if not _num(valor):
        return "—"
    return f"{float(valor):.{casas}f}".replace(".", ",")


def _achado(item: str, por_que_importa: str, como_resolver: str) -> Dict[str, str]:
    return {
        "item": item,
        "por_que_importa": por_que_importa,
        "como_resolver": como_resolver,
    }


def _dedupe(items: List[str]) -> List[str]:
    """Dedupe de strings preservando ordem (padrão do skill FinClaw)."""
    seen = set()
    out: List[str] = []
    for item in items:
        text = str(item).strip()
        if text and text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _dedupe_achados(items: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Dedupe de achados por ``item``, preservando ordem."""
    seen = set()
    out: List[Dict[str, str]] = []
    for it in items:
        key = str(it.get("item", "")).strip()
        if key and key not in seen:
            seen.add(key)
            out.append(it)
    return out


def _elegivel_para_fase(
    linhas_elegiveis: List[Dict[str, Any]],
    chaves_checklist: set,
) -> Optional[Dict[str, Any]]:
    """Primeira linha elegível cuja chave de checklist tem gap na fase."""
    for linha in linhas_elegiveis:
        resolvidas = resolver_linhas_do_projeto(None, [linha])
        if any(chave in chaves_checklist for chave in resolvidas):
            return linha
    return linhas_elegiveis[0] if linhas_elegiveis else None


# ---------------------------------------------------------------------------
# Builders de severidade
# ---------------------------------------------------------------------------

def _trava_insolvencia_ativa() -> bool:
    return os.environ.get(_FLAG_TRAVA_INSOLVENCIA, "1").strip().lower() not in _VALORES_FLAG_DESLIGADA


def _comprometimento_excede_teto(checkup: Optional[Dict[str, Any]]) -> bool:
    ck = _as_dict(checkup)
    comp, teto = ck.get("comprometimento_maximo_pct"), ck.get("teto_comprometimento_pct")
    return _num(comp) and _num(teto) and comp > teto


def _achado_trava_nao_conforme(trava: Dict[str, Any]) -> Dict[str, str]:
    """Achado para trava Check_up ``NAO_CONFORME`` (garantias: MOTOR-OFICIAL §6.1 #02 / §6.2)."""
    codigo = str(trava.get("codigo") or "")
    garantia = codigo in _CODIGOS_GARANTIA
    return _achado(
        item=(
            f"Check_up BASA — {trava.get('indicador', codigo)} "
            f"({trava.get('valor_formatado', '—')}): {trava.get('veredito')}"
            + (f" — critério {trava.get('criterio_oficial')}." if trava.get("criterio_oficial") else ".")
        ),
        por_que_importa=(
            "Garantias abaixo do piso oficial (130% inicial / 167% total no FNO; regra PRONAF própria) "
            "levam à crítica 'APRESENTAR OUTRAS GARANTIAS' na análise do BASA."
            if garantia else
            str(trava.get("observacao") or "Trava oficial da aba Check_up do BASA não atendida.")
        ),
        como_resolver=(
            "Ofertar garantia real adicional (bens preexistentes), aval FGI/FGO/FAMPE ou "
            "fundo garantidor até atingir o piso da linha."
            if garantia else
            str(trava.get("observacao") or "Regularizar o indicador até enquadrar no critério oficial.")
        ),
    )


def _build_bloqueadores(
    missing: List[Dict[str, str]],
    solv: Dict[str, Any],
    enq_presente: bool,
    enq: Dict[str, Any],
    razao_social: str,
    cnpj: str,
    tem_resultado: bool,
    tem_divida: bool,
    endiv_scr: Optional[Dict[str, Any]] = None,
    estrutura_soc: Optional[Dict[str, Any]] = None,
    socio_packet: Optional[Dict[str, Any]] = None,
    kpis_nao_finitos: Optional[List[str]] = None,
    checkup: Optional[Dict[str, Any]] = None,
    fase_processo: str = "",
) -> List[Dict[str, str]]:
    itens: List[Dict[str, str]] = []

    if fase_processo in _FASES_GARANTIA_BLOQUEANTE:
        travas_map = _as_dict(_as_dict(checkup).get("travas_por_codigo"))
        for cod in _CODIGOS_GARANTIA:
            tr = _as_dict(travas_map.get(cod))
            if tr.get("status") == "NAO_CONFORME":
                itens.append(_achado_trava_nao_conforme(tr))

    if kpis_nao_finitos:
        itens.append(_achado(
            item="Resultado do motor inválido (NaN/∞) em KPI núcleo.",
            por_que_importa=(
                "Valor não-finito em " + ", ".join(kpis_nao_finitos) + " — "
                "toda comparação com NaN/∞ é falsa e nenhuma regra de crédito "
                "dispararia; um 'seguir' seria erro silencioso convertido em aprovação."
            ),
            como_resolver=(
                "Corrigir a entrada que gerou o valor inválido (divisão por zero, "
                "preço/TMA não numéricos) e reavaliar o projeto no motor."
            ),
        ))

    if not tem_resultado:
        itens.append(_achado(
            item=(
                "Resultado do motor de viabilidade ausente — reavaliar o "
                "projeto antes do protocolo."
            ),
            por_que_importa=(
                "Sem o resultado calculado (KPIs, solvência, usos e fontes) "
                "não há evidência para emitir parecer — um 'seguir' seria "
                "um sinal verde sem base."
            ),
            como_resolver=(
                "Executar/reavaliar o projeto no motor de viabilidade e "
                "reenviar o resultado à revisão."
            ),
        ))

    for m in missing:
        if not isinstance(m, dict):
            continue
        itens.append(_achado(
            item=f"Dado-raiz ausente: {m.get('pergunta_ao_usuario', m.get('node_id', ''))}",
            por_que_importa=(
                "Nó-raiz que nenhum conector público (CNPJ/IBGE/SEFAZ/RFB) "
                "consegue inferir — sem ele o projeto não pode ser avaliado "
                "nem protocolado junto ao gestor."
            ),
            como_resolver="Responder à Trilha / coleta WhatsApp.",
        ))

    media_icsd = solv.get("media_icsd_cfads")
    # Sem demanda de dívida (financiamento 0 e nenhum ICSD observado), o
    # motor emite media_icsd_cfads = 0.0 — não é insolvência, é projeto
    # integralmente próprio; o bloqueador só se aplica quando há dívida.
    if _num(media_icsd) and media_icsd < 1.0 and tem_divida:
        itens.append(_achado(
            item="Projeto não gera caixa suficiente para servir a dívida em nenhum cenário.",
            por_que_importa=(
                f"ICSD-CFADS médio de {_fmt_num(media_icsd)} < 1,00 — o CFADS "
                "não cobre o serviço da dívida, o que inviabiliza a operação "
                "sob qualquer política de crédito."
            ),
            como_resolver=(
                "Revisar premissas de receita/custos e renegociar prazo, "
                "carência ou alavancagem antes de qualquer protocolo."
            ),
        ))

    dscr_min = _as_dict(solv.get("politica")).get("dscr_minimo_observado")
    if (
        tem_divida and _trava_insolvencia_ativa() and _num(dscr_min) and dscr_min < 1.0
        and _comprometimento_excede_teto(checkup)
    ):
        ck = _as_dict(checkup)
        itens.append(_achado(
            item=(
                "Insolvência: comprometimento do lucro operacional acima do teto "
                "oficial e DSCR mínimo < 1,00 — projeto não paga a dívida."
            ),
            por_que_importa=(
                f"Comprometimento máximo de {_fmt_num(ck.get('comprometimento_maximo_pct'))}% "
                f"(teto {_fmt_num(ck.get('teto_comprometimento_pct'), 0)}%, "
                f"CRÍTICA!AB13) com DSCR mínimo de {_fmt_num(dscr_min)}× — a "
                "trava de aprovação do Check_up oficial reprova e o fluxo de "
                "caixa não cobre o serviço da dívida em ao menos um exercício."
            ),
            como_resolver=(
                "Revisar preço, volume e custos, alongar prazo/carência ou "
                "reduzir o financiamento até comprometimento ≤ teto e DSCR ≥ 1,00."
            ),
        ))

    residuo = solv.get("invariante_usos_fontes_residuo_rs")
    if _num(residuo) and abs(residuo) > _TOLERANCIA_RESIDUO_USOS_FONTES:
        itens.append(_achado(
            item="Usos ≠ Fontes — inconsistência interna do projeto.",
            por_que_importa=(
                f"O invariante contábil Usos = Fontes fecha com resíduo de "
                f"R$ {_brl(residuo)} — o dossiê seria devolvido na primeira "
                "conferência do gestor."
            ),
            como_resolver=(
                "Revisar os nós de usos e fontes no motor até o resíduo "
                "zerar (tolerância ± R$ 0,01)."
            ),
        ))

    if enq_presente:
        elegiveis = _as_list(enq.get("linhas_elegiveis"))
        if not elegiveis:
            itens.append(_achado(
                item="Nenhuma linha de crédito elegível — sem objeto de protocolo.",
                por_que_importa=(
                    "O enquadramento legal não retornou nenhuma linha "
                    "(FNO/FCO/FNE, BNDES, Pronampe, FINEP) para o porte, "
                    "setor e jurisdição do projeto."
                ),
                como_resolver=(
                    "Rever porte, setor, UF e inovação (PD&I) do projeto; "
                    "sem linha elegível não há objeto de protocolo."
                ),
            ))

    if not razao_social and not cnpj:
        itens.append(_achado(
            item="Proponente não identificado.",
            por_que_importa=(
                "Sem razão social nem CNPJ/CPF não há como abrir cadastro, "
                "consultar restrições ou protocolar a proposta."
            ),
            como_resolver="Responder à Trilha / coleta WhatsApp.",
        ))

    # GAP-05: Travas de bloqueio do Endividamento Prévio SCR e Restritivos BASA
    # (MOTOR-OFICIAL-BASA §5.2 M_ProcessarSCR_GravarParticipantes e §6.1/§6.3).
    scr = _as_dict(endiv_scr)
    scr_resumo = _as_dict(scr.get("resumo"))
    scr_rest = _as_dict(scr.get("restritivos"))

    if scr_rest.get("trava_vencido_prejuizo_ativa"):
        venc = float(scr_resumo.get("total_vencido_rs") or 0.0)
        prej = float(scr_resumo.get("total_prejuizo_rs") or 0.0)
        soma_vp = float(scr_resumo.get("soma_vencido_prejuizo_rs") or (venc + prej))
        itens.append(_achado(
            item=(
                f"SCR com saldo vencido ou em prejuízo ativo (R$ {_brl(soma_vp)} > 0) "
                "— bloqueio automático de protocolo BASA."
            ),
            por_que_importa=(
                f"Operações no SCR somam R$ {_brl(venc)} em vencido e R$ {_brl(prej)} em prejuízo. "
                "A regra oficial BASA (M_ProcessarSCR_GravarParticipantes: vlr_Prejuizo + vlr_Vencido > 0 "
                "-> SCR_SN='Sim'; PRINCIP!C639) bloqueia a concessão de crédito enquanto houver inadimplência ativa."
            ),
            como_resolver=(
                "Quitar ou renegociar os contratos vencidos/em prejuízo, aguardar baixa na data-base "
                "seguinte do SCR/Bacen ou juntar comprovante formal de quitação para tratamento da restrição."
            ),
        ))

    if scr_rest.get("trava_rating_bloqueado"):
        rating_basa = str(scr_rest.get("rating_risco_basa") or "")
        itens.append(_achado(
            item=(
                f"Rating de risco BASA '{rating_basa}' (faixa bloqueada D–H) "
                "— participante inelegível (risco maior que C)."
            ),
            por_que_importa=(
                "As travas oficiais BASA (PRINCIP!C637/C653 — PIOR_RISCO > 4 e FCR::PRINCIP!A436:D446) "
                "aplicam redutor de 0% e bloqueiam qualquer financiamento quando o rating é D, E, F, G ou H."
            ),
            como_resolver=(
                "Regularizar pendências cadastrais/financeiras e solicitar revisão do rating de risco "
                "junto à agência BASA antes do protocolo."
            ),
        ))

    # AUD-MET-12: em fase de contratação, rating ausente/inválido/"sem risco
    # calculado" do titular bloqueia (MOTOR §6.1 #09/#25). O achado de
    # trava_rating_bloqueado acima já cobre ratings válidos D..H; aqui só
    # entram pendências (rating_pendente => status != "ok").
    if fase_processo == "contratacao" and scr_rest.get("rating_pendente"):
        status_rt = scr_rest.get("rating_status")
        raw_rt = scr_rest.get("rating_informado_raw")
        if status_rt == "sem_risco_calculado":
            rotulo = "consta 'sem risco calculado' no rating BASA"
        elif status_rt == "invalido":
            rotulo = f"tem rating de risco BASA inválido ('{raw_rt}')"
        else:
            rotulo = "não tem rating de risco BASA informado"
        itens.append(_achado(
            item=(
                f"Titular {rotulo} — contratação bloqueada "
                "(MOTOR §6.1 #09/#25: 'titular sem risco calculado')."
            ),
            por_que_importa=(
                "As travas oficiais BASA #09/#25 (PIOR_RISCO — MOTOR §6.1) bloqueiam a "
                "contratação quando o titular está sem risco calculado ou com rating fora "
                "da escala oficial AA..H (numérica 1..9), mesmo sem apontamento cadastral."
            ),
            como_resolver=(
                "Obter/registrar o rating de risco do titular na escala AA..H (ou 1..9) "
                "junto à agência BASA antes da contratação."
            ),
        ))

    if scr_rest.get("bloqueado_por_restritivo_cadastral"):
        ativos_cad = [
            x for x in _as_list(scr_rest.get("restricoes_ativas"))
            if "Vencido/Prejuízo" not in str(x)
        ]
        nomes_cad = ", ".join(str(x) for x in ativos_cad) or "SERASA/CADIN/CIOB"
        itens.append(_achado(
            item=(
                f"Restritivo cadastral ativo na data do protocolo ({nomes_cad}) "
                "— bloqueia emissão da proposta."
            ),
            por_que_importa=(
                "A trava 19 da crítica BASA (PRINCIP!C647 — INDICADOR_RESTRICAO=TRUE sem "
                "Analise_TratamentoRestricao='ATENDIDO') impede a emissão da proposta com apontamento ativo."
            ),
            como_resolver=(
                f"Regularizar os apontamentos em {nomes_cad} e executar nova consulta limpa "
                "na data do protocolo (ou anexar despacho formal de tratamento 'ATENDIDO')."
            ),
        ))

    # GAP-06: Bloqueios societários (servidor federal em FNO, outorga conjugal
    # recusada/ausente para avalistas/anuentes e Carta de Anuência Anexo 12).
    est_soc = _as_dict(estrutura_soc)
    for bloq_msg in _as_list(est_soc.get("bloqueios")):
        txt_bloq = str(bloq_msg or "").strip()
        if not txt_bloq:
            continue
        if "servidor público federal" in txt_bloq.lower():
            por_que = (
                "A NP 438 Anexo 10 veda a contratação com recursos do FNO quando sócio-administrador "
                "ocupa cargo ou função como servidor público federal."
            )
            como = "Alterar o quadro de administração societária ou substituir a fonte de financiamento."
        elif "anuência" in txt_bloq.lower() or "anuencia" in txt_bloq.lower():
            por_que = (
                "A Carta de Anuência (Anexo 12 BASA) em imóvel de terceiros exige assinatura do "
                "proprietário e assinatura obrigatória do cônjuge/companheiro(a) — a ausência invalida o documento."
            )
            como = "Colher Carta de Anuência assinada pelo proprietário e pelo cônjuge, com registro em cartório."
        else:
            por_que = (
                "Nos termos do Art. 1.647 do Código Civil e das normas operacionais BASA, avalistas, "
                "garantidores e anuentes casados (exceto separação absoluta) exigem outorga conjugal."
            )
            como = "Colher outorga conjugal (assinatura do cônjuge/companheiro) nos instrumentos de garantia/aval."
        itens.append(_achado(item=txt_bloq, por_que_importa=por_que, como_resolver=como))

    # GAP-07: Bloqueios BASA Ambiental 2026 / Geodésia SIRGAS2000 (NP 440) / ASG (NP 415)
    # quando bloco socioambiental explícito for informado pelo proponente.
    conf_2026 = _as_dict(_as_dict(socio_packet).get("conformidade_basa_2026"))
    for bloq_amb in _as_list(conf_2026.get("bloqueios")):
        txt_amb = str(bloq_amb or "").strip()
        if not txt_amb:
            continue
        itens.append(_achado(
            item=f"BASA Ambiental / NP 440 / ASG: {txt_amb}",
            por_que_importa=(
                "O portal BASA Ambiental (obrigatório desde 06/07/2026, validade 90 dias no SICAR) "
                "e a NP 440 (SIRGAS2000 >= 6 casas, altitude ortométrica e .shp) travam o envio "
                "da proposta quando há pendência bloqueante."
            ),
            como_resolver="Regularizar a pendência socioambiental/geodésica no portal BASA Ambiental antes do protocolo.",
        ))

    return _dedupe_achados(itens)


def _build_verificacoes(
    solv: Dict[str, Any],
    politica: Dict[str, Any],
    indic: Dict[str, Any],
    usos: Dict[str, Any],
    aud: Dict[str, Any],
    template: Dict[str, Any],
    checkup: Optional[Dict[str, Any]] = None,
    tem_divida: bool = True,
    endiv_scr: Optional[Dict[str, Any]] = None,
    estrutura_soc: Optional[Dict[str, Any]] = None,
    socio_packet: Optional[Dict[str, Any]] = None,
    fase_processo: str = "",
) -> List[Dict[str, str]]:
    itens: List[Dict[str, str]] = []

    piso = politica.get("piso_dscr")
    piso = piso if _num(piso) else _PISO_DSCR_DEFAULT
    anos_abaixo = _as_list(politica.get("anos_abaixo_do_piso"))
    if anos_abaixo:
        anos_txt = ", ".join(str(a) for a in anos_abaixo)
        itens.append(_achado(
            item=(
                f"ICSD-CFADS abaixo do piso {_fmt_num(piso)} no(s) ano(s) "
                f"{anos_txt} — renegociar prazo/carência ou alavancagem."
            ),
            por_que_importa=(
                "O gestor aplica o piso de DSCR ano a ano: um único "
                "exercício abaixo do mínimo já embarga a aprovação na "
                "política de crédito."
            ),
            como_resolver=(
                f"Alongar prazo/carência ou reduzir a alavancagem até o "
                f"ICSD-CFADS ficar ≥ {_fmt_num(piso)} em todos os anos."
            ),
        ))

    travas_map = _as_dict(_as_dict(checkup).get("travas_por_codigo"))

    # GAP-02 (DIV-02): Trava oficial #12 do Check_up BASA — comprometimento da
    # disponibilidade bruta ≤ 70% (DSCR ≥ 1,43×) ou ≤ 80% no PRONAF (DSCR ≥ 1,25×).
    trava_comp = _as_dict(travas_map.get("comprometimento_disponibilidade_bruta"))
    if tem_divida and trava_comp.get("veredito") == "Insatisfatório":
        teto_comp = _as_dict(checkup).get("teto_comprometimento_pct", 70.0)
        dscr_eq = _as_dict(checkup).get("dscr_minimo_basa_equivalente", 1.43)
        dscr_obs = politica.get("dscr_minimo_observado")
        forte = (
            _trava_insolvencia_ativa() and _num(dscr_obs) and dscr_obs >= 1.0
            and _comprometimento_excede_teto(checkup)
        )
        itens.append(_achado(
            item=(
                f"{'RESSALVA FORTE — ' if forte else ''}"
                f"Check_up BASA — Comprometimento da disponibilidade bruta "
                f"({trava_comp.get('valor_formatado', '—')}) Insatisfatório "
                f"(acima do teto oficial de {_fmt_num(teto_comp, 0)}% / DSCR ≥ {_fmt_num(dscr_eq)}×)."
            ),
            por_que_importa=(
                "Na planilha oficial BASA (Cap_Pag!V27 = 70% / PRONAF 80%), "
                "projetos com DSCR entre 1,30× e 1,42× já são classificados como "
                "Insatisfatório no Check_up mesmo atendendo o piso genérico de 1,30×."
            ),
            como_resolver=(
                f"Alongar prazo/carência, reforçar aporte próprio ou revisar "
                f"margens até reduzir o comprometimento para ≤ {_fmt_num(teto_comp, 0)}% "
                f"(DSCR ≥ {_fmt_num(dscr_eq)}×)."
            ),
        ))

    # GAP-02: Trava #3 (Capital de Giro / Financiamento > 1/3 FNO / > 30% FINAME)
    trava_giro = _as_dict(travas_map.get("capital_giro_financiamento"))
    if trava_giro.get("status") == "NAO_CONFORME":
        itens.append(_achado(
            item=(
                f"Check_up BASA — Capital de Giro / Financiamento "
                f"({trava_giro.get('valor_formatado', '—')}): {trava_giro.get('veredito')}."
            ),
            por_que_importa=(
                "A trava #3 da aba Check_up BASA limita o capital de giro "
                "associado ao teto da linha: 1/3 do financiamento total no FNO 2026; "
                "30% no FCO e no FINAME."
            ),
            como_resolver=(
                "Reduzir a parcela de giro financiada ou recompor com capital "
                "próprio até enquadrar no limite da linha."
            ),
        ))

    # GAP-02: Trava #4 (Capital Social / Endividamento < 30% — só dispara quando informado)
    trava_cs = _as_dict(travas_map.get("capital_social_endividamento"))
    if trava_cs.get("veredito") == "Insuficiente":
        itens.append(_achado(
            item=(
                f"Check_up BASA — Capital Social / Endividamento "
                f"({trava_cs.get('valor_formatado', '—')}) Insuficiente (< 30%)."
            ),
            por_que_importa=(
                "A trava #4 do Check_up BASA exige capital social integralizado "
                "equivalente a pelo menos 30% do endividamento financiado."
            ),
            como_resolver=(
                "Promover aumento e integralização do capital social via "
                "alteração contratual antes da contratação."
            ),
        ))

    # GAP-02: Trava #5 (Relação Rédito / Receita < 10%)
    trava_red = _as_dict(travas_map.get("redito_receita"))
    if trava_red.get("veredito") == "Insatisfatório":
        itens.append(_achado(
            item=(
                f"Check_up BASA — Relação Rédito / Receita "
                f"({trava_red.get('valor_formatado', '—')}) Insatisfatório (< 10%)."
            ),
            por_que_importa=(
                "A trava #5 do Check_up BASA exige relação LAIR/Receita ≥ 10% "
                "na estabilização operacional."
            ),
            como_resolver=(
                "Revisar preços de venda, mix de produtos, escala produtiva ou "
                "estrutura de custos fixos e variáveis."
            ),
        ))

    vpl = indic.get("vpl_liquido_12aa_rs")
    if _num(vpl) and vpl < 0:
        itens.append(_achado(
            item="VPL negativo — projeto destrói valor sob a TMA.",
            por_que_importa=(
                f"VPL de R$ {_brl(vpl)} no horizonte do projeto (6 anos): o projeto "
                "não remunera o capital investido ao custo de oportunidade "
                "adotado."
            ),
            como_resolver=(
                "Revisar premissas de receita, CAPEX e TMA; considerar "
                "subvenções ou linhas com custo menor antes de protocolar."
            ),
        ))

    tir = indic.get("tir_interna_6_anos_pct")
    tma = aud.get("tma_efetiva_aa")
    if _num(tir):
        if _num(tma) and tir < tma * 100:
            itens.append(_achado(
                item=(
                    f"TIR de 6 anos ({_fmt_num(tir, 1)}% a.a.) abaixo da TMA "
                    f"adotada ({_fmt_num(tma * 100, 1)}% a.a.)."
                ),
                por_que_importa=(
                    "O projeto não remunera o custo de oportunidade do "
                    "capital no horizonte analisado."
                ),
                como_resolver=(
                    "Revisar receita, CAPEX e TMA; avaliar redução da "
                    "alavancagem ou fontes mais baratas."
                ),
            ))
        elif not _num(tma) and tir < 0:
            itens.append(_achado(
                item=(
                    f"TIR de 6 anos negativa ({_fmt_num(tir, 1)}% a.a.) — "
                    "projeto destrói valor em qualquer custo de capital."
                ),
                por_que_importa=(
                    "Sem TMA no resultado não é possível confrontar, mas "
                    "TIR negativa já evidencia inviabilidade econômica."
                ),
                como_resolver=(
                    "Revisar premissas do fluxo de caixa antes de protocolar."
                ),
            ))
    elif indic.get("tir_status") in ("indefinida", "multiplas_raizes"):
        _tir_status = indic["tir_status"]
        _raizes = _as_list(indic.get("tir_raizes_pct"))
        _raizes_txt = (
            " — raízes em " + " e ".join(f"{_fmt_num(r, 2)}%" for r in _raizes)
            if _raizes else ""
        )
        _tirm_txt = (
            f" A TIRM (MIRR) de {_fmt_num(indic.get('tir_modificada_6_anos_pct'), 2)}% a.a. "
            "é a métrica bancária canônica para este fluxo."
            if isinstance(indic.get("tir_modificada_6_anos_pct"), (int, float)) else ""
        )
        itens.append(_achado(
            item=(
                "TIR indefinida: o fluxo de caixa não admite taxa de retorno "
                "(sem inversão de sinal ou sem raiz real)."
                if _tir_status == "indefinida" else
                f"TIR ambígua por múltiplas raízes{_raizes_txt} (fluxo não convencional)."
            ),
            por_que_importa=(
                "Reportar 0% seria incorreto; o indicador foi suprimido e a "
                "decisão de crédito deve se apoiar no VPL e no ICSD."
            ),
            como_resolver=(
                "Fundamentar o parecer no VPL descontado à TMA e na "
                "capacidade de pagamento (ICSD/DSCR), não na TIR." + _tirm_txt
            ),
        ))

    produto_base = template.get("produto_base_template") or "caso-base"
    for s in _as_list(template.get("campos_suspeitos")):
        if not isinstance(s, dict):
            continue
        campo = s.get("campo", "")
        status = s.get("status") or "REQUIRES_CONFIRMATION"
        itens.append(_achado(
            item=(
                f"Parâmetro '{campo}' possivelmente herdado do caso-base "
                f"'{produto_base}' — confirmar com o empreendedor."
            ),
            por_que_importa=(
                f"{s.get('motivo', 'valor do caso-base')} (status {status}). "
                "Parâmetros técnicos herdados do modelo distorcem receita, "
                "custos e a própria elegibilidade."
            ),
            como_resolver=(
                "Revisar o parâmetro técnico com o empreendedor antes do "
                "protocolo."
            ),
        ))

    margem = solv.get("margem_liquida_media_pct")
    if _num(margem) and margem < 0:
        itens.append(_achado(
            item="Margem líquida média negativa.",
            por_que_importa=(
                f"Margem líquida média de {_fmt_num(margem, 1)}% no horizonte "
                "— o projeto opera com prejuízo recorrente."
            ),
            como_resolver=(
                "Revisar preços, ficha técnica e custos fixos/variáveis com "
                "o empreendedor."
            ),
        ))

    fin = usos.get("financiamento_fomento_rs")
    usos_total = usos.get("usos_total_rs")
    if _num(fin):
        if fin < 0:
            itens.append(_achado(
                item=(
                    f"Demanda de financiamento negativa (R$ {_brl(fin)}) — "
                    "inconsistente."
                ),
                por_que_importa=(
                    "Financiamento de fomento negativo indica erro na "
                    "montagem de usos e fontes."
                ),
                como_resolver="Revisar os nós de usos e fontes no motor.",
            ))
        elif _num(usos_total) and fin > usos_total:
            itens.append(_achado(
                item=(
                    f"Financiamento de fomento (R$ {_brl(fin)}) excede os "
                    f"usos totais (R$ {_brl(usos_total)}) — demanda "
                    "inconsistente."
                ),
                por_que_importa=(
                    "Nenhuma linha libera mais do que o total dos usos do "
                    "projeto; a demanda está incoerente."
                ),
                como_resolver=(
                    "Revisar percentual de financiamento e composição dos "
                    "usos antes de protocolar."
                ),
            ))

    # GAP-05: Verificações prioritárias de restritivos na data do protocolo e
    # autorização SCR (Res. CMN nº 5.037/2022).
    scr = _as_dict(endiv_scr)
    scr_rest = _as_dict(scr.get("restritivos"))
    if scr_rest.get("consulta_vencida"):
        dt_cons = scr_rest.get("data_consulta") or "—"
        dt_prot = scr_rest.get("data_protocolo") or "—"
        dias_def = scr_rest.get("dias_defasagem_consulta")
        if isinstance(dias_def, int):
            defas_txt = (
                f"; {dias_def} dia(s) de defasagem" if dias_def >= 0
                else "; data da consulta POSTERIOR ao protocolo"
            )
        else:
            defas_txt = "; data da consulta inválida/inconsistente"
        itens.append(_achado(
            item=(
                f"Consulta de restritivos (SERASA/CADIN/CIOB/SCR) fora da data do protocolo "
                f"({dt_cons} vs {dt_prot}{defas_txt}) — reconsulta obrigatória."
            ),
            por_que_importa=(
                "A regra oficial BASA (Frm_GerarProposta.frm L28856 / PRINCIP!C647: "
                "HOJE > data_consulta_mais_antiga) exige que as consultas restritivas sejam "
                "renovadas no próprio dia da geração/protocolo da proposta."
            ),
            como_resolver=(
                "Executar nova consulta consolidada (SERASA, CADIN, CIOB e SCR) na data do "
                "protocolo e atualizar data_consulta antes do envio ao banco."
            ),
        ))

    # AUD-MET-12: antes da contratação, rating ausente/inválido/"sem risco
    # calculado" é pendência explícita de verificação (nunca silêncio).
    if fase_processo != "contratacao" and scr_rest.get("rating_pendente") and scr_rest.get("informado"):
        pend_rt = _as_list(scr_rest.get("pendencias_rating"))
        itens.append(_achado(
            item=(
                "Rating de risco BASA do titular pendente — informar antes da "
                "contratação (escala AA..H ou 1..9)."
            ),
            por_que_importa=(
                str(pend_rt[0]) if pend_rt else
                "MOTOR §6.1 #09/#25: titular sem risco calculado não contrata — "
                "a pendência precisa estar resolvida na fase de contratação."
            ),
            como_resolver=(
                "Obter/registrar o rating de risco do titular na escala AA..H "
                "(ou 1..9) junto à agência BASA antes da contratação."
            ),
        ))

    if scr.get("autorizacao_scr_assinada") is False:
        itens.append(_achado(
            item=(
                "Autorização de Consulta ao SCR (Res. CMN nº 5.037/2022) não assinada "
                "— anexo obrigatório do dossiê."
            ),
            por_que_importa=(
                "O Roteiro Carta Consulta BASA (Anexo 4) exige autorização expressa de consulta "
                "ao SCR/Bacen assinada pelo proponente e dirigentes para apuração de endividamento."
            ),
            como_resolver=(
                "Colher assinatura na Autorização de Consulta ao SCR (Res. CMN nº 5.037/2022) "
                "e anexar ao dossiê de protocolo."
            ),
        ))

    for msg_parse in _as_list(scr.get("alertas_parse")):
        txt_parse = str(msg_parse or "").strip()
        if not txt_parse:
            continue
        itens.append(_achado(
            item=f"Valor monetário do Quadro SCR não interpretável ({txt_parse}).",
            por_que_importa=(
                "O campo não pôde ser convertido e entrou como zero: a dívida prévia pode "
                "estar subestimada no cômputo de CAPAG/CFADS e no serviço anual da dívida."
            ),
            como_resolver=(
                "Reinformar o valor no formato pt-BR 1.234,56 (ex.: R$ 250.000,00) "
                "no Quadro de Endividamento SCR."
            ),
        ))

    # GAP-06: Pendências e inconsistências societárias (outorga conjugal pendente,
    # Carta de Anuência Anexo 12 pendente, NP 438 Anexo 10, capital social).
    est_soc = _as_dict(estrutura_soc)
    for pend in _as_list(est_soc.get("pendencias")):
        txt_pend = str(pend or "").strip()
        if not txt_pend:
            continue
        itens.append(_achado(
            item=txt_pend,
            por_que_importa=(
                "Exigência cadastral e jurídica de formalização do BASA (Roteiro Carta Consulta "
                "Blocos 1–3, NP 438 Anexo 10 e Anexo 12 Carta de Anuência / outorga conjugal)."
            ),
            como_resolver="Completar o dado/declaração dos participantes antes do protocolo bancário.",
        ))
    for alerta in _as_list(est_soc.get("alertas")):
        txt_al = str(alerta or "").strip()
        if not txt_al:
            continue
        itens.append(_achado(
            item=f"Estrutura societária / Capital Social: {txt_al}",
            por_que_importa=(
                "Divergências entre capital autorizado/subscrito/integralizado ou soma de "
                "quotas diferente de 100% geram devolução na conferência do Contrato Social."
            ),
            como_resolver="Conferir a última alteração do Contrato/Estatuto Social e alinhar os valores.",
        ))

    # GAP-07: Alertas/pendências do BASA Ambiental 2026 / SIRGAS2000 / LGPD 4 assinaturas / ASG.
    conf_2026 = _as_dict(_as_dict(socio_packet).get("conformidade_basa_2026"))
    for alerta_amb in _as_list(conf_2026.get("alertas")):
        txt_amb = str(alerta_amb or "").strip()
        if not txt_amb:
            continue
        itens.append(_achado(
            item=f"BASA Ambiental / NP 440 / ASG: {txt_amb}",
            por_que_importa=(
                "Exigência do portal BASA Ambiental (validade 90 dias, Declaração LGPD com "
                "4 assinaturas, PDF <= 3 MB, SIRGAS2000 NP 440 e Formulário ASG NP 415)."
            ),
            como_resolver="Adequar o anexo/declaração socioambiental antes do envio eletrônico.",
        ))

    # FILA-SOCIO-01: não-conformidades, pendências e alertas do enquadramento
    # Grupo Econômico / Cooperativas (ROB/RABAP).
    grupos_res = _as_dict(_as_dict(socio_packet).get("enquadramento_grupos_rabap"))
    _POR_QUE_GRUPOS = (
        "Enquadramento de porte inconsistente (vínculo de grupo >=10%/ingerência não "
        "consolidado, quadro de cooperativa inválido, condomínio sem RBAs ou redutor "
        "RABAP sem lastro) gera devolução do dossiê e enquadramento errado da operação."
    )
    for nc in _as_list(grupos_res.get("nao_conformidades")):
        txt = str(nc or "").strip()
        if not txt:
            continue
        itens.append(_achado(
            item=f"Enquadramento grupo/cooperativa (ROB/RABAP): {txt}",
            por_que_importa=_POR_QUE_GRUPOS,
            como_resolver=(
                "Regularizar os dados societários e de enquadramento (empresas do grupo "
                "com ROB, quadro de associados, RBAs de condôminos, atividade RABAP) "
                "antes do protocolo."
            ),
        ))
    for pend in _as_list(grupos_res.get("pendencias")):
        txt = str(pend or "").strip()
        if not txt:
            continue
        itens.append(_achado(
            item=f"Enquadramento grupo/cooperativa (ROB/RABAP): {txt}",
            por_que_importa=_POR_QUE_GRUPOS,
            como_resolver=(
                "Informar os dados de enquadramento (tipo de entidade, vínculos de "
                "grupo, quadro de associados, RBAs, RBA do último exercício) — "
                "evidência obrigatória no formulário BASA."
            ),
        ))
    for al in _as_list(grupos_res.get("alertas")):
        txt = str(al or "").strip()
        if not txt:
            continue
        itens.append(_achado(
            item=f"Enquadramento grupo/cooperativa (ROB/RABAP): {txt}",
            por_que_importa=_POR_QUE_GRUPOS,
            como_resolver=(
                "Revisar a autodeclaração de enquadramento e alinhar os dados "
                "societários antes do protocolo."
            ),
        ))

    # AUD-MET-04: varredura residual — nenhuma trava Check_up NAO_CONFORME pode
    # ficar sem achado no parecer (fail-visible). Travas já cobertas por item
    # específico acima (ou promovidas a bloqueador na fase de garantia) são
    # ignoradas para não duplicar.
    for codigo, trava in travas_map.items():
        tr = _as_dict(trava)
        if tr.get("status") != "NAO_CONFORME":
            continue
        coberta = False
        if codigo == "capital_giro_financiamento":
            coberta = True
        elif codigo == "comprometimento_disponibilidade_bruta":
            coberta = tem_divida and tr.get("veredito") == "Insatisfatório"
        elif codigo == "capital_social_endividamento":
            coberta = tr.get("veredito") == "Insuficiente"
        elif codigo == "redito_receita":
            coberta = tr.get("veredito") == "Insatisfatório"
        elif codigo in _CODIGOS_GARANTIA and fase_processo in _FASES_GARANTIA_BLOQUEANTE:
            coberta = True
        if not coberta:
            itens.append(_achado_trava_nao_conforme(tr))

    return _dedupe_achados(itens)


def _build_atencao(
    solv: Dict[str, Any],
    indic: Dict[str, Any],
    usos: Dict[str, Any],
    checkup: Optional[Dict[str, Any]] = None,
    endiv_scr: Optional[Dict[str, Any]] = None,
    estrutura_soc: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, str]]:
    itens: List[Dict[str, str]] = []

    fin = usos.get("financiamento_fomento_rs")
    usos_total = usos.get("usos_total_rs")
    if _num(fin) and fin == 0 and _num(usos_total) and usos_total > 0:
        itens.append(_achado(
            item="Sem demanda de crédito — projeto integralmente próprio.",
            por_que_importa=(
                "O projeto não demanda financiamento de fomento; o dossiê "
                "de crédito perde o objeto, restando apenas a viabilidade."
            ),
            como_resolver=(
                "Confirmar com o empreendedor se há intenção de financiar "
                "parcela dos usos."
            ),
        ))

    proprios = usos.get("recursos_proprios_rs")
    if (
        _num(fin) and fin > 0
        and _num(usos_total) and usos_total > 0
        and _num(proprios) and proprios / usos_total < _CONTRAPARTIDA_MINIMA_PCT
    ):
        itens.append(_achado(
            item="Contrapartida própria abaixo de 15% — gestores costumam exigir mínimo.",
            por_que_importa=(
                f"Recursos próprios de R$ {_brl(proprios)} equivalem a "
                f"{_fmt_num(proprios / usos_total * 100, 1)}% dos usos "
                "totais; gestores em geral exigem contrapartida mínima."
            ),
            como_resolver=(
                "Comprovar contrapartida adicional (aporte de sócios, "
                "imobilizações) ou reduzir a alavancagem."
            ),
        ))

    payback = indic.get("payback_descontado_anos")
    if _num(payback) and payback > 5:
        itens.append(_achado(
            item="Payback descontado longo.",
            por_que_importa=(
                f"Retorno descontado em {_fmt_num(payback, 1)} anos — quanto "
                "maior o prazo, maior a exposição do gestor a risco de "
                "mercado e execução."
            ),
            como_resolver=(
                "Avaliar carência maior, reforço de garantias ou revisão "
                "das premissas de ramp-up."
            ),
        ))
    elif indic.get("payback_status") == "nao_recupera":
        itens.append(_achado(
            item="Payback descontado não alcançado no horizonte.",
            por_que_importa=(
                "Os fluxos descontados à TMA não devolvem o investimento "
                "dentro do horizonte projetado — o projeto depende de "
                "premissas fora do período analisado."
            ),
            como_resolver=(
                "Revisar receita/CAPEX/ramp-up antes do protocolo; "
                "fundamentar o parecer no VPL e na análise de estresse."
            ),
        ))

    # Alertas consultivos da aba Check_up BASA (TIR fora [15%, 35%], PN fora [5%, 40%],
    # divergência histórica Receita/LAIR).
    travas_map = _as_dict(_as_dict(checkup).get("travas_por_codigo"))
    trava_tir = _as_dict(travas_map.get("tir"))
    if trava_tir.get("veredito") == "ALERTA":
        itens.append(_achado(
            item=(
                f"Check_up BASA — TIR ({trava_tir.get('valor_formatado', '—')}) "
                "fora da faixa de referência [15%, 35%] a.a. (ALERTA)."
            ),
            por_que_importa=str(trava_tir.get("observacao") or ""),
            como_resolver=(
                "Documentar no memorial técnico a memória de preços, custos e "
                "escala para sustentar a TIR perante o comitê BASA."
            ),
        ))
    trava_pn = _as_dict(travas_map.get("ponto_nivelamento"))
    if trava_pn.get("veredito") == "ALERTA":
        itens.append(_achado(
            item=(
                f"Check_up BASA — Ponto de Nivelamento ({trava_pn.get('valor_formatado', '—')}) "
                "fora da faixa [5%, 40%] (ALERTA)."
            ),
            por_que_importa=str(trava_pn.get("observacao") or ""),
            como_resolver=(
                "Conferir classificação de custos fixos/variáveis e capacidade "
                "instalada no projeto."
            ),
        ))
    for cod in ("receita_atual_media_12m", "redito_atual_lair_dre"):
        tr = _as_dict(travas_map.get(cod))
        if tr.get("veredito") == "Verificar":
            itens.append(_achado(
                item=(
                    f"Check_up BASA — {tr.get('indicador', cod)} "
                    f"({tr.get('valor_formatado', '—')}): Verificar."
                ),
                por_que_importa=str(tr.get("observacao") or ""),
                como_resolver=(
                    "Apresentar justificativa comercial/contábil e balancete "
                    "atualizado (≤ 60 dias) na entrega do dossiê."
                ),
            ))

    # GAP-05: Atenção consultiva — redutor por rating A/B/C e contratos em ser no BASA.
    scr = _as_dict(endiv_scr)
    scr_resumo = _as_dict(scr.get("resumo"))
    scr_rest = _as_dict(scr.get("restritivos"))
    rating_basa = scr_rest.get("rating_risco_basa")
    redutor_pct = scr_rest.get("rating_redutor_pct")
    if rating_basa in ("A", "B", "C") and _num(redutor_pct):
        itens.append(_achado(
            item=(
                f"Rating de risco BASA '{rating_basa}' reduz teto financiável para "
                f"{_fmt_num(redutor_pct, 0)}%."
            ),
            por_que_importa=(
                "Na tabela oficial BASA (FCR::PRINCIP!A436:D446), o pior risco do grupo "
                "aplica redutor escalonado sobre os limites (AA=100%, A=95%, B=90%, C=85%)."
            ),
            como_resolver=(
                "Considerar o teto ajustado pelo rating na estruturação do valor financiado."
            ),
        ))
    saldo_basa = float(scr_resumo.get("saldo_devedor_basa_rs") or 0.0)
    if saldo_basa > 0.0:
        itens.append(_achado(
            item=(
                f"Operações em ser no próprio BASA identificadas no SCR "
                f"(R$ {_brl(saldo_basa)}) — deduzir 1,3× da margem livre de garantias."
            ),
            por_que_importa=(
                "Conforme Planilha Projeto Econômico BASA (aba Garant), contratos vigentes "
                "no BASA comprometem 1,3× o saldo em ser sobre garantias compartilhadas."
            ),
            como_resolver=(
                "Conferir se responsabilidades_em_ser_basa_rs reflete o saldo em ser e "
                "anexar extratos/contratos atualizados junto ao Quadro SCR."
            ),
        ))

    # GAP-06: Empresas do Grupo Econômico (>= 10% ou ingerência) exigem anexos contábeis.
    est_soc = _as_dict(estrutura_soc)
    grupo_ec = _as_list(_as_dict(est_soc.get("grupo_economico")).get("empresas_consideradas"))
    if grupo_ec:
        itens.append(_achado(
            item=(
                f"Grupo Econômico com {len(grupo_ec)} coligada(s) qualificada(s) (≥ 10% ou ingerência) "
                "— juntar 3 últimos Balanços/DRE e Balancete ≤ 60 dias das coligadas."
            ),
            por_que_importa=(
                "Os itens 34–37 do Projeto Empresarial BASA (aba Indice) e o Anexo 1 da Carta Consulta "
                "exigem demonstrações contábeis completas e Quadro SCR de todas as empresas do Grupo Econômico."
            ),
            como_resolver=(
                "Reunir Contrato Social, quadro de composição de capital e 3 últimos Balanços/DRE + "
                "balancete ≤ 60 dias de cada coligada qualificada."
            ),
        ))

    return _dedupe_achados(itens)


def _build_gaps(
    checklist: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], set]:
    """Gaps de evidência: bloqueantes de protocolo primeiro, depois os demais
    obrigatórios — dedup por documento preservando ordem (mesma semântica do
    ``_PENDENTES.txt``: a plataforma só gera os artefatos do projeto, todos os
    demais documentos do checklist são pendentes do proponente)."""
    gaps: List[Dict[str, Any]] = []
    chaves_garantia: set = set()
    seen: set = set()

    blocos = _as_list(checklist.get("checklist"))

    def _docs_ordenados():
        # bloqueantes de protocolo de todas as linhas primeiro; depois os
        # demais obrigatórios — ordem global, dedup por documento a seguir.
        for bloco in blocos:
            bloco = _as_dict(bloco)
            for d in _as_list(bloco.get("documentos")):
                if _as_dict(d).get("bloqueia_protocolo"):
                    yield bloco, d
        for bloco in blocos:
            bloco = _as_dict(bloco)
            for d in _as_list(bloco.get("documentos")):
                if not _as_dict(d).get("bloqueia_protocolo") and _as_dict(d).get("obrigatorio"):
                    yield bloco, d

    for bloco, d in _docs_ordenados():
        d = _as_dict(d)
        linha_nome = bloco.get("nome") or bloco.get("linha") or ""
        linha_chave = bloco.get("linha") or ""
        doc = str(d.get("doc") or "").strip()
        if not doc or doc in seen:
            continue
        seen.add(doc)
        bloqueia = bool(d.get("bloqueia_protocolo"))
        gaps.append({
            "doc": doc,
            "linha": linha_nome,
            "fase": d.get("fase") or "",
            "orgao_emissor": d.get("orgao_emissor") or "",
            "base_legal": d.get("base_legal") or "",
            "bloqueia_protocolo": bloqueia,
        })
        if d.get("fase") == "garantia" and linha_chave:
            chaves_garantia.add(linha_chave)

    return gaps, chaves_garantia


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------

def build_credit_review(
    kpis: Optional[Dict[str, Any]],
    inp: Any,
) -> Dict[str, Any]:
    """Constrói o pacote de revisão pré-protocolo (determinístico, pt-BR).

    ``kpis``: dict de ``FinancialViabilityDAG.evaluate()`` (tolera ``None``).
    ``inp``: ``MinimumViableProjectInputs`` ou dict equivalente.
    """
    inputs_dict = _inputs_dict(inp)
    result = dict(kpis) if isinstance(kpis, dict) else {}

    solv = _as_dict(result.get("solvencia_bancaria"))
    politica = _as_dict(solv.get("politica"))
    indic = _as_dict(result.get("indicadores_viabilidade"))
    usos = _as_dict(result.get("usos_e_fontes"))
    enq_presente = "enquadramento_e_financiadores" in result
    enq = _as_dict(result.get("enquadramento_e_financiadores"))
    aud = _as_dict(result.get("auditoria_grafo"))

    # Resultado considerado presente somente quando as três seções núcleo do
    # motor estão completas (dicts não vazios) — um resultado parcial ou
    # truncado bloqueia o parecer em vez de emitir um "seguir" sem base
    # calculada.
    tem_resultado = all(
        isinstance(result.get(s), dict) and result.get(s) for s in _SECOES_MOTOR
    )

    fin = usos.get("financiamento_fomento_rs")
    media_icsd = solv.get("media_icsd_cfads")
    piso = politica.get("piso_dscr")
    piso = piso if _num(piso) else _PISO_DSCR_DEFAULT
    # Há dívida a servir quando o projeto demanda financiamento ou quando o
    # motor observou algum ICSD-CFADS não-nulo ano a ano.
    icsd_anos = _as_list(solv.get("icsd_cfads_ano_a_ano"))
    tem_divida = (_num(fin) and fin > 0) or any(_num(v) for v in icsd_anos)

    razao_social = str(inputs_dict.get("razao_social") or "").strip()
    cnpj = str(inputs_dict.get("cnpj_ou_cpf") or "").strip()
    proponente = razao_social or cnpj or "Proponente não identificado"
    municipio = str(inputs_dict.get("municipio") or "").strip()

    try:
        missing = _as_list(detect_missing_human_inputs(inputs_dict))
    except Exception:
        missing = []

    try:
        template = _as_dict(detect_template_default_inheritance(inputs_dict))
    except Exception:
        template = {"campos_suspeitos": []}
    campos_suspeitos = _as_list(template.get("campos_suspeitos"))

    try:
        checklist = _as_dict(aplicar_checklist(inputs_dict, enq or None))
    except Exception:
        checklist = {"linhas_resolvidas": [], "checklist": []}

    checkup_basa = build_checkup_basa(result, inp)
    fase_processo = str(inputs_dict.get("fase_processo") or "").strip().lower()
    endiv_scr = (
        result.get("endividamento_scr")
        if isinstance(result.get("endividamento_scr"), dict)
        else avaliar_endividamento_scr(
            inputs_dict.get("dividas_existentes_scr"),
            inputs_dict.get("restritivos"),
            scr_data_base=inputs_dict.get("scr_data_base"),
            autorizacao_scr_assinada=inputs_dict.get("autorizacao_scr_assinada"),
            data_protocolo_ref=inputs_dict.get("data_documento") or None,
            deduzir_divida_previa_cfads=bool(inputs_dict.get("deduzir_divida_previa_cfads", True)),
            fase_processo=fase_processo,
        )
    )
    estrutura_soc = (
        result.get("estrutura_societaria")
        if isinstance(result.get("estrutura_societaria"), dict)
        else avaliar_estrutura_societaria(inputs_dict, result)
    )

    socio_decl = getattr(inp, "socioambiental", None)
    if not isinstance(socio_decl, dict) or not socio_decl:
        socio_decl = inputs_dict.get("socioambiental")
    socio_packet = (
        build_pre_check_socioambiental({**inputs_dict, "socioambiental": socio_decl})
        if isinstance(socio_decl, dict) and socio_decl
        else None
    )

    score_5cs = build_score_prontidao_5cs(
        result, inp, checkup=checkup_basa, endiv_scr=endiv_scr,
    )

    bloqueadores = _build_bloqueadores(
        missing, solv, enq_presente, enq, razao_social, cnpj,
        tem_resultado, tem_divida, endiv_scr=endiv_scr, estrutura_soc=estrutura_soc,
        socio_packet=socio_packet, kpis_nao_finitos=_kpis_nao_finitos(result),
        checkup=checkup_basa, fase_processo=fase_processo,
    )
    verificacoes = _build_verificacoes(
        solv, politica, indic, usos, aud, template,
        checkup=checkup_basa, tem_divida=tem_divida, endiv_scr=endiv_scr,
        estrutura_soc=estrutura_soc, socio_packet=socio_packet,
        fase_processo=fase_processo,
    )
    atencao = _build_atencao(
        solv, indic, usos, checkup=checkup_basa, endiv_scr=endiv_scr,
        estrutura_soc=estrutura_soc,
    )

    gaps, chaves_garantia = _build_gaps(checklist)

    complementos = _dedupe([
        f"Obter {g['doc']} ({g['fase']}) junto a {g['orgao_emissor']} — "
        f"exigido na linha {g['linha']}."
        for g in gaps if g["bloqueia_protocolo"]
    ])

    vpl = indic.get("vpl_liquido_12aa_rs")
    tir = indic.get("tir_interna_6_anos_pct")

    perguntas = _dedupe([
        f"Qual a decomposição dos R$ {_brl(fin)} de financiamento solicitado "
        "— itens de CAPEX, obras, giro?",
        "Se o primeiro pagamento da receita operacional atrasar 90 dias, "
        "qual o plano de contingência para o serviço da dívida?",
        "Quais garantias reais serão ofertadas (alienação de máquinas, "
        "imóvel, aval dos sócios, FGI) e estão livres de ônus?",
        "As certidões negativas federais, estaduais e de FGTS estarão "
        "válidas na data prevista do protocolo?",
    ])

    mitigacao: List[str] = []
    if chaves_garantia:
        elegivel = _as_dict(_elegivel_para_fase(
            _as_list(enq.get("linhas_elegiveis")), chaves_garantia,
        ))
        nome_linha = elegivel.get("linha") or "linha elegível"
        garantias = _as_list(elegivel.get("garantias_aceitas"))[:3]
        gar_txt = ", ".join(str(g) for g in garantias) or "garantias reais ou fidejussórias"
        mitigacao.append(
            f"Estruturar garantia aceita pela linha {nome_linha}: "
            f"{gar_txt} ou FGI/FAMPE."
        )
    anos_abaixo = _as_list(politica.get("anos_abaixo_do_piso"))
    if anos_abaixo or (tem_divida and _num(media_icsd) and media_icsd < piso):
        mitigacao.append(
            f"Alongar prazo/carência ou reduzir alavancagem até ICSD-CFADS "
            f"≥ {_fmt_num(piso)}."
        )
    if campos_suspeitos:
        mitigacao.append(
            "Revisar parâmetros técnicos com o empreendedor antes do protocolo."
        )
    mitigacao.append(
        "Confrontar oportunidades convergentes (ver "
        "Oportunidades_Convergentes.txt) como sinal de demanda pública."
    )
    mitigacao = _dedupe(mitigacao)

    gestor = enq.get("instituicao_gestora_regional")
    if not gestor:
        blocos = _as_list(checklist.get("checklist"))
        gestor = _as_dict(blocos[0]).get("gestor") if blocos else None

    dscr_min_val = politica.get("dscr_minimo_observado")
    folga_bodmer_pct = (
        round(max(0.0, (float(dscr_min_val) - 1.0) / float(dscr_min_val)) * 100.0, 2)
        if _num(dscr_min_val) and float(dscr_min_val) > 1.0
        else 0.0
    )

    # AUD-MET-17: dois padrões de DSCR expostos separados — política interna
    # (piso parametrizável, default 1,30) × Check_up BASA oficial
    # (comprometimento ≤ 70% FNO ≡ DSCR ≥ 1,43×; ≤ 80% PRONAF ≡ 1,25×).
    trava_comp_resumo = _as_dict(
        _as_dict(checkup_basa.get("travas_por_codigo")).get("comprometimento_disponibilidade_bruta")
    )
    if "aprovado_politica_interna" in politica:
        aprovado_politica_interna = bool(politica.get("aprovado_politica_interna"))
    else:
        # payload sem o flag novo (motor antigo/dict externo): 'aprovado'
        # carregava o veredito da política interna isolada.
        aprovado_politica_interna = bool(politica.get("aprovado"))
    aprovado_checkup_basa = trava_comp_resumo.get("status") == "OK"
    dscr_vereditos = {
        "dscr_minimo_observado": dscr_min_val,
        "piso_dscr_politica_interna": piso,
        "aprovado_politica_interna": aprovado_politica_interna,
        "comprometimento_maximo_pct": checkup_basa.get("comprometimento_maximo_pct"),
        "comprometimento_basa_teto_pct": checkup_basa.get("teto_comprometimento_pct"),
        "dscr_minimo_basa_equivalente": checkup_basa.get("dscr_minimo_basa_equivalente"),
        "veredito_checkup_basa": trava_comp_resumo.get("veredito"),
        "aprovado_checkup_basa": aprovado_checkup_basa,
        "aprovado_consolidado": bool(aprovado_politica_interna and aprovado_checkup_basa),
    }

    resumo = {
        "fundo_competente": enq.get("fundo_constitucional_competente"),
        "gestor": gestor,
        "linhas_resolvidas": _as_list(checklist.get("linhas_resolvidas")),
        "financiamento_fomento_rs": fin,
        "vpl_liquido_rs": vpl,
        "tir_6_anos_pct": tir,
        "media_icsd_cfads": media_icsd,
        "folga_caixa_toleravel_bodmer_pct": folga_bodmer_pct,
        "dscr_vereditos": dscr_vereditos,
        "comprometimento_maximo_pct": checkup_basa.get("comprometimento_maximo_pct"),
        "checkup_basa_status": checkup_basa.get("status_geral"),
        "checkup_basa_nao_conformes": checkup_basa["contadores"]["nao_conforme"],
        "checkup_basa_alertas": checkup_basa["contadores"]["alerta"],
        "documentos_bloqueantes_total": sum(
            1 for g in gaps if g["bloqueia_protocolo"]
        ),
        "campos_requires_confirmation": len(campos_suspeitos),
        "scr_ativo": bool(_as_dict(endiv_scr).get("ativo")),
        "scr_qtd_contratos": int(_as_dict(_as_dict(endiv_scr).get("resumo")).get("qtd_contratos") or 0),
        "scr_saldo_devedor_total_rs": float(_as_dict(_as_dict(endiv_scr).get("resumo")).get("saldo_devedor_total_rs") or 0.0),
        "scr_vencido_prejuizo_rs": float(_as_dict(_as_dict(endiv_scr).get("resumo")).get("soma_vencido_prejuizo_rs") or 0.0),
        "scr_rating_risco_basa": _as_dict(_as_dict(endiv_scr).get("restritivos")).get("rating_risco_basa"),
        "scr_bloqueado_protocolo": bool(_as_dict(_as_dict(endiv_scr).get("restritivos")).get("bloqueado_protocolo")),
        "societario_ativo": bool(_as_dict(estrutura_soc).get("ativo")),
        "qtd_participantes": int(_as_dict(estrutura_soc).get("qtd_participantes") or 0),
        "qtd_grupo_economico_qualificadas": int(
            _as_dict(_as_dict(estrutura_soc).get("grupo_economico")).get("empresas_consideradas_qtd") or 0
        ),
        "outorga_conjugal_conforme": bool(
            _as_dict(_as_dict(estrutura_soc).get("outorga_conjugal")).get("todas_conformes", True)
        ),
        "carta_anuencia_conforme": bool(
            _as_dict(_as_dict(estrutura_soc).get("carta_anuencia")).get("conforme", True)
        ),
        "score_prontidao_5cs_0_100": score_5cs.get("score_0_100"),
        "score_prontidao_5cs_faixa": score_5cs.get("faixa_prontidao"),
        "score_prontidao_5cs_classificacao": score_5cs.get("classificacao"),
    }

    parecer = (
        PARECER_TRAVAR if bloqueadores
        else PARECER_RESSALVAS if verificacoes
        else PARECER_SEGUIR
    )

    return {
        "proponente": proponente,
        "municipio": municipio,
        "parecer": parecer,
        "bloqueadores": bloqueadores,
        "verificacoes_prioritarias": verificacoes,
        "atencao_geral": atencao,
        "checkup_basa": checkup_basa,
        "score_prontidao_5cs": score_5cs,
        "endividamento_scr": endiv_scr,
        "estrutura_societaria": estrutura_soc,
        "conformidade_basa_ambiental": (
            socio_packet.get("conformidade_basa_2026")
            if isinstance(socio_packet, dict)
            else None
        ),
        "enquadramento_grupos_rabap": (
            socio_packet.get("enquadramento_grupos_rabap")
            if isinstance(socio_packet, dict)
            else None
        ),
        "gaps_evidencia": gaps,
        "complementos_solicitados": complementos,
        "perguntas_cliente": perguntas,
        "mitigacao_sugerida": mitigacao,
        "resumo": resumo,
        "disclaimer": DISCLAIMER_PARECER,
    }


def render_parecer_markdown(review: Dict[str, Any], inp: Any) -> str:
    """Renderiza o pacote de revisão em markdown pt-BR (determinístico)."""
    review = _as_dict(review)
    inputs_dict = _inputs_dict(inp)
    proponente = (
        review.get("proponente")
        or str(inputs_dict.get("razao_social") or "").strip()
        or "Proponente não identificado"
    )
    municipio = (
        review.get("municipio")
        or str(inputs_dict.get("municipio") or "").strip()
        or "—"
    )
    parecer = review.get("parecer") or PARECER_TRAVAR
    rotulo = _ROTULOS_PARECER.get(parecer, str(parecer).upper())
    resumo = _as_dict(review.get("resumo"))
    linhas_resolvidas = _as_list(resumo.get("linhas_resolvidas"))
    # Chaves de checklist ("fno_basa") → nome legível da linha quando existe.
    linhas_txt = ", ".join(
        str(_as_dict(CHECKLIST_DOCUMENTAL.get(str(l))).get("nome") or l)
        for l in linhas_resolvidas
    ) or "—"

    lines: List[str] = [
        f"# PARECER PRÉ-PROTOCOLO — {proponente}",
        "",
        f"**Parecer:** `{parecer}` — {rotulo}",
        f"**Município:** {municipio}",
        f"**Fundo competente:** {resumo.get('fundo_competente') or '—'}",
        f"**Gestor:** {resumo.get('gestor') or '—'}",
        "",
        "## Resumo executivo",
        f"- Linhas de crédito resolvidas: {linhas_txt}",
        f"- Financiamento de fomento: R$ {_brl(resumo.get('financiamento_fomento_rs'))}",
        f"- VPL líquido (6 anos): R$ {_brl(resumo.get('vpl_liquido_rs'))}",
        f"- TIR (6 anos): {_fmt_num(resumo.get('tir_6_anos_pct'), 1)}% a.a.",
        f"- ICSD-CFADS médio: {_fmt_num(resumo.get('media_icsd_cfads'))}",
        f"- Comprometimento máximo da disponibilidade bruta (BASA): "
        f"{_fmt_num(resumo.get('comprometimento_maximo_pct'))}%",
        *(
            [
                f"- Vereditos DSCR — política interna (piso "
                f"{_fmt_num(_as_dict(resumo.get('dscr_vereditos')).get('piso_dscr_politica_interna'))}×): "
                f"{'ATENDE' if _as_dict(resumo.get('dscr_vereditos')).get('aprovado_politica_interna') else 'NÃO ATENDE'} · "
                f"Check_up BASA (comprometimento ≤ "
                f"{_fmt_num(_as_dict(resumo.get('dscr_vereditos')).get('comprometimento_basa_teto_pct'), 0)}% "
                f"≡ DSCR ≥ {_fmt_num(_as_dict(resumo.get('dscr_vereditos')).get('dscr_minimo_basa_equivalente'))}×): "
                f"{_as_dict(resumo.get('dscr_vereditos')).get('veredito_checkup_basa') or '—'}"
            ]
            if resumo.get("dscr_vereditos")
            else []
        ),
        f"- Documentos bloqueantes de protocolo: "
        f"{resumo.get('documentos_bloqueantes_total', 0)}",
        f"- Campos REQUIRES_CONFIRMATION: "
        f"{resumo.get('campos_requires_confirmation', 0)}",
        "",
    ]

    for titulo, chave in (
        ("Bloqueadores", "bloqueadores"),
        ("Verificações prioritárias", "verificacoes_prioritarias"),
        ("Atenção geral", "atencao_geral"),
    ):
        lines.append(f"## {titulo}")
        itens = _as_list(review.get(chave))
        if not itens:
            lines.append("- Nenhum item nesta severidade.")
        else:
            for it in itens:
                it = _as_dict(it)
                lines.append(f"- **{it.get('item', '')}**")
                if it.get("por_que_importa"):
                    lines.append(f"  - Por que importa: {it['por_que_importa']}")
                if it.get("como_resolver"):
                    lines.append(f"  - Como resolver: {it['como_resolver']}")
        lines.append("")

    checkup = _as_dict(review.get("checkup_basa"))
    travas_basa = _as_list(checkup.get("travas"))
    if travas_basa:
        lines.append("## Check_up BASA (12 Travas Oficiais)")
        lines.append(
            f"- Modalidade: `{checkup.get('modalidade', 'FNO_EMPRESARIAL')}` · "
            f"Teto de comprometimento: {_fmt_num(checkup.get('teto_comprometimento_pct'), 0)}% "
            f"(DSCR ≥ {_fmt_num(checkup.get('dscr_minimo_basa_equivalente'))}×) · "
            f"Status geral: `{checkup.get('status_geral', '—')}`"
        )
        lines.append("")
        lines.append("| # | Indicador | Valor | Critério Oficial | Veredito |")
        lines.append("|---:|---|---|---|---|")
        for tr in travas_basa:
            tr = _as_dict(tr)
            lines.append(
                f"| {tr.get('numero', '')} | {tr.get('indicador', '')} | "
                f"{tr.get('valor_formatado', '—')} | {tr.get('criterio_oficial', '')} | "
                f"**{tr.get('veredito', '')}** |"
            )
        lines.append("")

    score5 = _as_dict(review.get("score_prontidao_5cs"))
    if score5:
        alt = _as_dict(score5.get("altman_z2"))
        z_txt = _fmt_num(alt.get("z")) if isinstance(alt.get("z"), (int, float)) else "—"
        lines.append("## Score de Prontidão 5Cs + Altman Z''")
        lines.append(
            f"- **Score: {_fmt_num(score5.get('score_0_100'), 1)}/100** — "
            f"classificação `{score5.get('classificacao', '—')}` "
            f"({score5.get('faixa_prontidao', '—')}) · "
            f"Altman Z'': **{z_txt}** (zona `{alt.get('zona', '—')}`)"
        )
        lines.append("")
        lines.append("| C | Indicador | Valor | Pontos | Justificativa |")
        lines.append("|---|---|---|---:|---|")
        for c_nome in ("carater", "capacidade", "capital", "colateral", "condicoes"):
            bloco_c = _as_dict(_as_dict(score5.get("cs")).get(c_nome))
            rotulo_c = bloco_c.get("nome") or c_nome.capitalize()
            primeira = True
            for ind in _as_list(bloco_c.get("indicadores")):
                ind = _as_dict(ind)
                col_c = (
                    f"**{rotulo_c}** ({_fmt_num(bloco_c.get('pontos'), 1)}/"
                    f"{_fmt_num(bloco_c.get('pontos_max'), 0)})"
                    if primeira else ""
                )
                primeira = False
                just = str(ind.get("justificativa") or "").replace("|", "/")
                lines.append(
                    f"| {col_c} | {ind.get('indicador', '')} | "
                    f"{ind.get('valor_formatado', '—')} | "
                    f"{_fmt_num(ind.get('pontos'), 1)}/{_fmt_num(ind.get('pontos_max'), 0)} | "
                    f"{just} |"
                )
        faltantes = _as_list(score5.get("dados_faltantes"))
        if faltantes:
            lines.append("")
            lines.append(f"- Dados faltantes (pontuação reduzida): {'; '.join(str(f) for f in faltantes)}")
        if alt.get("formula"):
            lines.append(f"- Metodologia: {score5.get('fonte_metodologica', '')} · {alt['formula']}")
        if score5.get("disclaimer"):
            lines.append(f"- *{score5['disclaimer']}*")
        lines.append("")

    scr = _as_dict(review.get("endividamento_scr"))
    if scr.get("ativo"):
        scr_res = _as_dict(scr.get("resumo"))
        scr_rest = _as_dict(scr.get("restritivos"))
        lines.append("## Endividamento Prévio (SCR) e Restritivos na Data do Protocolo")
        lines.append(
            f"- Data-base SCR: `{scr.get('scr_data_base') or '—'}` · "
            f"Contratos ativos: {scr_res.get('qtd_contratos', 0)} "
            f"(BASA: {scr_res.get('qtd_contratos_basa', 0)}) · "
            f"Saldo devedor total: R$ {_brl(scr_res.get('saldo_devedor_total_rs'))} · "
            f"Vencido + Prejuízo: R$ {_brl(scr_res.get('soma_vencido_prejuizo_rs'))}"
        )
        lines.append(
            f"- Restritivos (consulta `{scr_rest.get('data_consulta') or '—'}` vs "
            f"protocolo `{scr_rest.get('data_protocolo') or '—'}`): "
            f"Rating BASA `{scr_rest.get('rating_risco_basa') or '—'}` · "
            f"SCR_SN `{scr_rest.get('scr_sn', 'Não')}` · "
            f"Bloqueado: `{'SIM' if scr_rest.get('bloqueado_protocolo') else 'NÃO'}`"
        )
        lines.append("")

    est_soc = _as_dict(review.get("estrutura_societaria"))
    if est_soc.get("ativo"):
        cap_soc = _as_dict(est_soc.get("capital_social"))
        grp = _as_dict(est_soc.get("grupo_economico"))
        lines.append("## Multi-Participantes, Grupo Econômico e Capital Social")
        lines.append(
            f"- Participantes cadastrados: {est_soc.get('qtd_participantes', 0)} · "
            f"Coligadas Grupo Econômico (≥ 10% / ingerência): {grp.get('empresas_consideradas_qtd', 0)} · "
            f"ROB Grupo Efetiva: R$ {_brl(grp.get('rob_grupo_efetivo_rs'))}"
        )
        if cap_soc.get("informado"):
            lines.append(
                f"- Capital Social — Autorizado: R$ {_brl(cap_soc.get('autorizado_rs'))} · "
                f"Subscrito: R$ {_brl(cap_soc.get('subscrito_rs'))} · "
                f"Integralizado: R$ {_brl(cap_soc.get('integralizado_rs'))}"
            )
        lines.append(
            f"- Outorga conjugal conforme: `{'SIM' if _as_dict(est_soc.get('outorga_conjugal')).get('todas_conformes', True) else 'PENDENTE/BLOQUEADA'}` · "
            f"Carta de Anuência (Anexo 12): `{'CONFORME' if _as_dict(est_soc.get('carta_anuencia')).get('conforme', True) else 'PENDENTE/BLOQUEADA'}`"
        )
        lines.append("")

    lines.append("## Gaps de evidência documental")
    gaps = [_as_dict(g) for g in _as_list(review.get("gaps_evidencia"))]
    if not gaps:
        lines.append("- Nenhum gap identificado.")
    else:
        fases = [f for f in _ORDEM_FASES if any(g.get("fase") == f for g in gaps)]
        for g in gaps:
            fase = g.get("fase")
            if fase not in fases:
                fases.append(fase)
        for fase in fases:
            lines.append(f"### Fase: {fase}")
            for g in gaps:
                if g.get("fase") != fase:
                    continue
                marca = " **[bloqueia protocolo]**" if g.get("bloqueia_protocolo") else ""
                lines.append(
                    f"- {g.get('doc')} — linha {g.get('linha')}; "
                    f"órgão emissor: {g.get('orgao_emissor')}.{marca}"
                )
    lines.append("")

    for titulo, chave in (
        ("Complementos solicitados", "complementos_solicitados"),
        ("Perguntas ao cliente", "perguntas_cliente"),
        ("Mitigação sugerida", "mitigacao_sugerida"),
    ):
        lines.append(f"## {titulo}")
        itens = _as_list(review.get(chave))
        if not itens:
            lines.append("- Nenhum.")
        else:
            lines.extend(f"- {item}" for item in itens)
        lines.append("")

    lines.append(f"*{review.get('disclaimer') or DISCLAIMER_PARECER}*")
    return "\n".join(lines)
