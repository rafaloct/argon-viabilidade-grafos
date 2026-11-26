"""Cérebro do bot WhatsApp — UX-6 (Camada B, médio prazo).

Especificação: ``docs/vault/22_UX_REWORK_E_AGENTE_COMPANHEIRO.md`` §4 Camada B —
migrar o cérebro do bot de AnythingLLM para Amazon Bedrock
(``src/aws_bedrock.py``, TaskTier ``reasoning``) com RAG próprio: respostas
sempre com **fonte citada**, **escalonamento humano** explícito e guardrails
LGPD em camadas.

Arquitetura (RAG próprio, sem vetor externo):

1. **Corpus auditável** (``corpus()``): chunks curados de normas de fomento
   (fontes reais de ``src/legal.py``) + glossário ``plain_language`` + cards
   ``contextual_help`` + templates ``coach`` — todo trecho declara ``fonte``.
2. **Retrieval determinístico** (``retrieve``): score lexical com folding de
   acentos + idf + bônus por palavras-chave — zero rede, zero custo.
3. **Geração ancorada** (``responder``): o Bedrock recebe SOMENTE os chunks
   recuperados e é instruído a citar ``(Fonte: título)``; a saída passa por
   ``ground_reply``, que remove sentenças com cifras ausentes das fontes —
   a Lei de Ferro aplicada ao chat: número só existe se veio de uma fonte.
4. **Fallback honesto**: sem Bedrock (ou resposta desancorada), responde a
   ``resposta_curta`` extrativa do melhor chunk + fonte; sem confiança de
   retrieval, não chuta — sugere encaminhamento à equipe.
5. **Escalonamento humano** (``detect_escalation``): pedido explícito de
   atendente, temas sensíveis (dívida vencida, protesto, judicial), pedidos
   LGPD de titular e emergência — todos desviam para handoff com template.
6. **LGPD em camadas**: ``sanitize_pii`` (``src/guardrails.py``) mascara
   CPF/CNPJ/e-mail/telefone/RG/CEP/endereço na mensagem **e** no contexto de
   projeto antes de qualquer prompt (defesa em profundidade — o worker n8n
   já sanitiza e ``rag_context.build_project_context`` já envia o contexto
   livre de PII); o guardrail Bedrock ``leizat77ge1c`` segue ativo via
   ``AWS_BEDROCK_GUARDRAIL_ID``.
"""

from __future__ import annotations

import math
import re
import time
import unicodedata
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional, Tuple

from src import aws_bedrock, contextual_help, coach, guardrails, legal, numparse, plain_language

BOT_BRAIN_VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# 1. Corpus de conhecimento (RAG próprio, auditável)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class KnowledgeChunk:
    """Trecho de conhecimento com fonte declarada — unidade do RAG próprio."""

    id: str
    titulo: str
    fonte: str          # amparo citável (lei, doc do vault, módulo)
    texto: str          # corpo indexado e mostrado ao LLM
    resposta_curta: str # resposta extrativa usada no fallback sem LLM
    keywords: Tuple[str, ...] = ()


def _c(id: str, titulo: str, fonte: str, texto: str, resposta_curta: str,
       keywords: Tuple[str, ...] = ()) -> KnowledgeChunk:
    return KnowledgeChunk(id=id, titulo=titulo, fonte=fonte, texto=texto,
                          resposta_curta=resposta_curta, keywords=keywords)


