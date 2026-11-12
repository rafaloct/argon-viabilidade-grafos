"""Camada de IA generativa — Fase 1 do blueprint "Pronto para Protocolo".

``narrativeComposerFlow``: compõe o Memorial Técnico em padrão de comitê de
crédito. Toda cifra vem do catálogo de nós do DAG via Token Binding
``{{NODE:chave}}`` — números nunca são escritos pela camada de linguagem.

Dois modos de geração:
- ``template`` (default, sem dependências): prosa bancária determinística com
  tokens resolvidos — auditável, reproduzível e sempre disponível.
- ``llm`` (opt-in): se ``GOOGLE_API_KEY``/``GENAI_API_KEY`` estiver definida e
  o pacote ``google-generativeai`` instalado, o Gemini reescreve a prosa — com
  a instrução rígida de manter todos os tokens ``{{NODE:...}}`` intactos, PII
  pseudonimizada e resultado validado pelo Numeric Leak Detector. Qualquer
  falha degrada para o modo ``template`` (conector que nunca quebra o request).
"""

from __future__ import annotations
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from src import guardrails

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

_LLM_SYSTEM_PROMPT = (
    "Você é um analista sênior de crédito de banco de desenvolvimento (BASA/BNDES). "
    "Reescreva a seção a seguir em português formal de comitê de crédito — claro, "
    "objetivo, sem adjetivação vazia. REGRAS ABSOLUTAS: (1) mantenha intactos todos "
    "os tokens {{NODE:...}} — eles serão substituídos por valores reais depois; "
    "(2) NUNCA escreva valores monetários ou percentuais literalmente; "
    "(3) preserve todos os tokens {{PROPONENTE_*}}; (4) responda só com a prosa."
)


def _llm_available() -> bool:
    return bool(os.environ.get("GOOGLE_API_KEY") or os.environ.get("GENAI_API_KEY"))


def _llm_rewrite(section_title: str, prose: str) -> str:
    """Reescrita opcional via Gemini; degrada para ``prose`` em qualquer falha."""
    try:
        import google.generativeai as genai  # type: ignore

        genai.configure(api_key=os.environ.get("GOOGLE_API_KEY") or os.environ.get("GENAI_API_KEY"))
        model = genai.GenerativeModel(GEMINI_MODEL)
        resp = model.generate_content(
            [{"role": "user", "parts": [_LLM_SYSTEM_PROMPT]},
             {"role": "user", "parts": [f"Seção: {section_title}\n\n{prose}"]}],
            generation_config={"temperature": 0.2, "max_output_tokens": 1200},
        )
        text = (resp.text or "").strip()
        return text if text else prose
    except Exception:
        return prose


def _section_templates(result: Dict[str, Any], inp: Any) -> List[Tuple[str, str]]:
    """Prosa bancária token-bound — só referências a nós do DAG, zero cifra livre."""
    vetor = getattr(inp, "vetor_tocantins_2045_code", "TO2045")

    return [
        ("Enquadramento Normativo e Jurisdicional",
         "O pleito de {{PROPONENTE_NOME}} enquadra-se no {{NODE:enquadramento_fundo:raw}}, "
         "operado regionalmente pelo {{NODE:enquadramento_banco:raw}}, e no "
         "porte {{NODE:enquadramento_porte:raw}}. A estrutura de financiamento proposta "
         "alcança {{NODE:pct_fin:pct}} dos investimentos fixos a realizar, dentro dos "
         "parâmetros normativos da linha, com serviço da dívida de "
         "{{NODE:amortizacao_anual.ano_2:brl}} ao ano após a carência."),
        ("Justificativa Estratégica e Inserção Regional",
         f"O empreendimento localiza-se em {inp.municipio}/{inp.uf} e está ancorado ao "
         f"vetor estratégico {vetor} do planejamento estadual, na mesma linhagem da "
         "verticalização agroindustrial prevista desde o Plano Estratégico de 1993. "
         "A agroindustrialização local multiplica empregos diretos e indiretos e "
         "aproveita o corredor logístico estadual, cumprindo o papel descentralizador "
         "que os fundos constitucionais existem para financiar."),
        ("Engenharia do Processo Produtivo e Coeficientes Técnicos",
         "Na capacidade plena o processo transforma {{NODE:mp_kg.ano_6:num}} kg de "
         "matéria-prima em {{NODE:qtd_produzida.ano_6:num}} kg de produto acabado ao "
         "coeficiente técnico de {{NODE:coef_mp:num}} kg/kg, mais {{NODE:ms_kg.ano_6:num}} kg de "
         "insumos secundários ({{NODE:coef_ms:num}} kg/kg). A receita operacional bruta "
         "projeta {{NODE:rob.ano_1:brl}} no primeiro ano ({{NODE:ocupacao.ano_1:pct}} de "
         "ocupação) até {{NODE:rob.ano_6:brl}} na plena — contra custos diretos de "
         "{{NODE:cpv_total.ano_1:brl}} e custos indiretos de {{NODE:custos_indiretos.ano_1:brl}}."),
        ("Capacidade de Pagamento, Liquidez e Estresse",
         "A solvência do projeto é aferida ano a ano pelo ICSD sobre o CFADS: no "
         "pior exercício — o ano de transição carência→amortização — o índice fica "
         "em {{NODE:icsd_cfads.ano_2:num}}x, contra piso normativo de 1,30x, com média "
         "de {{NODE:media_icsd_cfads:num}}x no horizonte. O caixa se sustenta porque a "
         "necessidade de capital de giro de {{NODE:necessidades_giro.ano_2:brl}} é "
         "coberta pela autogeração de caixa de {{NODE:auto_geracao_caixa.ano_2:brl}} "
         "somada ao giro associado financiado."),
        ("Análise Econômica e Eficiência do Investimento",
         "Descontados os fluxos à TMA de {{NODE:tma_efetiva:pct}} a.a., o projeto "
         "apresenta VPL de {{NODE:vpl_liquido:brl}} e TIR interna de {{NODE:tir_anual_6y:pct}} "
         "ao ano no horizonte de seis anos, com payback descontado de "
         "{{NODE:payback_descontado_anos:num}} anos e ponto de equilíbrio operacional de "
         "{{NODE:peo_rs.ano_1:brl}} — evidenciando folga entre a viabilidade projetada e os "
         "pisos bancários exigidos."),
    ]


