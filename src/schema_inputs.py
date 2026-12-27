"""Contrato único Schema-Driven Form & Stepper (BL-08).

Expõe ``GET /schema/project-inputs`` derivando os campos diretamente de
``MinimumViableProjectInputs`` (fonte única de verdade). As telas da Web
(``static_index.html``) e do app Flutter ainda não leem este contrato; ele
existe para que passem a ler e deixem de divergir.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Dict, List, Optional

from fastapi import APIRouter

from src import plain_language
from src.engine import MinimumViableProjectInputs

SCHEMA_VERSION = "1.0.0"

router = APIRouter(tags=["Contrato Schema & Stepper (BL-08)"])

# Passos canônicos da jornada guiada (espelhados por TrilhaPage._passos no Flutter
# e pela Trilha Web — garante que o passo intermediário `analises` exista como estado ativo).
PASSOS_TRILHA: List[Dict[str, Any]] = [
    {
        "indice": 0,
        "id": "dados_projeto",
        "rotulo": "Dados do projeto",
        "ativo_quando": "sem_calculo_ou_premissas_alteradas",
        "habilitado_quando": "sempre",
    },
    {
        "indice": 1,
        "id": "analises",
        "rotulo": "Análises",
        "ativo_quando": "apos_calcular_antes_revisao_memorial",
        "habilitado_quando": "com_calculo",
    },
    {
        "indice": 2,
        "id": "memorial_hash",
        "rotulo": "Memorial com hash",
        "ativo_quando": "ao_revisar_memorial",
        "habilitado_quando": "com_calculo",
    },
]

ETAPAS_FORMULARIO: List[Dict[str, Any]] = [
    {
        "id": "identificacao",
        "ordem": 1,
        "titulo": "Identificação e Local",
        "modo": "guiado",
        "descricao": "Quem propõe, onde fica o empreendimento e em qual setor atua.",
    },
    {
        "id": "produto_receita",
        "ordem": 2,
        "titulo": "Produto, Capacidade e Receita",
        "modo": "guiado",
        "descricao": "O que será produzido, volume anual, preço de venda e curva de ocupação.",
    },
    {
        "id": "custos_investimentos",
        "ordem": 3,
        "titulo": "Insumos, Equipe e Investimentos (CAPEX)",
        "modo": "guiado",
        "descricao": "Ficha técnica, mão de obra, obras civis, máquinas e equipamentos.",
    },
    {
        "id": "financiamento_prazos",
        "ordem": 4,
        "titulo": "Financiamento, Prazos e Tributos",
        "modo": "guiado",
        "descricao": "Percentual financiado, juros, capital de giro associado e regime tributário.",
    },
    {
        "id": "tecnico_avancado",
        "ordem": 5,
        "titulo": "Parâmetros Técnicos e Regulatórios Avançados",
        "modo": "tecnico",
        "descricao": "WACC/Selic, reforma tributária, ICMS-ST, SCR, garantias, societário e convenções.",
    },
]

# Metadados semânticos dos principais campos (os demais campos do dataclass são
# inferidos automaticamente para garantir cobertura 100% sem manutenção duplicada).
_FIELD_META: Dict[str, Dict[str, Any]] = {
    "cnpj_ou_cpf": {
        "etapa_id": "identificacao",
        "modo": "guiado",
        "rotulo": "CNPJ ou CPF do proponente",
        "por_que_perguntamos": "Identifica o proponente e permite checar porte, enquadramento FNO/FCO e checklist cadastral.",
        "obrigatorio_protocolo": True,
    },
    "razao_social": {
        "etapa_id": "identificacao",
        "modo": "guiado",
        "rotulo": "Nome da empresa ou produtor",
        "por_que_perguntamos": "Compõe a capa e a identificação oficial da Carta Consulta e do Projeto Definitivo.",
        "obrigatorio_protocolo": True,
    },
    "municipio": {
        "etapa_id": "identificacao",
        "modo": "guiado",
        "rotulo": "Município do empreendimento",
        "por_que_perguntamos": "Define prioridade PNDR, fator de localização FNO e elegibilidade a programas regionais.",
        "obrigatorio_protocolo": True,
    },
    "uf": {
        "etapa_id": "identificacao",
        "modo": "guiado",
        "rotulo": "UF",
        "por_que_perguntamos": "Determina o fundo constitucional competente (FNO/FCO/FNE) segundo a Lei nº 7.827/1989.",
        "obrigatorio_protocolo": True,
    },
    "setor": {
        "etapa_id": "identificacao",
        "modo": "guiado",
        "rotulo": "Setor de atividade",
        "por_que_perguntamos": "Direciona linhas de fomento elegíveis, alíquotas de presunção e incentivos estaduais.",
        "obrigatorio_protocolo": True,
        "opcoes": ["INDUSTRIA", "AGROPECUARIA", "COMERCIO", "SERVICOS", "INOVACAO_CTI"],
    },
    "produto_principal": {
        "etapa_id": "produto_receita",
        "modo": "guiado",
        "rotulo": "Produto ou serviço principal",
        "por_que_perguntamos": "Baseia a projeção de receita, análise de mercado e aderência às vocações do Tocantins.",
        "obrigatorio_protocolo": True,
    },
    "capacidade_instalada_anual_kg": {
        "etapa_id": "produto_receita",
        "modo": "guiado",
        "rotulo": "Capacidade anual instalada",
        "por_que_perguntamos": "Define o teto físico de produção para calcular faturamento, insumos e ponto de equilíbrio.",
        "obrigatorio_protocolo": True,
    },
    "preco_venda_principal_kg": {
        "etapa_id": "produto_receita",
        "modo": "guiado",
        "rotulo": "Preço unitário de venda (R$)",
        "por_que_perguntamos": "Junto com a capacidade e a ocupação anual, determina a Receita Operacional Bruta (ROB).",
        "obrigatorio_protocolo": True,
    },
    "curva_ocupacao_capacidade": {
        "etapa_id": "produto_receita",
        "modo": "guiado",
        "rotulo": "Curva anual de ocupação (%)",
        "por_que_perguntamos": "Reflete a maturação operacional (ramp-up) nos anos do horizonte do financiamento.",
        "obrigatorio_protocolo": True,
    },
    "coef_materia_prima_por_kg": {
        "etapa_id": "custos_investimentos",
        "modo": "guiado",
        "rotulo": "Consumo de matéria-prima por unidade",
        "por_que_perguntamos": "Determina o custo direto variável e a necessidade de estoque de matéria-prima.",
        "obrigatorio_protocolo": True,
    },
    "preco_materia_prima_kg": {
        "etapa_id": "custos_investimentos",
        "modo": "guiado",
        "rotulo": "Custo unitário da matéria-prima (R$)",
        "por_que_perguntamos": "Principal componente do CPV e fator de maior sensibilidade na margem de contribuição.",
        "obrigatorio_protocolo": True,
    },
    "obras_civis_total_rs": {
        "etapa_id": "custos_investimentos",
        "modo": "guiado",
        "rotulo": "Obras civis (R$)",
        "por_que_perguntamos": "Compõe o CAPEX financiável (depreciação fiscal de 4% a.a.) e o quadro de Usos e Fontes.",
        "obrigatorio_protocolo": False,
    },
    "maquinas_equipamentos_total_rs": {
        "etapa_id": "custos_investimentos",
        "modo": "guiado",
        "rotulo": "Máquinas e equipamentos (R$)",
        "por_que_perguntamos": "Compõe o CAPEX financiável (depreciação de 10% a.a.) e a base de alienação fiduciária.",
        "obrigatorio_protocolo": False,
    },
    "folha_direta_anual_rs": {
        "etapa_id": "custos_investimentos",
        "modo": "guiado",
        "rotulo": "Folha direta anual — MOD (R$)",
        "por_que_perguntamos": "Mede o custo fixo de produção e os empregos diretos exigidos no enquadramento social.",
        "obrigatorio_protocolo": False,
    },
    "pct_financiamento_fomento": {
        "etapa_id": "financiamento_prazos",
        "modo": "guiado",
        "rotulo": "Percentual financiado (FNO/FCO)",
        "por_que_perguntamos": "Define a proporção entre financiamento e recursos próprios mantendo Usos == Fontes.",
        "obrigatorio_protocolo": True,
    },
    "taxa_juros_anual_pos_carencia": {
        "etapa_id": "financiamento_prazos",
        "modo": "guiado",
        "rotulo": "Taxa de juros anual",
        "por_que_perguntamos": "Determina os juros e o serviço da dívida usados no ICSD/DSCR bancário.",
        "obrigatorio_protocolo": True,
    },
    "tma_desconto_anual": {
        "etapa_id": "financiamento_prazos",
        "modo": "guiado",
        "rotulo": "Taxa mínima de atratividade (TMA)",
        "por_que_perguntamos": "Taxa de desconto usada no VPL, Payback Descontado e TIRM.",
        "obrigatorio_protocolo": False,
        "termo_plain_language": "TMA",
    },
    "regime_tributario": {
        "etapa_id": "financiamento_prazos",
        "modo": "guiado",
        "rotulo": "Regime tributário",
        "por_que_perguntamos": "Seleciona o cálculo efetivo de IRPJ/CSLL ou DAS (Simples Anexo II) na DRE.",
        "obrigatorio_protocolo": False,
        "opcoes": ["legado", "lucro_real", "lucro_presumido", "simples_anexo_ii"],
    },
    "metodo_tma": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Método de definição da TMA",
        "por_que_perguntamos": "Permite usar TMA fixa, WACC ponderado pelas fontes ou Selic (BCB) + prêmio de risco.",
        "opcoes": ["fixo", "wacc", "selic"],
        "termo_plain_language": "WACC",
    },
    "custo_equity_anual": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Custo do capital próprio (Ke)",
        "por_que_perguntamos": "Componente do WACC aplicado sobre os recursos próprios.",
        "visivel_quando": {"campo": "metodo_tma", "igual": "wacc"},
    },
    "premio_risco_selic": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Prêmio de risco sobre a Selic",
        "por_que_perguntamos": "Somado à meta Selic (BCB SGS-432) quando metodo_tma='selic'.",
        "visivel_quando": {"campo": "metodo_tma", "igual": "selic"},
    },
    "pct_vendas_interestaduais": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Percentual de vendas interestaduais",
        "por_que_perguntamos": "Alimenta a estimativa consultiva de ICMS-ST nas saídas interestaduais.",
        "visivel_quando": {"campo": "aplicar_icms_st", "igual": True},
    },
    "aliquota_icms_interna_destino": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Alíquota interna de ICMS no destino",
        "por_que_perguntamos": "Base para o cálculo consultivo do ICMS-ST.",
        "visivel_quando": {"campo": "aplicar_icms_st", "igual": True},
    },
    "csll_em_caixa": {
        "etapa_id": "tecnico_avancado",
        "modo": "tecnico",
        "rotulo": "Explicitar CSLL no fluxo de caixa (+1 ano)",
        "por_que_perguntamos": "Estorna CSLL na autogeração e lança em B3b com diferimento de 1 ano (idêntico ao IRPJ).",
    },
}


def _infer_type(annotation: Any) -> str:
    txt = str(annotation).lower()
    if "bool" in txt:
        return "boolean"
    if "int" in txt and "float" not in txt and "list" not in txt:
        return "integer"
    if "float" in txt and "list" not in txt:
        return "number"
    if "list" in txt:
        return "array"
    if "dict" in txt:
        return "object"
    return "string"


# O motor usa a empresa do caso-base quando o nome não vem; um formulário não
# pode sugerir a razão social de outra empresa.
_SEM_SUGESTAO = {"razao_social"}


def _field_default(f: dataclasses.Field) -> Any:
    if f.name in _SEM_SUGESTAO:
        return ""
    if f.default is not dataclasses.MISSING:
        return f.default
    if f.default_factory is not dataclasses.MISSING:
        return f.default_factory()
    return None


def _humanize_name(name: str) -> str:
    return name.replace("_rs", " (R$)").replace("_pct", " (%)").replace("_", " ").capitalize()


def build_project_inputs_schema() -> Dict[str, Any]:
    """Constrói o contrato Schema-Driven Form & Stepper a partir do dataclass canônico."""
    campos: List[Dict[str, Any]] = []
    for f in dataclasses.fields(MinimumViableProjectInputs):
        meta = _FIELD_META.get(f.name, {})
        termo_key: Optional[str] = meta.get("termo_plain_language")
        termo_obj = plain_language.PLAIN_LANGUAGE_MAP.get(termo_key) if termo_key else None
        entry: Dict[str, Any] = {
            "nome": f.name,
            "tipo": _infer_type(f.type),
            "default": _field_default(f),
            "etapa_id": meta.get("etapa_id", "tecnico_avancado"),
            "modo": meta.get("modo", "tecnico"),
            "rotulo": meta.get("rotulo", _humanize_name(f.name)),
            "por_que_perguntamos": meta.get(
                "por_que_perguntamos",
                "Parâmetro opcional do motor DAG; quando omitido, aplica-se o valor padrão calibrado.",
            ),
            "obrigatorio_protocolo": bool(meta.get("obrigatorio_protocolo", False)),
        }
        if "opcoes" in meta:
            entry["opcoes"] = list(meta["opcoes"])
        if "visivel_quando" in meta:
            entry["visivel_quando"] = dict(meta["visivel_quando"])
        if termo_obj is not None:
            entry["linguagem_simples"] = {
                "termo": termo_obj.termo,
                "rotulo": termo_obj.rotulo,
                "tooltip": termo_obj.tooltip,
            }
        campos.append(entry)

    return {
        "schema_version": SCHEMA_VERSION,
        "fonte_unica": "MinimumViableProjectInputs",
        "total_campos": len(campos),
        "passos_trilha": list(PASSOS_TRILHA),
        "etapas_formulario": list(ETAPAS_FORMULARIO),
        "campos": campos,
    }


@router.get("/schema/project-inputs")
def get_project_inputs_schema() -> Dict[str, Any]:
    """Contrato único Schema-Driven Form & Stepper para clientes Web e Flutter (BL-08)."""
    return build_project_inputs_schema()