_CURATED_CHUNKS: Tuple[KnowledgeChunk, ...] = (
    _c(
        "faq_desenvolve_to",
        "O que é a plataforma Desenvolve TO",
        "Desenvolve TO / Tocantins 2045 (SICS + Unitins + UFT + FAPTO)",
        "O Desenvolve TO é a plataforma do projeto Tocantins 2045 que transforma a vocação do seu município em um projeto empresarial pronto para o banco: você responde poucas perguntas (produto, produção, preço, custos e investimentos) e o sistema monta a Carta Consulta e o Projeto Definitivo com DRE, fluxo de caixa e indicadores que o gerente do banco exige. O serviço é da governança Estado + Unitins + UFT + FAPTO.",
        "O Desenvolve TO monta seu projeto de financiamento a partir de poucas respostas suas — produto, produção, preço, custos e investimento — e entrega os documentos que o banco pede. (Fonte: Desenvolve TO / Tocantins 2045)",
        ("desenvolve", "plataforma", "o que é", "tocantins 2045", "quem faz"),
    ),
    _c(
        "faq_fno_quem_opera",
        "FNO — quem opera no Tocantins",
        "Lei nº 7.827/1989 e Programação Financeira FNO 2026 (BASA)",
        "Todo empreendimento no Tocantins é atendido pelo FNO — Fundo Constitucional de Financiamento do Norte, operado pelo Banco da Amazônia (BASA), conforme a Lei nº 7.827/1989 (Art. 159, I, 'c' da CF/88). O FNO financia empresas da Amazônia Legal com juros subsidiados pelo governo federal. O pedido é protocolado na agência do BASA com a Carta Consulta e o Projeto Definitivo.",
        "No Tocantins o crédito é o FNO, operado pelo Banco da Amazônia (BASA), com juros subsidiados — a plataforma já prepara o projeto no formato que a agência exige. (Fonte: Lei nº 7.827/1989 / BASA)",
        ("fno", "basa", "banco da amazônia", "fundo constitucional", "linha de crédito"),
    ),
    _c(
        "faq_fno_o_que_financia",
        "O que o FNO financia",
        "Programação Financeira FNO 2026 (Banco da Amazônia)",
        "O FNO financia o investimento fixo do projeto — máquinas, equipamentos, obras civis, instalações, veículo de trabalho — e o capital de giro associado à operação financiada. Máquinas e equipamentos são financiados item a item, por isso a plataforma pede o orçamento discriminado (o BASA gosta de ver 3 cotações por item).",
        "O FNO financia máquinas, obras, instalações, veículo de trabalho e o giro da operação — tudo itemizado no orçamento. (Fonte: Programação FNO 2026 / BASA)",
        ("fno", "o que financia", "máquinas", "obras", "capital de giro"),
    ),
    _c(
        "faq_porte_tetos",
        "Porte da empresa e quanto dá para financiar",
        "LC nº 123/2006, Resolução CMN nº 4.889/2021 e guia de porte BNDES",
        "O teto do financiamento depende do faturamento anual (ROB): MEI fatura até R$ 81 mil, Microempresa (ME) até R$ 360 mil e Empresa de Pequeno Porte (EPP) até R$ 4,8 milhões — essas três podem financiar até 100% do projeto no fundo constitucional. Média empresa (até R$ 90 milhões de ROB legal; na tabela BNDES, até R$ 300 milhões) financia até 85%; empresa grande, até 70%.",
        "MEI, micro e pequena empresa financiam até 100% do projeto; média até 85% e grande até 70% — o resto entra como contrapartida sua. (Fonte: LC 123/2006 + Res. CMN 4.889/2021)",
        ("porte", "quanto financia", "percentual", "teto", "microempresa", "epp", "faturamento"),
    ),
    _c(
        "faq_pronampe",
        "Pronampe — garantia FGO para micro e pequena empresa",
        "Lei nº 13.999/2020 e LC nº 123/2006",
        "O Pronampe atende microempresas e EPPs (faturamento até R$ 4,8 milhões) com o FGO — Fundo Garantidor de Operações — cobrindo até 100% do valor financiado, mais aval societário. É a linha que destrava crédito quando a empresa tem pouca garantia própria para oferecer.",
        "Para micro e pequena empresa, o Pronampe cobre até 100% do financiamento com o FGO (fundo garantidor) mais aval dos sócios. (Fonte: Lei nº 13.999/2020)",
        ("pronampe", "fgo", "garantia", "micro empresa"),
    ),
    _c(
        "faq_bndes",
        "BNDES Automático e Finame",
        "Guia de porte BNDES / Normas Operacionais BNDES (TLP — Lei nº 13.483/2017)",
        "O BNDES Automático e o BNDES Finame financiam até 80% dos itens elegíveis (máquinas e equipamentos novos, nacionais e credenciados), pedidos pelo próprio banco repassador (BASA, BB, BRB etc.). As garantias típicas são o FGI (Fundo Garantidor para Investimentos) e a alienação do bem financiado.",
        "BNDES Automático/Finame cobre até 80% de máquinas e equipamentos novos credenciados, com FGI ou a própria máquina como garantia. (Fonte: guia de porte BNDES)",
        ("bndes", "finame", "financiamento de máquinas", "fgi"),
    ),
    _c(
        "faq_finep",
        "FINEP — inovação e P&D",
        "FINEP Inovacred / Marco Legal de CT&I (Lei nº 10.973/2004 e Lei nº 13.243/2016)",
        "Projetos com inovação ou P&D podem buscar a FINEP Inovacred (também Inovacred Expresso e Subvenção Econômica), que financia até 90% do projeto com garantias flexíveis (FGI, aval, fiança ou recebíveis). É a linha certa quando o projeto envolve tecnologia nova, processo novo ou pesquisa aplicada.",
        "Se o seu projeto tem inovação ou pesquisa, a FINEP Inovacred financia até 90% com garantias flexíveis. (Fonte: FINEP Inovacred / Marco CT&I)",
        ("finep", "inovação", "p&d", "pesquisa", "subvenção"),
    ),
    _c(
        "faq_garantias",
        "Garantias que o banco aceita",
        "Linhas FNO/BNDES (src/legal.py) e referencial SEBRAE de garantias",
        "O banco pede garantias que cubram o saldo devedor: alienação fiduciária das máquinas financiadas, hipoteca ou alienação de imóvel, aval dos sócios e os fundos garantidores FGI/FAMPE/FGO (para micro e pequena empresa). O comitê de crédito costuma exigir cobertura mínima de 130% do saldo — some o valor dos bens da empresa nas notas fiscais ou na escritura para medir a sua.",
        "O banco aceita alienação das máquinas financiadas, hipoteca de imóvel, aval dos sócios e os fundos FGI/FAMPE/FGO — com cobertura de 130% do saldo. (Fonte: linhas FNO/BNDES / SEBRAE)",
        ("garantia", "aval", "hipoteca", "alienação", "fgi", "fampe", "130"),
    ),
    _c(
        "faq_carencia",
        "Carência e prazo de pagamento",
        "Condições padrão do projeto Desenvolve TO (payload e-FNO v2.0)",
        "No padrão que a plataforma monta para o BASA, o financiamento prevê carência de até 12 meses — período em que a fábrica é montada e começa a vender antes das parcelas — seguido de 48 parcelas fixas mensais. A taxa exata sai na proposta da agência conforme a Programação FNO vigente.",
        "O padrão do projeto é carência de até 12 meses (para a fábrica começar a vender) e depois 48 parcelas fixas — a taxa sai na proposta do BASA. (Fonte: payload e-FNO v2.0)",
        ("carência", "prazo", "parcelas", "quando começa a pagar"),
    ),
    _c(
        "faq_icsd_dscr",
        "A folga de caixa que o banco exige (ICSD/DSCR)",
        "Prática bancária FNO/BASA — política DSCR do motor Desenvolve TO",
        "O banco aprova quando o caixa do projeto cobre a parcela com folga: o ICSD (Índice de Cobertura do Serviço da Dívida, também chamado DSCR) precisa ficar no mínimo 1,30 — ou seja, cada R$ 1,00 de parcela precisa de R$ 1,30 de caixa gerado no ano. A plataforma já calcula esse índice ano a ano e sinaliza quando o projeto não passa na política.",
        "O banco exige folga de 1,30 — o caixa do ano tem que cobrir a parcela uma vez e ainda sobrar 30%. A plataforma mede isso sozinha. (Fonte: política DSCR Desenvolve TO)",
        ("icsd", "dscr", "folga", "cobertura", "aprovação", "1,30"),
    ),
    _c(
        "faq_documentos",
        "Documentos que o banco pede",
        "Guia de preenchimento Desenvolve TO (docs/vault/03 e 11) + coach da plataforma",
        "Para o banco abrir a ficha você precisa de: CNPJ ativo (ou CPF do produtor rural), cartão CNPJ da Receita, orçamentos de fornecedores (3 cotações por item de máquina é o padrão que o BASA gosta de ver), ficha técnica do produto (a receita de quanto entra de matéria-prima por unidade), quadro de pessoal com salários e a lista de bens para garantia. A planilha mal preenchida é o motivo de 80% das recusas — por isso a plataforma pergunta só o essencial e monta o resto.",
        "Tenha em mãos: CNPJ ou CPF, orçamentos das máquinas (3 cotações por item), a ficha técnica do produto, o quadro de pessoal e a lista de bens para garantia. (Fonte: guia Desenvolve TO — docs/vault/03 e 11)",
        ("documentos", "documentação", "o que preciso", "cnpj", "orçamento", "checklist"),
    ),
    _c(
        "faq_etapas_prazo",
        "Etapas e prazo até o dinheiro",
        "Fluxo Desenvolve TO / trilha do banco (docs/vault/11)",
        "O caminho é: (1) você responde as perguntas essenciais na plataforma; (2) o sistema gera a Carta Consulta para sondar a linha na agência do BASA; (3) com a linha confirmada, sai o Projeto Definitivo completo; (4) o processo é protocolado e segue para análise e comitê do banco. O prazo total varia por agência e época do ano — a equipe do TDS acompanha seu processo em cada etapa.",
        "O caminho é: suas respostas → Carta Consulta → Projeto Definitivo → protocolo no BASA → comitê. O prazo varia por agência; nossa equipe acompanha cada etapa com você. (Fonte: trilha Desenvolve TO)",
        ("prazo", "quanto tempo", "etapas", "andamento", "protocolo", "carta consulta"),
    ),
    _c(
        "faq_andamento_projeto",
        "Como saber em que pé está meu projeto",
        "Plataforma Desenvolve TO — contexto de projeto por telefone (rag_context)",
        "Se você já começou um projeto com a gente, o bot reconhece seu número de telefone e informa a etapa atual e o que ainda falta — por exemplo, se falta o orçamento das máquinas ou o quadro de pessoal. As pendências aparecem rotuladas em linguagem simples.",
        "Se você já tem projeto com a gente, eu reconheço seu número e digo o que ainda falta — por exemplo o orçamento das máquinas ou o quadro de pessoal. (Fonte: plataforma Desenvolve TO)",
        ("andamento", "meu projeto", "em que pé", "status", "falta o quê"),
    ),
    _c(
        "faq_lgpd",
        "Seus dados estão protegidos (LGPD)",
        "Lei nº 13.709/2018 (LGPD) e política de privacidade Desenvolve TO",
        "Seus dados servem só para montar e dar andamento ao seu financiamento — a plataforma não compartilha nem vende informação sua. Pelo WhatsApp, a plataforma tira CPF, e-mail e telefone da conversa antes de qualquer processamento. Você pode pedir à equipe para corrigir, detalhar ou apagar seus dados a qualquer momento.",
        "Seus dados servem só para o seu financiamento — nada de compartilhar ou vender. Você pode pedir correção ou exclusão à equipe a qualquer momento. (Fonte: Lei nº 13.709/2018)",
        ("dados", "privacidade", "lgpd", "seguro", "segurança"),
    ),
    _c(
        "faq_reforma_tributaria",
        "Reforma Tributária — o que muda",
        "EC nº 132/2023, LC nº 214/2025 e LC nº 227/2026",
        "A Reforma Tributária do consumo junta impostos em um IVA dual (CBS federal + IBS estadual/municipal) com transição gradual entre 2026 e 2033. Para o produtor, a plataforma já calcula o projeto nos dois regimes — o de hoje e o da reforma — para o banco ver o projeto funcionando nos dois mundos.",
        "A reforma junta os impostos no IVA dual (CBS + IBS) com transição de 2026 a 2033 — a plataforma já calcula seu projeto nos dois regimes. (Fonte: EC 132/2023 + LC 214/2025)",
        ("reforma tributária", "imposto", "iva", "cbs", "ibs", "impostos"),
    ),
    _c(
        "faq_incentivos_to",
        "Incentivos estaduais do Tocantins",
        "PROSPERAR e PROINDÚSTRIA — políticas estaduais TO (docs/vault/09)",
        "Além das linhas federais, o Tocantins tem os programas estaduais PROSPERAR e PROINDÚSTRIA, que dão incentivos fiscais de ICMS para projetos aprovados nos municípios — a plataforma cruza o seu município e o seu setor com essas políticas e já sinaliza no projeto quais incentivos cabem.",
        "O Tocantins ainda dá incentivos de ICMS via PROSPERAR e PROINDÚSTRIA — a plataforma cruza seu município e setor e já aponta o que cabe no seu caso. (Fonte: políticas estaduais TO — docs/vault/09)",
        ("prosperar", "proindústria", "incentivo", "icms", "estado", "benefício fiscal"),
    ),
    _c(
        "faq_quem_pode",
        "Quem pode pedir o financiamento",
        "Lei nº 7.827/1989 e LC nº 123/2006",
        "Podem pedir: MEI, microempresa, empresa de pequeno, médio ou grande porte, produtor rural com CPF e cooperativas — desde que o empreendimento fique no Tocantins (área de atuação do FNO). A plataforma enquadra o porte automaticamente pelo faturamento projetado.",
        "MEI, micro, pequena, média ou grande empresa, produtor rural com CPF e cooperativas — todos podem pedir, desde que o empreendimento fique no Tocantins. (Fonte: Lei nº 7.827/1989 + LC 123/2006)",
        ("quem pode", "elegível", "mei", "produtor rural", "cooperativa", "cpf"),
    ),
    _c(
        "faq_taxa_elaboracao",
        "Custo da elaboração do projeto",
        "Motor Desenvolve TO — taxa de elaboração (mercadopago_checkout)",
        "A elaboração do projeto empresarial na plataforma é cobrada como taxa de 2% sobre o valor do financiamento, embutida no próprio orçamento do projeto (linha 'custo de elaboração') e paga via checkout do Mercado Pago quando o produtor confirma.",
        "A elaboração custa 2% sobre o valor do financiamento, já embutida no orçamento do projeto e paga pelo checkout quando você confirma. (Fonte: motor Desenvolve TO)",
        ("taxa", "custo", "quanto custa", "pagamento", "mercado pago", "2%"),
    ),
    _c(
        "faq_canal_humano",
        "Como falar com a equipe",
        "Canal humano Desenvolve TO — requisito FAccT/Emater (docs/vault/22)",
        "O bot resolve dúvidas sobre linhas de crédito, documentos e o andamento do seu projeto — mas decisão que depende de pessoa (renegociação, caso judicial, aprovação, dados pessoais) vai sempre para a equipe. É só pedir 'falar com a equipe' que um especialista responde por aqui em horário comercial.",
        "Decisão que depende de pessoa vai para a equipe — peça 'falar com a equipe' e um especialista responde por aqui em horário comercial. (Fonte: canal humano Desenvolve TO)",
        ("equipe", "humano", "atendente", "falar com alguém", "contato"),
    ),
)