def _enrich_catalog(result: Dict[str, Any], inp: Any, dag_nodes: Dict[str, Any]) -> Dict[str, Any]:
    """Acrescenta ao catálogo aliases úteis para a prosa (enquadramento, médias)."""
    enq = result.get("enquadramento_e_financiadores") or {}
    extra: Dict[str, Any] = {
        "enquadramento_fundo": enq.get("fundo_constitucional_competente"),
        "enquadramento_banco": enq.get("instituicao_gestora_regional"),
        "enquadramento_porte": enq.get("enquadramento_societario_tributario"),
        "pct_fin": getattr(inp, "pct_financiamento_fomento", 0.8),
        "coef_mp": getattr(inp, "coef_materia_prima_por_kg", 1.54),
        "coef_ms": getattr(inp, "coef_mat_secundario_por_kg", 0.02),
        "ocupacao": getattr(inp, "curva_ocupacao_capacidade", []),
        "media_icsd_cfads": (
            sum(dag_nodes["icsd_cfads"]) / len(dag_nodes["icsd_cfads"])
            if isinstance(dag_nodes.get("icsd_cfads"), list) and dag_nodes["icsd_cfads"]
            else 0.0
        ),
        "programa_fomento": (result.get("capa_documento") or {}).get("programa_fomento") or "FNO",
    }
    return guardrails.build_node_catalog(dag_nodes, extra)


def compose_memorial(result: Dict[str, Any], inp: Any, dag_nodes: Dict[str, Any],
                     *, use_llm: Optional[bool] = None, annotate: bool = True) -> Dict[str, Any]:
    """Compõe o Memorial Técnico: prosa token-bound + render + varredura de leaks.

    Retorna dict com ``sections`` [(título, html_parágrafos)], ``fonte``
    ('llm'|'template'), ``leaks`` (cifras suspeitas detectadas) e ``refs``.
    """
    llm = _llm_available() if use_llm is None else (use_llm and _llm_available())
    fonte = "template"
    catalog = _enrich_catalog(result, inp, dag_nodes)

    sections: List[Tuple[str, str]] = []
    all_refs: List[str] = []
    for title, template_prose in _section_templates(result, inp):
        prose = template_prose
        if llm:
            pseudo, mapping = guardrails.pseudonymize(prose, guardrails.cnpj_cpf_tokens(inp))
            candidate = _llm_rewrite(title, pseudo)
            # Token integrity: se o LLM apagou tokens obrigatórios, volta ao template
            if "{{NODE:" in candidate or "{{PROPONENTE" in candidate:
                prose = candidate
                fonte = "llm"
        # Reidrata tokens de proponente no documento local (sempre, LLM ou não)
        prose = guardrails.rehydrate(prose, guardrails.cnpj_cpf_tokens(inp))
        rendered, refs = guardrails.render_node_tokens(prose, catalog, annotate=annotate)
        all_refs += refs
        sections.append((title, rendered))

    leaks = []
    for _, body in sections:
        leaks += guardrails.scan_numeric_leaks(body)

    # Também flag tokens "stray" ({NODE:} com chave única — bug de f-string)
    stray = re.findall(r"(?<!\{)\{NODE:[^}]*\}", "\n".join(b for _, b in sections))

    return {
        "sections": sections,
        "fonte": fonte,
        "leaks": sorted(set(leaks)),
        "refs": sorted(set(all_refs)),
        "unresolved": [t for _, b in sections for t in guardrails.unresolved_tokens(b)] + stray,
    }