_CORPUS_CACHE: Optional[List[KnowledgeChunk]] = None


def corpus() -> List[KnowledgeChunk]:
    """Corpus completo do RAG: chunks curados + glossário + ajuda contextual +
    templates do coach. Reconstruído sob demanda; imutável entre chamadas."""
    global _CORPUS_CACHE
    if _CORPUS_CACHE is not None:
        return _CORPUS_CACHE

    chunks: List[KnowledgeChunk] = list(_CURATED_CHUNKS)

    for termo in plain_language.glossary():
        chunks.append(KnowledgeChunk(
            id=f"glossario_{termo['key'].lower()}",
            titulo=f"{termo['termo']} — {termo['rotulo']}",
            fonte="Glossário Desenvolve TO (plain language)",
            texto=(f"{termo['termo']}: em linguagem simples, significa "
                   f"\"{termo['rotulo']}\". {termo['tooltip']}"),
            resposta_curta=(f"{termo['termo']} = {termo['rotulo']}: "
                            f"{termo['tooltip']} (Fonte: Glossário Desenvolve TO)"),
            keywords=(termo["key"].lower(), termo["rotulo"].lower()),
        ))

    for card in contextual_help.payload()["cards"]:
        chunks.append(KnowledgeChunk(
            id=f"card_{card['key'].lower()}",
            titulo=card["titulo"],
            fonte="Ajuda contextual Desenvolve TO (por que pedimos)",
            texto=(f"{card['titulo']}. Por que pedimos: {card['por_que']} "
                   f"Onde encontrar: {card['onde_encontrar']} {card['exemplo']}"),
            resposta_curta=(f"{card['por_que']} Onde encontrar: "
                            f"{card['onde_encontrar']} (Fonte: ajuda contextual Desenvolve TO)"),
            keywords=tuple(card["campo"].lower().split()[:4]),
        ))

    for tpl in coach.NODE_TEMPLATES.values():
        chunks.append(KnowledgeChunk(
            id=f"coach_{tpl.node_id}",
            titulo=tpl.titulo,
            fonte="Coach da plataforma Desenvolve TO",
            texto=(f"{tpl.titulo}. Por que é necessário: {tpl.por_que} "
                   f"O que fazer: {tpl.o_que_fazer} Documento que ajuda: {tpl.documento} "
                   f"{tpl.exemplo}"),
            resposta_curta=(f"{tpl.titulo}: {tpl.o_que_fazer} "
                            f"({tpl.documento}) — Fonte: coach Desenvolve TO"),
            keywords=tuple(tpl.titulo.lower().split()[:4]),
        ))

    _CORPUS_CACHE = chunks
    return chunks


# ---------------------------------------------------------------------------
# 2. Retrieval determinístico (lexical + idf, zero rede)
# ---------------------------------------------------------------------------

_STOPWORDS = frozenset(
    "a o as os um uma uns umas de do da dos das em no na nos nas por para com "
    "sem sob sobre e ou que se seu sua seus suas meu minha teu eu voce você ele "
    "ela isso isto esse essa este esta ao aos à às foi ser ter como mais muito "
    "ja já entao então quando onde qual quais quanto quanta porque por que".split()
)


def _norm_tokens(text: str) -> List[str]:
    """Tokenização pt-BR: minúsculas, sem acentos, apenas alfanuméricos."""
    folded = unicodedata.normalize("NFKD", (text or "").lower())
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return [t for t in re.split(r"[^a-z0-9]+", folded) if t and t not in _STOPWORDS]


def _idf_map(chunks: List[KnowledgeChunk]) -> Dict[str, float]:
    df: Dict[str, int] = {}
    for ch in chunks:
        for tok in set(_norm_tokens(f"{ch.titulo} {ch.texto}")):
            df[tok] = df.get(tok, 0) + 1
    n = max(1, len(chunks))
    return {tok: math.log(1.0 + n / (1.0 + freq)) for tok, freq in df.items()}


_IDF_CACHE: Optional[Dict[str, float]] = None


def _idf() -> Dict[str, float]:
    global _IDF_CACHE
    if _IDF_CACHE is None:
        _IDF_CACHE = _idf_map(corpus())
    return _IDF_CACHE


def retrieve(query: str, k: int = 4) -> List[Tuple[KnowledgeChunk, float]]:
    """Retorna os ``k`` chunks mais relevantes para ``query``.

    Score = Σ idf(token) nas ocorrências do corpo + bônus idf×2 quando o
    token aparece nas keywords/título do chunk. Ordenado por score; itens
    com score 0 são descartados.
    """
    q_tokens = _norm_tokens(query)
    if not q_tokens:
        return []
    idf = _idf()
    scored: List[Tuple[KnowledgeChunk, float]] = []
    for ch in corpus():
        body_tokens = _norm_tokens(f"{ch.titulo} {ch.texto}")
        body_set = set(body_tokens)
        kw_set = set(_norm_tokens(" ".join(ch.keywords)) )
        score = 0.0
        for tok in q_tokens:
            w = idf.get(tok, 0.0)
            if w <= 0:
                continue
            if tok in body_set:
                score += w
            if tok in kw_set:
                score += 2.0 * w
        if score > 0:
            scored.append((ch, round(score, 4)))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]


# Saturação de confiança: score acima disto já conta como "alta confiança".
_CONFIDENCE_SATURATION = 14.0
_MIN_CONFIDENCE = 0.16


def _confidence(hits: List[Tuple[KnowledgeChunk, float]]) -> float:
    if not hits:
        return 0.0
    return round(min(1.0, hits[0][1] / _CONFIDENCE_SATURATION), 3)


# ---------------------------------------------------------------------------
# 3. Sanitização LGPD (defesa em profundidade — worker n8n já sanitiza)
# ---------------------------------------------------------------------------

sanitize_pii = guardrails.sanitize_pii


# ---------------------------------------------------------------------------
# 4. Escalonamento humano (handoff)
# ---------------------------------------------------------------------------

_ESCALATION_RULES: Tuple[Tuple[str, "re.Pattern[str]"], ...] = (
    ("emergencia", re.compile(
        r"(suic[ií]di|\bme\s+matar|tirar\s+(a\s+|minha\s+|a\s+minha\s+|minha\s+pr[óo]pria\s+|a\s+pr[óo]pria\s+)?vida|"
        r"acabar\s+com\s+(a\s+|minha\s+|a\s+minha\s+|minha\s+pr[óo]pria\s+)?vida|acabar\s+com\s+tudo|"
        r"\bme\s+jogar|pular\s+(d[aoe]\s+|de\s+uma\s+|numa?\s+)?(ponte|pr[ée]dio|viaduto|penhasco|ribanceira)|"
        r"n[aã]o\s+(aguento|ag[uü]ento|quero|consigo|suporto)\s+mais\s+(viver|essa\s+vida|esta\s+vida)|"
        r"(quero|queria|prefiro|prefiria|vontade\s+de)\s+morrer\b|melhor\s+(se\s+eu\s+)?(estar\s+|estivesse\s+|fosse\s+)?mort[oa]\b|"
        r"\bfim\s+[àa]\s+(minha\s+|a\s+minha\s+)?vida|dar\s+(um\s+)?fim\s+(em\s+mim|na?\s+(minha\s+)?vida)|"
        r"desistir\s+de\s+viver|(quero|queria|vontade\s+de)\s+sumir|sumir\s+(pra|para)\s+sempre|sumir\s+do\s+mundo|"
        r"\bme\s+(cortar|machucar|enforcar)|fazer\s+mal\s+[àa]\s+mim|"
        r"vida\s+n[aã]o\s+(faz\s+sentido|vale\s+(mais\s+)?a\s+pena)|n[aã]o\s+(faz\s+sentido|vale\s+(mais\s+)?a\s+pena)\s+viver|"
        r"emerg[êe]ncia|urg[êe]ncia\s+m[ée]dica)",
        re.IGNORECASE)),
    ("dados_pessoais_lgpd", re.compile(
        r"(apagar|excluir|deletar|corrigir|retificar|esquecer)\s+.{0,30}\b(dados|cadastro|cpf|cnpj|informa[çc][õo]es)\b"
        r"|\bmeus\s+dados\b|\b(lgpd)\b", re.IGNORECASE)),
    ("tema_sensivel", re.compile(
        r"(nome\s+sujo|serasa|spc|protesto|negativad|d[íi]vida\s+(em\s+)?atras|renegocia|"
        r"parcela\s+atrasada|execu[çc][ãa]o|busca\s+e\s+apreens|recupera[çc][ãa]o\s+judicial|"
        r"fal[êe]ncia|advogad|processo\s+judicial|processar|a[çc][ãa]o\s+judicial)",
        re.IGNORECASE)),
    ("pedido_humano", re.compile(
        r"(falar|conversar|atendimento|contato)\b.{0,30}\b(humano|pessoa|atendente|algu[ée]m|"
        r"gente|equipe|especialista|consultor|gerente|operador)\b"
        r"|\b(atendente|atendimento\s+humano|pessoa\s+real|operador\s+humano|"
        r"chama\s+(o\s+|a\s+)?(respons[áa]vel|equipe|pessoa)|falar\s+com\s+(a\s+)?equipe)\b",
        re.IGNORECASE)),
)

_HANDOFF_TEXTS: Dict[str, str] = {
    "emergencia": (
        "Se for uma emergência ou risco à sua vida, ligue 188 (CVV) agora — "
        "funciona 24h, de graça. Deixei sua mensagem sinalizada como urgente "
        "para a equipe do Desenvolve TO."
    ),
    "dados_pessoais_lgpd": (
        "Entendi — pedidos sobre seus dados pessoais (ver, corrigir ou apagar) "
        "são tratados direto pela nossa equipe, como manda a LGPD. Vou "
        "encaminhar agora e você recebe o retorno por aqui em horário comercial."
    ),
    "tema_sensivel": (
        "Esse assunto precisa de um especialista da equipe — não é algo que eu "
        "possa decidir por aqui sem te prejudicar. Vou sinalizar para um "
        "consultor do Desenvolve TO te responder em horário comercial. Se "
        "quiser, adiante o essencial em uma frase que eu repasso."
    ),
    "pedido_humano": (
        "Claro — vou chamar a equipe. Um especialista do Desenvolve TO te "
        "responde por aqui em horário comercial. Se quiser, já deixe sua "
        "dúvida resumida em uma frase que eu repasso."
    ),
    "baixa_confianca": (
        "Não encontrei uma resposta confiável para isso na nossa base — "
        "prefiro não chutar. Vou sinalizar sua dúvida para a equipe do "
        "Desenvolve TO; enquanto isso, posso ajudar com FNO, garantias, "
        "documentos ou o andamento do seu projeto."
    ),
}


def detect_escalation(text: str) -> Optional[str]:
    """Detecta gatilhos de escalonamento humano na mensagem já sanitizada.

    Retorna o código do motivo (``emergencia``, ``dados_pessoais_lgpd``,
    ``tema_sensivel``, ``pedido_humano``) ou ``None``. A ordem importa:
    emergência prevalece sobre as demais.
    """
    for reason, pattern in _ESCALATION_RULES:
        if pattern.search(text or ""):
            return reason
    return None


# ---------------------------------------------------------------------------
# 5. Grounding numérico — número na resposta só se vier de uma fonte
# ---------------------------------------------------------------------------

# Átomos TIPADOS (unidade, Decimal): R$, %, x, meses (anos×12), dias, número nu
# (>= 2 dígitos) e referências normativas "7.827/1989". Números de 1 dígito só
# entram quando acompanhados de unidade; por extenso é convertido antes.
_NUM = r"\d+(?:\.\d{3})*(?:,\d+)?|\d+(?:[.,]\d+)?"
_LEGAL_REF_RE = re.compile(r"\b\d{1,3}(?:\.\d{3})*/\d{4}\b")
_MONEY_RE = re.compile(
    rf"R\$\s*({_NUM})(?:\s*(milh(?:ão|ões|ao|oes)|bilh(?:ão|ões|ao|oes)|mil))?", re.IGNORECASE
)
_PCT_RE = re.compile(rf"({_NUM})\s*%")
_MULT_RE = re.compile(rf"({_NUM})\s*(?:x|vezes)\b", re.IGNORECASE)
_TIME_RE = re.compile(rf"({_NUM})\s*(anos?|mes(?:es)?|mês|dias?)\b", re.IGNORECASE)
_BARE_RE = re.compile(rf"(?<![\d.,])({_NUM})(?![\d.,]*\d)")
_MONEY_SCALE = {
    "mil": 10**3,
    "milhão": 10**6, "milhões": 10**6, "milhao": 10**6, "milhoes": 10**6,
    "bilhão": 10**9, "bilhões": 10**9, "bilhao": 10**9, "bilhoes": 10**9,
}

_WORD_VAL = {
    "zero": 0, "um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "tres": 3,
    "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9,
    "dez": 10, "onze": 11, "doze": 12, "treze": 13, "catorze": 14,
    "quatorze": 14, "quinze": 15, "dezesseis": 16, "dezessete": 17,
    "dezoito": 18, "dezenove": 19, "vinte": 20, "trinta": 30, "quarenta": 40,
    "cinquenta": 50, "sessenta": 60, "setenta": 70, "oitenta": 80,
    "noventa": 90, "cem": 100, "cento": 100, "duzentos": 200, "duzentas": 200,
    "trezentos": 300, "trezentas": 300, "quatrocentos": 400,
    "quatrocentas": 400, "quinhentos": 500, "quinhentas": 500,
    "seiscentos": 600, "seiscentas": 600, "setecentos": 700,
    "setecentas": 700, "oitocentos": 800, "oitocentas": 800,
    "novecentos": 900, "novecentas": 900,
}
_WORD_MULT = {"mil": 10**3, "milhão": 10**6, "milhao": 10**6, "milhões": 10**6,
              "milhoes": 10**6, "bilhão": 10**9, "bilhao": 10**9,
              "bilhões": 10**9, "bilhoes": 10**9}
_NUMWORD = "|".join(sorted([*_WORD_VAL, *_WORD_MULT], key=len, reverse=True))
_WORDS_RE = re.compile(
    rf"\b((?:{_NUMWORD})(?:\s+(?:e\s+|de\s+)?(?:{_NUMWORD}))*)\s+(?:de\s+)?"
    r"(por\s+cento|anos?|mes(?:es)?|mês|dias?|vezes|reais|real)\b",
    re.IGNORECASE,
)


def _words_value(phrase: str) -> int:
    total = cur = 0
    for w in re.findall(r"[^\W\d_]+", phrase.lower()):
        if w in _WORD_VAL:
            cur += _WORD_VAL[w]
        elif w in _WORD_MULT:
            m = _WORD_MULT[w]
            cur = (cur or 1) * m
            if m >= 10**6:
                total, cur = total + cur, 0
    return total + cur


def _spelled_to_digits(text: str) -> str:
    """Converte 'três por cento'→'3%', 'nove anos'→'9 anos', 'dez mil reais'→
    'R$ 10000' (só quando há unidade; 'um banco' permanece intacto)."""
    def _sub(m: "re.Match[str]") -> str:
        n = _words_value(m.group(1))
        unit = re.sub(r"\s+", " ", m.group(2).lower())
        if unit == "por cento":
            return f"{n}%"
        if unit in ("reais", "real"):
            return f"R$ {n}"
        if unit == "vezes":
            return f"{n}x"
        return f"{n} {unit}"
    return _WORDS_RE.sub(_sub, text)


def _dec(raw: str) -> Optional[Decimal]:
    try:
        return Decimal(str(numparse.parse_number(raw, dot_thousands=True)))
    except (ValueError, InvalidOperation):
        return None


def _extract_atoms(text: str) -> set:
    """Átomos ``(unidade, Decimal)`` normalizados do texto (já com por-extenso
    convertido). Unidades: 'R$', '%', 'x', 'm' (meses), 'd' (dias), 'ref'
    (norma, valor=str) e 'n' (número nu >= 2 dígitos)."""
    t = _spelled_to_digits(text or "")
    atoms: set = set()

    def _take(rx, fn):
        nonlocal t
        for m in rx.finditer(t):
            fn(m)
        t = rx.sub(" ", t)

    _take(_LEGAL_REF_RE, lambda m: atoms.add(("ref", m.group(0))))

    def _money(m):
        v = _dec(m.group(1))
        if v is None:
            return
        v *= _MONEY_SCALE.get((m.group(2) or "").lower(), 1)
        atoms.add(("R$", v))
    _take(_MONEY_RE, _money)

    def _typed(unit):
        def _f(m):
            v = _dec(m.group(1))
            if v is None:
                return
            u = unit
            if unit == "t":
                w = m.group(2).lower()
                if w.startswith("dia"):
                    u = "d"
                else:
                    u = "m"
                    if w.startswith("ano"):
                        v *= 12
            atoms.add((u, v))
        return _f
    _take(_PCT_RE, _typed("%"))
    _take(_MULT_RE, _typed("x"))
    _take(_TIME_RE, _typed("t"))

    for m in _BARE_RE.finditer(t):
        raw = m.group(1)
        v = _dec(raw)
        if v is not None and (len(re.sub(r"\D", "", raw)) >= 2):
            atoms.add(("n", v))
    return atoms


def _allowed_numbers(chunks: List[KnowledgeChunk]) -> set:
    """Conjunto de átomos tipados permitidos (das fontes + literais
    normativos do allowlist do guardrails, que valem só como número nu/ref)."""
    allowed: set = set()
    for ch in chunks:
        allowed |= _extract_atoms(f"{ch.titulo} {ch.fonte} {ch.texto} {ch.resposta_curta}")
    for literal in guardrails.NORMATIVE_LITERAL_ALLOWLIST:
        allowed |= _extract_atoms(literal)
    return allowed


def _atom_grounded(atom: Tuple[str, Any], allowed: set) -> bool:
    if atom in allowed:
        return True
    unit, val = atom
    if unit == "n":
        return any(v == val for _u, v in allowed if _u != "ref")
    return False


_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def ground_reply(text: str, chunks: List[KnowledgeChunk]) -> Tuple[str, int]:
    """Remove sentenças da resposta com cifras ausentes das fontes.

    Aplicada DEPOIS do LLM e ANTES do envio — a Lei de Ferro (motor como
    única autoridade numérica) traduzida para o chat: todo átomo tipado
    (unidade, valor) da resposta precisa existir num dos chunks recuperados
    (ou na allowlist normativa, que vale só como número nu/ref).
    Retorna ``(texto_podado, n_removidas)``.
    """
    if not text:
        return "", 0
    allowed = _allowed_numbers(chunks)
    kept: List[str] = []
    removed = 0
    for sent in _SENTENCE_SPLIT_RE.split(text):
        sent = sent.strip()
        if not sent:
            continue
        ungrounded = any(
            not _atom_grounded(atom, allowed) for atom in _extract_atoms(sent)
        )
        if ungrounded:
            removed += 1
        else:
            kept.append(sent)
    return " ".join(kept).strip(), removed


# ---------------------------------------------------------------------------
# 6. Orquestração da resposta
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = (
    "Você é o assistente oficial do Desenvolve TO (projeto Tocantins 2045) no "
    "WhatsApp, ajudando produtores rurais e pequenos empresários do Tocantins a "
    "montar projeto de financiamento (FNO/BASA, BNDES, Pronampe, FINEP).\n"
    "REGRAS INEGOCIÁVEIS:\n"
    "1. Responda SOMENTE com base nas FONTES listadas — se a resposta não "
    "estiver nelas, diga que vai confirmar com a equipe em vez de inventar.\n"
    "2. Linguagem simples de WhatsApp: frases curtas, tom acolhedor, no máximo "
    "8 linhas, sem jargão técnico sem explicação em 1 frase.\n"
    "3. Toda cifra (R$, %, prazos, números de lei) precisa vir de uma FONTE e "
    "ser seguida da citação (Fonte: <nome da fonte>).\n"
    "4. Nunca prometa aprovação de crédito nem invente dados do projeto; você "
    "não é contador nem advogado — diga isso quando o tema exigir.\n"
    "5. Não peça nem repita CPF, CNPJ ou dados pessoais; se aparecerem "
    "marcadores como [cpf_removido], ignore-os.\n"
    "6. Se houver CONTEXTO DO PROJETO, use-o para personalizar (ex.: dados que "
    "ainda faltam), sem expor valores sensíveis.\n"
    "7. Termine sempre com a próxima ação prática em 1 frase."
)

_PROMISE_RE = re.compile(
    r"\baprovad[oa]s?\b|\bsem\s+(?:nenhum\s+)?riscos?\b|\bgarantid[oa]s?\b"
    r"|\bcerteza\b|\bcr[eé]dito\s+(?:liberado|assegurado)\b",
    re.IGNORECASE,
)
_HAS_FONTE_RE = re.compile(r"fonte\s*:", re.IGNORECASE)


def has_promise(text: str) -> bool:
    """True se o texto promete aprovação/garantia/ausência de risco (regra 4)."""
    return bool(_PROMISE_RE.search(text or ""))


def ensure_citations(text: str, chunks: List[KnowledgeChunk]) -> str:
    """Regra 3 imposta por código: toda sentença com cifra termina com
    ``(Fonte: ...)``; se o LLM omitiu, anexa a fonte do chunk que melhor cobre
    os átomos da sentença."""
    out: List[str] = []
    for sent in _SENTENCE_SPLIT_RE.split(text or ""):
        sent = sent.strip()
        if not sent:
            continue
        atoms = _extract_atoms(sent)
        if atoms and not _HAS_FONTE_RE.search(sent) and chunks:
            best = max(
                chunks,
                key=lambda ch: sum(
                    _atom_grounded(a, _extract_atoms(
                        f"{ch.titulo} {ch.fonte} {ch.texto} {ch.resposta_curta}"))
                    for a in atoms),
            )
            sent = f"{sent.rstrip()} (Fonte: {best.fonte})"
        out.append(sent)
    return " ".join(out)


_MAX_REPLY_CHARS = 1100
_THINK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)


def _extractive_fallback(hits: List[Tuple[KnowledgeChunk, float]]) -> str:
    """Resposta extrativa determinística quando o LLM está indisponível:
    concatena a resposta_curta dos 2 melhores chunks (já com fonte)."""
    partes = [ch.resposta_curta.strip() for ch, _ in hits[:2] if ch.resposta_curta]
    if not partes and hits:
        partes = [hits[0][0].texto[:400].strip()]
    reply = "\n\n".join(partes)
    return reply[:_MAX_REPLY_CHARS]


def _build_user_prompt(query: str, hits: List[Tuple[KnowledgeChunk, float]],
                       contexto: str) -> str:
    fontes = []
    for i, (ch, _score) in enumerate(hits, start=1):
        fontes.append(
            f"[FONTE {i}] {ch.titulo}\nFonte: {ch.fonte}\nTrecho: {ch.texto}"
        )
    bloco_fontes = "\n\n".join(fontes)
    bloco_ctx = (
        f"[CONTEXTO DO PROJETO — usar para orientar, sem revelar dados sensíveis]\n"
        f"{contexto}\n[/CONTEXTO]\n\n"
    ) if contexto else ""
    return (
        f"{bloco_ctx}FONTES DISPONÍVEIS:\n{bloco_fontes}\n\n"
        f"PERGUNTA DO PRODUTOR:\n{query}"
    )


def responder(
    message: str,
    contexto: str = "",
    channel: str = "whatsapp",
    session_id: str = "",
) -> Dict[str, Any]:
    """Responde uma mensagem do bot com RAG próprio + Bedrock + guardrails.

    Contrato (consumido pelo worker n8n ``tds-rag-worker``):
    ``ok``, ``reply_text``, ``sources`` (id/titulo/fonte), ``confidence``,
    ``escalate`` + ``escalation_reason``, ``engine``, ``pii_detected``,
    ``project_context_used``, ``latency_ms``, ``version``.
    """
    t0 = time.perf_counter()

    def _done(**kw) -> Dict[str, Any]:
        kw.setdefault("latency_ms", int((time.perf_counter() - t0) * 1000))
        kw.setdefault("version", BOT_BRAIN_VERSION)
        return kw

    clean, pii_found = sanitize_pii(message)
    ctx_clean, ctx_pii = sanitize_pii(contexto)
    pii_detected = list(dict.fromkeys(pii_found + ctx_pii))
    if not clean.strip():
        return _done(
            ok=True,
            reply_text=("Recebi sua mensagem. Pode me perguntar sobre FNO, "
                        "garantias, documentos ou o andamento do seu projeto?"),
            sources=[], confidence=0.0, escalate=False, escalation_reason=None,
            engine="empty_input", pii_detected=pii_detected,
            project_context_used=bool(contexto),
        )

    # 1) Escalonamento explícito/sensível — handoff determinístico, sem LLM.
    reason = detect_escalation(clean)
    if reason:
        return _done(
            ok=True,
            reply_text=_HANDOFF_TEXTS[reason],
            sources=[], confidence=0.0, escalate=True,
            escalation_reason=reason, engine="handoff_template",
            pii_detected=pii_detected, project_context_used=bool(contexto),
        )

    # 2) Retrieval.
    hits = retrieve(clean, k=4)
    confidence = _confidence(hits)
    chunks = [ch for ch, _ in hits]

    if not hits or confidence < _MIN_CONFIDENCE:
        return _done(
            ok=True,
            reply_text=_HANDOFF_TEXTS["baixa_confianca"],
            sources=[], confidence=confidence, escalate=True,
            escalation_reason="baixa_confianca", engine="no_retrieval",
            pii_detected=pii_detected, project_context_used=bool(contexto),
        )

    # 3) Geração ancorada no Bedrock (TaskTier reasoning — raciocínio de
    #    conversa; o router já aplica a cadeia frontier e o guardrail
    #    leizat77ge1c via env).
    engine = ""
    reply = ""
    txt, engine = aws_bedrock.invoke_bedrock_messages(
        [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(clean, hits, ctx_clean)},
        ],
        temperature=0.2,
        max_tokens=700,
        task_tier="reasoning",
        feature="bot_reply",
    )
    if txt:
        txt = _THINK_RE.sub("", txt).strip()
        grounded, removed = ground_reply(txt, chunks)
        if has_promise(txt) or has_promise(grounded):
            engine = "ungrounded_fallback"  # promessa de aprovação/garantia
            reply = (
                "Não posso prometer o resultado do seu financiamento — quem "
                "decide é o banco, na análise do projeto. Posso te explicar o "
                "que o banco avalia ou conectar você com a equipe do "
                "Desenvolve TO."
            )
        elif grounded and (removed == 0 or len(grounded) >= 60):
            reply = ensure_citations(grounded, chunks)[:_MAX_REPLY_CHARS]
        else:
            engine = "ungrounded_fallback"  # resposta desancorada

    # 4) Fallback honesto (Bedrock off/falhou/saída desancorada).
    if not reply:
        reply = _extractive_fallback(hits)
        engine = engine or "deterministic_fallback"

    return _done(
        ok=True,
        reply_text=reply[:_MAX_REPLY_CHARS],
        sources=[{"id": ch.id, "titulo": ch.titulo, "fonte": ch.fonte}
                 for ch in chunks[:3]],
        confidence=confidence,
        escalate=False,
        escalation_reason=None,
        engine=engine,
        pii_detected=pii_detected,
        project_context_used=bool(contexto),
    )
