"""Pré-check socioambiental — critérios do BASA Ambiental (Resolução CMN
nº 4.327/2014, PRSA) antecipados de forma determinística e honesta.

A maior causa de devolução de dossiê no BASA é bloqueio socioambiental
descoberto tarde (área embargada, imóvel rural sem CAR, atividade que exige
licença). Este módulo produz um pré-check **informativo** — nunca finge
consulta externa: cada critério carrega ``onde_verificar`` com o portal
oficial (IBAMA, MTE, SICAR, Naturatins, INCRA/Funai/MMA) e ``fonte_legal``.

Entradas:
- dados do projeto já coletados no payload MVPS (``cnae_principal``,
  ``produto_principal``, ``setor``, ``uf``, ``municipio``);
- bloco **opcional** de autodeclaração ``payload["socioambiental"]`` com
  os campos: ``tipo_imovel`` (``rural``|``urbano``), ``possui_car``,
  ``car_numero``, ``coordenadas_declaradas``, ``embargos_conhecidos``,
  ``consta_lista_suja``, ``sobreposicao_territorial``, ``app_rl_regular``,
  ``usa_agua``, ``possui_outorga``, ``possui_licenca_ambiental``,
  ``possui_ctf``.

Regras duras:
- ausência de autodeclaração **nunca** vira ``ok`` — vira ``pendente`` ou
  ``nao_verificado``;
- ``tipo_imovel == "urbano"`` → critérios de imóvel rural
  (``SOBREPOSICAO_TERRITORIAL``, ``CAR``, ``GEODESICAS``, ``APP_RL``) viram
  ``nao_se_aplica``; ``tipo_imovel`` não declarado → ficam ``pendente``
  (não se presume rural);
- mapa atividade→licenciamento é conservador: na dúvida,
  ``exige_provavel``.

Determinístico, sem I/O, sem rede.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Constantes de status, classe, limites BASA Ambiental 2026 e disclaimer
# ---------------------------------------------------------------------------

STATUS_OK = "ok"
STATUS_PENDENTE = "pendente"
STATUS_ATENCAO = "atencao"
STATUS_NAO_VERIFICADO = "nao_verificado"
STATUS_NAO_SE_APLICA = "nao_se_aplica"

CLASSE_RESTRITIVO = "restritivo"
CLASSE_CONDICIONAL = "condicional"
CLASSE_INFORMATIVO = "informativo"

EXIGE_PROVAVEL = "exige_provavel"
POSSIVEL_DISPENSA = "possivel_dispensa"

PORTAL_BASA_AMBIENTAL_URL = "https://ambiental.bancoamazonia.com.br/"
PORTAL_BASA_AMBIENTAL_OBRIGATORIO_DESDE = "2026-07-06"
VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS = 90
AVISO_VENCIMENTO_PROTOCOLO_DIAS = 15
LIMITE_VEGETACAO_DENSA_HA = 0.5
LIMITE_UPLOAD_PDF_MB = 3.0
LIMITE_UPLOAD_PDF_BYTES = 3 * 1024 * 1024  # 3.145.728 bytes (3 MB)
MIN_CASAS_DECIMAIS_SIRGAS2000 = 6
DATUM_OFICIAL_SIRGAS2000 = "SIRGAS2000"

ASSINATURAS_LGPD_OBRIGATORIAS: Tuple[Tuple[str, str], ...] = (
    ("proponente", "Proponente / Mutuário"),
    ("projetista", "Projetista / Responsável Técnico"),
    ("proprietario_car", "Proprietário(s) do CAR"),
    ("proprietario_imovel", "Proprietário do Imóvel"),
)

# 3 hipóteses oficiais de dispensa de apresentar CAR (conhecimento/03 §2.2)
DISPENSAS_CAR_OFICIAIS: Dict[str, Dict[str, str]] = {
    "PESCADOR_ARTESANAL": {
        "codigo": "PESCADOR_ARTESANAL",
        "titulo": "Pescador artesanal sem propriedade rural",
        "regra": (
            "Pescadores artesanais com documento do órgão competente, "
            "sem propriedade rural, em projeto de pesca artesanal."
        ),
        "requisito_comprobatorio": "Registro/documento oficial de pescador artesanal (RGP/órgão competente) e ausência de propriedade rural.",
    },
    "EXTRATIVISTA_SEM_PROPRIEDADE": {
        "codigo": "EXTRATIVISTA_SEM_PROPRIEDADE",
        "titulo": "Extrativista sem propriedade rural fora de UC",
        "regra": (
            "Extrativistas sem propriedade rural e não ocupantes de "
            "Unidades de Conservação."
        ),
        "requisito_comprobatorio": "Autodeclaração/cadastro de extrativista sem propriedade rural e fora de Unidade de Conservação.",
    },
    "INDIGENA_TERRA_INDIGENA": {
        "codigo": "INDIGENA_TERRA_INDIGENA",
        "titulo": "Indígena em Terra Indígena (Funai/SICAR)",
        "regra": (
            "Indígenas em Terras Indígenas indicadas pela Funai ao SICAR, "
            "desde que não proprietários de imóveis rurais."
        ),
        "requisito_comprobatorio": "Terra Indígena indicada pela Funai ao SICAR e não titularidade de imóvel rural particular.",
    },
}

# 3 hipóteses oficiais de CAR Perímetro / Coletivo (conhecimento/03 §2.2)
CAR_COLETIVOS_OFICIAIS: Dict[str, Dict[str, str]] = {
    "UC_USO_SUSTENTAVEL": {
        "codigo": "UC_USO_SUSTENTAVEL",
        "titulo": "Unidade de Conservação de Uso Sustentável (CAR da UC)",
        "regra": (
            "Povos e comunidades tradicionais regulares em Unidades de "
            "Conservação de Uso Sustentável (CAR da UC pelo órgão gestor), "
            "com desenho de perímetro/lote no portal para PRONAF."
        ),
    },
    "QUILOMBOLA_TERRITORIO_COLETIVO": {
        "codigo": "QUILOMBOLA_TERRITORIO_COLETIVO",
        "titulo": "Território Quilombola / Comunidade Tradicional Coletiva",
        "regra": (
            "Quilombolas e povos/comunidades tradicionais em territórios "
            "coletivos (CAR pelo órgão gestor ou entidade representativa), "
            "com desenho de perímetro/lote no portal para PRONAF."
        ),
    },
    "ASSENTAMENTO_REFORMA_AGRARIA": {
        "codigo": "ASSENTAMENTO_REFORMA_AGRARIA",
        "titulo": "Assentamento da Reforma Agrária",
        "regra": (
            "Assentamentos da reforma agrária com CAR do assentamento/lote "
            "e desenho manual do lote/território no portal BASA Ambiental."
        ),
    },
}

# Percentuais mínimos de Reserva Legal por bioma/região (Código Florestal + NP 415)
RESERVA_LEGAL_MIN_BIOMA_PCT: Dict[str, float] = {
    "amazonia_floresta": 80.0,
    "floresta_amazonica": 80.0,
    "amazonia_legal_floresta": 80.0,
    "amazonia_cerrado": 35.0,
    "cerrado_amazonia_legal": 35.0,
    "cerrado": 35.0,
    "demais_regioes": 20.0,
    "campos_gerais": 20.0,
}

# 7 Pilares do Formulário ASG (NP 415 — Apêndice G, conhecimento/03 §4)
PILARES_ASG_NP415: Tuple[Dict[str, Any], ...] = (
    {
        "numero": 1,
        "codigo": "I_AMBIENTAL_REGULARIDADE_RURAL",
        "titulo": "I. Ambiental — Regularidade Rural",
        "base_legal": "Lei nº 12.651/2012 (Código Florestal); Res. CMN nº 3.545/2008",
        "campos": (
            "ccir_vigente",
            "car_vigente",
            "reserva_legal_regular",
            "app_preservada",
            "tac_em_cumprimento",
            "manejo_florestal_regular",
        ),
    },
    {
        "numero": 2,
        "codigo": "II_AMBIENTAL_IMPACTO_PROJETO",
        "titulo": "II. Ambiental — Impacto do Projeto",
        "base_legal": "Res. CONAMA nº 237/1997; Lei nº 10.165/2000 (TCFA); Lei nº 9.433/1997; NP 415",
        "campos": (
            "licenciamento_regular",
            "tcfa_ibama_atualizada",
            "estudo_ambiental_aprovado",
            "avaliacao_risco_climatico",
            "outorga_hidrica_regular",
            "medidas_mitigadoras_definidas",
        ),
    },
    {
        "numero": 3,
        "codigo": "III_AMBIENTAL_GESTAO_AMBIENTAL",
        "titulo": "III. Ambiental — Gestão Ambiental",
        "base_legal": "Política Socioambiental BASA (NP 415)",
        "campos": (
            "melhoria_desempenho_ambiental",
            "coleta_seletiva_residuos",
            "ecoeficiencia_3rs",
            "plano_reducao_agua_energia",
            "sem_autuacoes_ambientais_2_anos",
            "provisao_passivo_ambiental_balanco",
        ),
    },
    {
        "numero": 4,
        "codigo": "IV_SOCIAL_EMPREGADOS",
        "titulo": "IV. Social — Empregados",
        "base_legal": "CLT / Legislação Trabalhista e Previdenciária; NP 415",
        "campos": (
            "direitos_trabalhistas_previdenciarios",
            "sem_autuacoes_trabalhistas_2_anos",
            "combate_trabalho_infantil_escravo",
            "diversidade_nao_discriminacao",
            "inclusao_pcd",
            "combate_assedio_moral_sexual",
            "fornecimento_epi_epc",
            "saude_ocupacional_sst",
        ),
    },
    {
        "numero": 5,
        "codigo": "V_SOCIAL_SOCIEDADE",
        "titulo": "V. Social — Sociedade",
        "base_legal": "NP 415 — Apêndice G BASA",
        "campos": (
            "beneficios_comunidade",
            "mapeamento_impactos_influencia",
            "dialogo_comunitario",
            "prevencao_riscos_comunidade",
            "canais_atendimento_cliente",
            "conformidade_tributaria_nao_sonegacao",
        ),
    },
    {
        "numero": 6,
        "codigo": "VI_SOCIAL_FORNECEDORES_TERCEIRIZADOS",
        "titulo": "VI. Social — Fornecedores e Terceirizados",
        "base_legal": "NP 415 — Apêndice G BASA",
        "campos": (
            "priorizacao_fornecedores_sustentaveis",
            "regularidade_trabalhista_terceirizados",
            "programa_inducao_cadeia",
        ),
    },
    {
        "numero": 7,
        "codigo": "VII_GOVERNANCA_ESTRATEGIA",
        "titulo": "VII. Governança — Estratégia",
        "base_legal": "NP 415 — Apêndice G BASA; Lei nº 12.846/2013",
        "campos": (
            "politica_socioambiental_documentada",
            "area_responsavel_dedicado",
            "codigo_etica_anticorrupcao",
            "relatorio_sustentabilidade_anual",
        ),
    },
)

DISCLAIMER_PRE_CHECK = (
    "Pré-checklist informativo — não substitui a análise oficial do BASA "
    "Ambiental nem garante aprovação. Os resultados refletem autodeclarações "
    "do proponente e heurísticas conservadoras; confirme cada critério nos "
    "portais oficiais indicados antes do protocolo."
)

# ---------------------------------------------------------------------------
# Portais oficiais de verificação (domínios públicos amplamente conhecidos)
# ---------------------------------------------------------------------------

_ONDE_VERIFICAR = {
    "EMBARGOS": (
        "IBAMA — Consulta pública de áreas embargadas e autos de infração: "
        "https://servicos.ibama.gov.br/ctf/publico/areasembargadas/"
        "ConsultaPublicaAreasEmbargadas.php"
    ),
    "TRABALHO_ESCRAVO": (
        "MTE — Cadastro de Empregadores ('Lista Suja' do trabalho escravo): "
        "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/"
        "inspecao-do-trabalho/cadastro_de_empregadores"
    ),
    "SOBREPOSICAO_TERRITORIAL": (
        "Funai — terras indígenas (https://www.gov.br/funai); INCRA — "
        "SIGEF/CNIR, certificação de imóvel rural e territórios quilombolas "
        "(https://sigef.incra.gov.br); MMA — CNUC, unidades de conservação "
        "(https://www.gov.br/mma)"
    ),
    "CAR": (
        "SICAR — Sistema Nacional de Cadastro Ambiental Rural: "
        "https://www.car.gov.br"
    ),
    "GEODESICAS": (
        "INCRA — SIGEF, certificação de imóveis rurais georreferenciados "
        "(https://sigef.incra.gov.br); BASA — modelo 'Declaração de "
        "Coordenadas Geodésicas' e Planilha AmazôniaRural (Orientações de "
        "Fomento: https://www.bancoamazonia.com.br)"
    ),
    "LICENCA_AMBIENTAL": (
        "Naturatins — órgão ambiental estadual do Tocantins "
        "(https://www.naturatins.to.gov.br); IBAMA para empreendimentos de "
        "âmbito federal (https://www.gov.br/ibama)"
    ),
    "APP_RL": (
        "SICAR — análise de APP e Reserva Legal vinculada ao CAR: "
        "https://www.car.gov.br; Naturatins — PRA/regularização "
        "(https://www.naturatins.to.gov.br)"
    ),
    "OUTORGA_AGUA": (
        "ANA — outorga de uso de recursos hídricos de domínio da União "
        "(https://www.gov.br/ana); Naturatins — outorga estadual no TO "
        "(https://www.naturatins.to.gov.br)"
    ),
    "CTF_IBAMA": (
        "IBAMA — Cadastro Técnico Federal (CTF) de atividades "
        "potencialmente poluidoras: https://servicos.ibama.gov.br/ctf"
    ),
    "DISPENSA_DOCUMENTAL": (
        "BASA — Orientações de Fomento, modelos de declaração de dispensa "
        "de licenciamento (https://www.bancoamazonia.com.br); Naturatins — "
        "confirmação de enquadramento (https://www.naturatins.to.gov.br)"
    ),
}

_FONTES_LEGAIS = {
    "EMBARGOS": (
        "Resolução CMN nº 4.327/2014 (PRSA — verificação de embargos "
        "ambientais); Decreto nº 6.514/2008 (infrações e embargos)"
    ),
    "TRABALHO_ESCRAVO": (
        "Lei nº 10.803/2003 (Cadastro de Empregadores — 'Lista Suja'); "
        "Resolução CMN nº 4.327/2014"
    ),
    "SOBREPOSICAO_TERRITORIAL": (
        "Resolução CMN nº 4.327/2014; Constituição Federal arts. 20, 231 e "
        "ADCT art. 68 (terras indígenas e quilombolas); Lei nº 9.985/2000 "
        "(SNUC — unidades de conservação)"
    ),
    "CAR": (
        "Lei nº 12.651/2012, art. 29 — CAR obrigatório para imóveis rurais"
    ),
    "GEODESICAS": (
        "Lei nº 10.267/2001 (georreferenciamento de imóveis rurais); "
        "BASA — Declaração de Coordenadas Geodésicas / Planilha "
        "AmazôniaRural"
    ),
    "LICENCA_AMBIENTAL": (
        "Lei nº 6.938/1981 (Política Nacional do Meio Ambiente); "
        "Resolução CONAMA nº 237/1997 (licenciamento ambiental)"
    ),
    "APP_RL": (
        "Lei nº 12.651/2012 — Áreas de Preservação Permanente e Reserva "
        "Legal"
    ),
    "OUTORGA_AGUA": (
        "Lei nº 9.433/1997, arts. 11-16 — outorga de direito de uso de "
        "recursos hídricos"
    ),
    "CTF_IBAMA": (
        "Lei nº 6.938/1981; Cadastro Técnico Federal do IBAMA para "
        "atividades potencialmente poluidoras"
    ),
    "DISPENSA_DOCUMENTAL": (
        "Resolução CONAMA nº 237/1997 (dispensa de licenciamento para "
        "atividades de baixo impacto); modelos BASA — Orientações de "
        "Fomento"
    ),
}

# ---------------------------------------------------------------------------
# Mapa atividade→licenciamento (conservador)
# ---------------------------------------------------------------------------

# Divisões CNAE de baixo impacto típico → possível dispensa de licenciamento.
# Tudo fora desta lista (inclusive divisões desconhecidas) → exige_provavel.
_DIVISOES_POSSIVEL_DISPENSA = frozenset({
    45, 46, 47,                      # comércio e reparação de veículos
    55, 56,                          # alojamento e alimentação
    58, 59, 60, 61, 62, 63,          # edição, audiovisual, TI, comunicação
    64, 65, 66,                      # serviços financeiros e seguros
    68,                              # atividades imobiliárias
    69, 70, 71, 72, 73, 74, 75,      # serviços profissionais e técnicos
    77, 78, 79, 80, 81, 82,          # serviços administrativos
    85,                              # educação
    90, 91, 92, 93,                  # artes, cultura, esporte, recreação
    94, 95, 96, 97,                  # outros serviços
})

# Palavras-chave (sem acento, minúsculas) que denunciam atividade que
# provavelmente exige licenciamento — valem para cnae/produto/setor e
# prevalecem sobre qualquer indício de baixo impacto (conservador).
_KEYWORDS_EXIGE = (
    "abate", "abatedouro", "frigor", "laticinio", "laticinios", "leite",
    "beneficiamento", "agroind", "industri", "fabrica", "usina", "curtume",
    "moagem", "racao", "processamento", "charque", "embutid", "defumad",
    "salsich", "agropecu", "minerac", "minerio", "ceramica", "fertilizant",
    "combustivel", "posto de", "destilad", "fumac", "concentra",
)

# Palavras-chave de baixo impacto — só valem quando nenhuma de _KEYWORDS_EXIGE
# casou (a ordem dos testes garante o conservadorismo).
_KEYWORDS_BAIXO_IMPACTO = (
    "comercio", "varejo", "atacado", "revenda", "loja", "servico",
    "escritorio", "consultoria", "software", "tecnologia", "educacao",
    "turismo", "evento",
)


# ---------------------------------------------------------------------------
# Helpers defensivos (payload malformado → ausente; estilo credit_review)
# ---------------------------------------------------------------------------

def _as_dict(v: Any) -> Dict[str, Any]:
    return v if isinstance(v, dict) else {}


def _as_list(v: Any) -> List[Any]:
    return list(v) if isinstance(v, (list, tuple)) else []


def _str(v: Any) -> str:
    return str(v) if v is not None else ""


def _norm(s: Any) -> str:
    """Minúsculas sem acentos — para casar keywords em texto livre."""
    s = _str(s).lower()
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", s)
        if not unicodedata.combining(ch)
    )


def _bool(v: Any) -> Optional[bool]:
    """Interpreta autodeclarações: bool, 0/1 ou strings comuns; senão None."""
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v in (0, 1):
        return bool(v)
    if isinstance(v, str):
        t = v.strip().lower()
        if t in ("true", "sim", "s", "yes", "1"):
            return True
        if t in ("false", "nao", "não", "n", "no", "0"):
            return False
    return None


def _criterio(
    codigo: str,
    titulo: str,
    classe: str,
    status: str,
    detalhe: str,
) -> Dict[str, Any]:
    return {
        "codigo": codigo,
        "titulo": titulo,
        "classe": classe,
        "status": status,
        "detalhe": detalhe,
        "onde_verificar": _ONDE_VERIFICAR[codigo],
        "fonte_legal": _FONTES_LEGAIS[codigo],
    }


# ---------------------------------------------------------------------------
# Derivações
# ---------------------------------------------------------------------------

def _tipo_imovel(decl: Dict[str, Any]) -> str:
    t = _norm(decl.get("tipo_imovel")).strip()
    if t == "rural":
        return "rural"
    if t == "urbano":
        return "urbano"
    return "nao_declarado"


def _divisao_cnae(cnae: Any) -> Optional[int]:
    """Primeiros 2 dígitos do código CNAE (divisão) ancorados no início.

    Suporta "47.11-0", "4711", "47.11-3/01" e prefixos de 2 dígitos; texto
    sem código CNAE no início retorna None.
    """
    m = re.match(r"^\s*(\d{2})", _str(cnae))
    return int(m.group(1)) if m else None


def _texto_atividade(payload: Dict[str, Any]) -> str:
    return _norm(
        " ".join(
            _str(payload.get(k))
            for k in ("cnae_principal", "produto_principal", "setor")
        )
    )


def _classificar_atividade(payload: Dict[str, Any]) -> str:
    """exige_provavel | possivel_dispensa — default conservador exige_provavel.

    1) divisão CNAE (2 dígitos) quando identificável — mas keywords de
       exigência em cnae/produto/setor sempre prevalecem (uma agroindústria
       não vira "dispensa" por causa do CNAE do estabelecimento);
    2) keywords em cnae_principal/produto_principal/setor — exige prevalece;
    3) qualquer dúvida → exige_provavel.
    """
    divisao = _divisao_cnae(payload.get("cnae_principal"))
    if divisao is not None:
        if divisao not in _DIVISOES_POSSIVEL_DISPENSA:
            return EXIGE_PROVAVEL
        # Divisão de baixo impacto: ainda assim, evidência de atividade
        # industrial no texto vence o enquadramento (conservador).
        texto = _texto_atividade(payload)
        if any(k in texto for k in _KEYWORDS_EXIGE):
            return EXIGE_PROVAVEL
        return POSSIVEL_DISPENSA
    texto = _texto_atividade(payload)
    if any(k in texto for k in _KEYWORDS_EXIGE):
        return EXIGE_PROVAVEL
    if any(k in texto for k in _KEYWORDS_BAIXO_IMPACTO):
        return POSSIVEL_DISPENSA
    return EXIGE_PROVAVEL


def _status_rural_gated(tipo_imovel: str) -> Optional[str]:
    """Retorna status gating para critérios de imóvel rural, ou None para
    continuar a avaliação (imóvel rural confirmado)."""
    if tipo_imovel == "urbano":
        return STATUS_NAO_SE_APLICA
    if tipo_imovel == "nao_declarado":
        return STATUS_PENDENTE
    return None


_DET_TIPO_IMOVEL_PENDENTE = (
    "Tipo do imóvel não declarado — se o empreendimento estiver em imóvel "
    "rural, este critério se aplica; declarar tipo_imovel no bloco "
    "socioambiental."
)


_DOCUMENTOS_POR_CRITERIO: Dict[str, Dict[str, str]] = {
    "CAR": {
        "doc_id": "licenciamento:car_sicar",
        "documento": "CAR — Cadastro Ambiental Rural (Recibo SICAR ativo)",
        "criterio": "CAR",
    },
    "GEODESICAS": {
        "doc_id": "licenciamento:coordenadas_geodesicas",
        "documento": "Declaração de Coordenadas Geodésicas / Planilha AmazôniaRural (modelo BASA)",
        "criterio": "GEODESICAS",
    },
    "LICENCA_AMBIENTAL": {
        "doc_id": "licenciamento:licenca_ambiental",
        "documento": "Licença Ambiental (LP/LI/LO) ou certidão do órgão ambiental competente",
        "criterio": "LICENCA_AMBIENTAL",
    },
    "OUTORGA_AGUA": {
        "doc_id": "licenciamento:outorga_agua",
        "documento": "Outorga de direito de uso de recursos hídricos (ANA / Naturatins)",
        "criterio": "OUTORGA_AGUA",
    },
    "CTF_IBAMA": {
        "doc_id": "licenciamento:ctf_ibama",
        "documento": "Certidão de regularidade no Cadastro Técnico Federal (CTF/IBAMA)",
        "criterio": "CTF_IBAMA",
    },
    "DISPENSA_DOCUMENTAL": {
        "doc_id": "licenciamento:dispensa_licenciamento",
        "documento": "Declaração de dispensa de licenciamento ambiental (modelo BASA)",
        "criterio": "DISPENSA_DOCUMENTAL",
    },
}


def _norm_doc_key(nome: Any) -> str:
    """Chave canônica para deduplicação de documentos (sem acento/caixa/travessões)."""
    t = _norm(nome)
    t = re.sub(r"[—–\-_/]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def deduplicar_documentos(docs: Any) -> List[Dict[str, Any]]:
    """Deduplica lista de documentos socioambientais preservando a ordem.

    Aceita dicts (``doc_id`` / ``documento`` / ``doc`` / ``titulo``) ou
    strings simples. A deduplicação ocorre por ``doc_id`` normalizado (quando
    presente) e pelo nome normalizado (sem acento, caixa ou travessões).
    """
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    out: List[Dict[str, Any]] = []
    for item in _as_list(docs):
        if isinstance(item, str):
            nome = item.strip()
            if not nome:
                continue
            entry: Dict[str, Any] = {"documento": nome}
            doc_id = ""
        elif isinstance(item, dict):
            doc_id = str(item.get("doc_id") or "").strip()
            nome = str(
                item.get("documento")
                or item.get("doc")
                or item.get("titulo")
                or doc_id
            ).strip()
            if not nome and not doc_id:
                continue
            entry = dict(item)
            if nome and "documento" not in entry:
                entry["documento"] = nome
        else:
            continue

        id_key = doc_id.lower() if doc_id else ""
        name_key = _norm_doc_key(nome)
        if (id_key and id_key in seen_ids) or (name_key and name_key in seen_names):
            continue
        if id_key:
            seen_ids.add(id_key)
        if name_key:
            seen_names.add(name_key)
        out.append(entry)
    return out


# ---------------------------------------------------------------------------
# Validadores GAP-07: BASA Ambiental 2026, SIRGAS2000 (NP 440) e ASG (NP 415)
# ---------------------------------------------------------------------------

def _parse_date(val: Any) -> Optional[date]:
    """Interpreta datas ISO (YYYY-MM-DD) ou BR (DD/MM/YYYY) sem I/O."""
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s[:10], fmt).date()
        except ValueError:
            continue
    return None


def _float_or_none(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return f if f == f else None
    if isinstance(val, str):
        t = val.strip().replace(" ", "")
        if not t:
            return None
        if "," in t and "." in t:
            t = t.replace(".", "").replace(",", ".")
        elif "," in t:
            t = t.replace(",", ".")
        try:
            f = float(t)
            return f if f == f else None
        except ValueError:
            return None
    return None


def resolver_dispensa_car(valor: Any) -> Optional[str]:
    """Mapeia entrada livre/código para uma das 3 dispensas oficiais de CAR."""
    t = _norm(valor).strip()
    if not t:
        return None
    for cod in DISPENSAS_CAR_OFICIAIS:
        if t == cod.lower():
            return cod
    if "pescador" in t or "pesca" in t:
        return "PESCADOR_ARTESANAL"
    if "extrativ" in t:
        return "EXTRATIVISTA_SEM_PROPRIEDADE"
    if "indig" in t or "funai" in t or "terra indigena" in t:
        return "INDIGENA_TERRA_INDIGENA"
    return None


def resolver_car_coletivo(valor: Any) -> Optional[str]:
    """Mapeia entrada livre/código para uma das 3 hipóteses de CAR coletivo."""
    t = _norm(valor).strip()
    if not t:
        return None
    for cod in CAR_COLETIVOS_OFICIAIS:
        if t == cod.lower():
            return cod
    if "quilomb" in t:
        return "QUILOMBOLA_TERRITORIO_COLETIVO"
    if "assent" in t or "reforma agraria" in t:
        return "ASSENTAMENTO_REFORMA_AGRARIA"
    if "uc" in t or "unidade de conserv" in t or "uso sustentavel" in t:
        return "UC_USO_SUSTENTAVEL"
    return None


def validar_protocolo_basa_ambiental(
    protocolo: Any,
    *,
    decl: Optional[Dict[str, Any]] = None,
    data_referencia: Any = None,
) -> Dict[str, Any]:
    """Valida protocolo do portal BASA Ambiental (validade 90d + Agrotools)."""
    p = _as_dict(protocolo)
    d = _as_dict(decl)
    numero = str(
        p.get("numero")
        or p.get("numero_protocolo")
        or d.get("protocolo_basa_numero")
        or ""
    ).strip()
    dt_raw = (
        p.get("data_emissao")
        or p.get("data")
        or d.get("protocolo_basa_data_emissao")
    )
    dt_emissao = _parse_date(dt_raw)
    dt_ref = _parse_date(data_referencia) or date.today()
    status_raw = str(
        p.get("status") or d.get("protocolo_basa_status") or ""
    ).strip()
    status_norm = _norm(status_raw).upper()

    fotos_sync = _bool(
        p.get("fotos_agrotools_sync")
        if "fotos_agrotools_sync" in p
        else d.get("fotos_agrotools_sync")
    )
    pronaf = _bool(
        p.get("pronaf") if "pronaf" in p else d.get("pronaf")
    )

    informado = bool(numero or dt_raw or status_raw or fotos_sync is not None)
    dias_decorridos: Optional[int] = None
    dias_restantes: Optional[int] = None
    vencido = False
    valido_90d: Optional[bool] = None
    alerta_vencimento_proximo = False
    alertas: List[str] = []
    bloqueios: List[str] = []

    if dt_raw is not None and dt_emissao is None:
        alertas.append(
            f"Data de emissão do protocolo BASA Ambiental inválida ('{dt_raw}'); "
            "utilize YYYY-MM-DD ou DD/MM/YYYY."
        )
    elif dt_emissao is not None:
        dias_decorridos = (dt_ref - dt_emissao).days
        dias_restantes = VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS - dias_decorridos
        if dias_decorridos < 0:
            alertas.append(
                f"Data de emissão do protocolo ({dt_emissao.isoformat()}) está no futuro "
                f"em relação à referência ({dt_ref.isoformat()})."
            )
            valido_90d = True
        elif dias_decorridos > VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS:
            vencido = True
            valido_90d = False
            bloqueios.append(
                f"Análise BASA Ambiental vencida há {dias_decorridos - VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS} "
                f"dia(s) ({dias_decorridos}d desde {dt_emissao.isoformat()}; validade oficial = 90 dias no SICAR). "
                "É obrigatório refazer o protocolo em https://ambiental.bancoamazonia.com.br/."
            )
        else:
            valido_90d = True
            if dias_restantes <= AVISO_VENCIMENTO_PROTOCOLO_DIAS:
                alerta_vencimento_proximo = True
                alertas.append(
                    f"Protocolo BASA Ambiental vence em {dias_restantes} dia(s) "
                    f"(emitido em {dt_emissao.isoformat()}; validade de 90 dias)."
                )

    if status_norm in ("INDEFERIDO", "REJEITADO", "BLOQUEADO", "RESTRITIVO"):
        bloqueios.append(
            f"Status do protocolo BASA Ambiental é '{status_raw}' — regularizar/contestar antes do protocolo."
        )
    elif status_norm in ("PENDENTE_CONTESTACAO", "EM_ANALISE", "PENDENTE"):
        alertas.append(
            f"Protocolo BASA Ambiental com status '{status_raw}' — acompanhar deferimento antes do envio."
        )

    if pronaf is True and fotos_sync is False:
        bloqueios.append(
            "Coleta de fotos georreferenciadas via aplicativo Agrotools não sincronizada "
            "(obrigatória no PRONAF antes do envio da proposta no BASA Ambiental)."
        )
    elif fotos_sync is False:
        alertas.append(
            "Coleta de fotos georreferenciadas (Agrotools) pendente de sincronização/finalização."
        )

    return {
        "informado": informado,
        "portal_url": PORTAL_BASA_AMBIENTAL_URL,
        "obrigatorio_desde": PORTAL_BASA_AMBIENTAL_OBRIGATORIO_DESDE,
        "numero": numero or None,
        "data_emissao": dt_emissao.isoformat() if dt_emissao else (str(dt_raw) if dt_raw else None),
        "data_referencia": dt_ref.isoformat() if dt_emissao is not None else None,
        "validade_max_dias": VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS,
        "dias_decorridos": dias_decorridos,
        "dias_restantes": dias_restantes,
        "valido_90d": valido_90d,
        "vencido": vencido,
        "alerta_vencimento_proximo": alerta_vencimento_proximo,
        "status": status_raw or None,
        "fotos_agrotools_sync": fotos_sync,
        "dispensa_impressao_papel": True,
        "bloqueios": bloqueios,
        "alertas": alertas,
    }


def validar_vegetacao_densa(
    decl: Any,
    *,
    protocolo: Any = None,
    glebas: Any = None,
) -> Dict[str, Any]:
    """Verifica a trava Desmatamento Zero (vegetação densa > 0,5 ha)."""
    d = _as_dict(decl)
    p = _as_dict(protocolo)
    gl_list = [_as_dict(g) for g in _as_list(glebas)]

    flag_decl = _bool(
        p.get("vegetacao_densa_acima_05ha")
        if "vegetacao_densa_acima_05ha" in p
        else d.get("vegetacao_densa_acima_05ha")
    )
    ha_decl = _float_or_none(
        p.get("vegetacao_densa_ha")
        if "vegetacao_densa_ha" in p
        else d.get("vegetacao_densa_ha")
    )
    contestacao = _bool(
        p.get("contestacao_vegetacao_densa")
        if "contestacao_vegetacao_densa" in p
        else d.get("contestacao_vegetacao_densa")
    )
    glebas_afetadas: List[Dict[str, Any]] = []
    max_ha = ha_decl or 0.0
    for idx, g in enumerate(gl_list, start=1):
        g_ha = _float_or_none(g.get("vegetacao_densa_ha"))
        g_flag = _bool(g.get("vegetacao_densa_acima_05ha"))
        if (g_ha is not None and g_ha > LIMITE_VEGETACAO_DENSA_HA) or g_flag is True:
            glebas_afetadas.append({
                "gleba": g.get("nome") or f"Gleba {idx:02d}",
                "vegetacao_densa_ha": g_ha,
            })
        if g_ha is not None and g_ha > max_ha:
            max_ha = g_ha

    acima_limite = bool(
        flag_decl is True
        or (ha_decl is not None and ha_decl > LIMITE_VEGETACAO_DENSA_HA)
        or glebas_afetadas
    )
    informado = bool(
        flag_decl is not None
        or ha_decl is not None
        or any("vegetacao_densa_ha" in g or "vegetacao_densa_acima_05ha" in g for g in gl_list)
    )

    bloqueios: List[str] = []
    alertas: List[str] = []
    if acima_limite:
        ha_txt = f" ({max_ha:.2f} ha apurados)" if max_ha > LIMITE_VEGETACAO_DENSA_HA else ""
        if contestacao is True:
            alertas.append(
                f"Vegetação densa > 0,5 ha detectada{ha_txt}, porém há contestação "
                "documental protocolada (anexar PDF ≤ 3 MB no BASA Ambiental)."
            )
        else:
            bloqueios.append(
                f"Vegetação densa acima de 0,5 ha detectada{ha_txt} — o BASA não financia "
                "abertura de novas áreas (Desmatamento Zero); inativar/redesenhar a gleba "
                "ou protocolar contestação formal no portal BASA Ambiental."
            )

    return {
        "informado": informado,
        "limite_ha": LIMITE_VEGETACAO_DENSA_HA,
        "vegetacao_densa_ha": ha_decl if ha_decl is not None else (max_ha if glebas_afetadas else None),
        "acima_limite_05ha": acima_limite,
        "contestacao_protocolada": contestacao,
        "glebas_afetadas": glebas_afetadas,
        "bloqueado": bool(bloqueios),
        "bloqueios": bloqueios,
        "alertas": alertas,
    }


def validar_anexos_basa_ambiental(anexos: Any) -> Dict[str, Any]:
    """Valida arquivos anexos do portal BASA Ambiental (somente PDF <= 3 MB)."""
    itens_raw = _as_list(anexos)
    itens_validados: List[Dict[str, Any]] = []
    rejeitados: List[Dict[str, Any]] = []
    alertas: List[str] = []

    for idx, raw in enumerate(itens_raw, start=1):
        if isinstance(raw, str):
            nome = raw.strip()
            tam_bytes = None
            mime = ""
        elif isinstance(raw, dict):
            nome = str(raw.get("nome") or raw.get("filename") or raw.get("arquivo") or f"anexo_{idx}.pdf").strip()
            tam_bytes = raw.get("tamanho_bytes")
            if tam_bytes is None and raw.get("size_bytes") is not None:
                tam_bytes = raw.get("size_bytes")
            if tam_bytes is None and raw.get("tamanho_mb") is not None:
                mb_val = _float_or_none(raw.get("tamanho_mb"))
                if mb_val is not None:
                    tam_bytes = int(round(mb_val * 1024 * 1024))
            mime = str(raw.get("mime_type") or raw.get("content_type") or "").strip().lower()
        else:
            continue

        motivos: List[str] = []
        ext_ok = nome.lower().endswith(".pdf") or mime == "application/pdf"
        if not ext_ok:
            motivos.append("Formato inválido — BASA Ambiental aceita exclusivamente arquivos .pdf")

        tam_int: Optional[int] = None
        if tam_bytes is not None:
            try:
                tam_int = int(tam_bytes)
            except (TypeError, ValueError):
                tam_int = None
        if tam_int is not None and tam_int > LIMITE_UPLOAD_PDF_BYTES:
            mb = tam_int / (1024 * 1024)
            motivos.append(
                f"Arquivo excede o limite de 3 MB ({mb:.2f} MB / {tam_int} bytes) — comprimir antes do upload"
            )

        conforme = len(motivos) == 0
        rec = {
            "nome": nome,
            "tamanho_bytes": tam_int,
            "tamanho_mb": round(tam_int / (1024 * 1024), 3) if tam_int is not None else None,
            "extensao_pdf_ok": ext_ok,
            "tamanho_ate_3mb_ok": (tam_int <= LIMITE_UPLOAD_PDF_BYTES) if tam_int is not None else None,
            "conforme": conforme,
            "motivos_rejeicao": motivos,
        }
        itens_validados.append(rec)
        if not conforme:
            rejeitados.append(rec)
            alertas.append(f"Anexo '{nome}': {'; '.join(motivos)}")

    return {
        "limite_mb": LIMITE_UPLOAD_PDF_MB,
        "limite_bytes": LIMITE_UPLOAD_PDF_BYTES,
        "total_anexos": len(itens_validados),
        "todos_conformes": len(rejeitados) == 0,
        "rejeitados_qtd": len(rejeitados),
        "itens": itens_validados,
        "rejeitados": rejeitados,
        "alertas": alertas,
    }


def validar_lgpd_4_assinaturas(
    decl: Any,
    *,
    protocolo: Any = None,
) -> Dict[str, Any]:
    """Verifica a Declaração LGPD (LC 105/2001 + Lei 13.709/2018) com 4 assinaturas."""
    d = _as_dict(decl)
    p = _as_dict(protocolo)

    flag_4 = _bool(
        p.get("lgpd_4_assinaturas_ok")
        if "lgpd_4_assinaturas_ok" in p
        else d.get("lgpd_4_assinaturas_ok")
    )
    assinaturas_raw = p.get("lgpd_assinaturas") if "lgpd_assinaturas" in p else d.get("lgpd_assinaturas")
    termo_uso = _bool(
        p.get("termo_uso_atualizado")
        if "termo_uso_atualizado" in p
        else d.get("termo_uso_atualizado")
    )

    mapa_assinaturas: Dict[str, Optional[bool]] = {k: None for k, _ in ASSINATURAS_LGPD_OBRIGATORIAS}
    if isinstance(assinaturas_raw, dict):
        for k, _ in ASSINATURAS_LGPD_OBRIGATORIAS:
            if k in assinaturas_raw:
                mapa_assinaturas[k] = _bool(assinaturas_raw.get(k))
    elif isinstance(assinaturas_raw, (list, tuple)):
        norm_set = {_norm(x).strip() for x in assinaturas_raw}
        for k, _ in ASSINATURAS_LGPD_OBRIGATORIAS:
            if k in norm_set or k.replace("_", " ") in norm_set:
                mapa_assinaturas[k] = True
            else:
                mapa_assinaturas[k] = False

    if flag_4 is True and all(v is None for v in mapa_assinaturas.values()):
        mapa_assinaturas = {k: True for k, _ in ASSINATURAS_LGPD_OBRIGATORIAS}
    elif flag_4 is False and all(v is None for v in mapa_assinaturas.values()):
        mapa_assinaturas = {k: False for k, _ in ASSINATURAS_LGPD_OBRIGATORIAS}

    informado = flag_4 is not None or assinaturas_raw is not None or termo_uso is not None
    assinantes_ok = [k for k, v in mapa_assinaturas.items() if v is True]
    faltantes = [
        label for k, label in ASSINATURAS_LGPD_OBRIGATORIAS
        if mapa_assinaturas.get(k) is not True
    ]
    todas_assinadas = (
        flag_4 is True and len(faltantes) == 0
    ) or (
        len(assinantes_ok) == len(ASSINATURAS_LGPD_OBRIGATORIAS) and flag_4 is not False
    )

    alertas: List[str] = []
    if informado and not todas_assinadas:
        alertas.append(
            "Declaração LGPD BASA Ambiental incompleta — faltam assinatura(s) de: "
            + ", ".join(faltantes)
            + " (LC nº 105/2001 e Lei nº 13.709/2018)."
        )
    if termo_uso is False:
        alertas.append("Termo de Uso do portal BASA Ambiental pendente de atualização/aceite.")

    return {
        "informado": informado,
        "papeis_obrigatorios": [
            {"papel": k, "label": label, "assinado": mapa_assinaturas.get(k)}
            for k, label in ASSINATURAS_LGPD_OBRIGATORIAS
        ],
        "assinantes_ok_qtd": len(assinantes_ok),
        "total_obrigatorio": len(ASSINATURAS_LGPD_OBRIGATORIAS),
        "faltantes": faltantes,
        "todas_4_assinadas": todas_assinadas if informado else None,
        "termo_uso_atualizado": termo_uso,
        "alertas": alertas,
    }


def validar_coproprietarios_car(
    decl: Any,
    *,
    imoveis: Any = None,
) -> Dict[str, Any]:
    """Verifica se todos os coproprietários do Recibo do CAR foram incluídos."""
    d = _as_dict(decl)
    im_list = [_as_dict(im) for im in _as_list(imoveis)]
    coprops: List[Dict[str, Any]] = []

    def _collect(raw_list: Any, origem: str) -> None:
        for idx, item in enumerate(_as_list(raw_list), start=1):
            if isinstance(item, str):
                nome = item.strip()
                if nome:
                    coprops.append({
                        "nome": nome,
                        "cpf_cnpj": None,
                        "cadastrado_basa_ambiental": None,
                        "assinou_lgpd": None,
                        "origem": origem,
                    })
            elif isinstance(item, dict):
                nome = str(item.get("nome") or item.get("razao_social") or "").strip()
                cpf = str(item.get("cpf_cnpj") or item.get("cpf") or "").strip() or None
                if nome or cpf:
                    coprops.append({
                        "nome": nome or f"Coproprietário {idx}",
                        "cpf_cnpj": cpf,
                        "cadastrado_basa_ambiental": _bool(item.get("cadastrado_basa_ambiental")),
                        "assinou_lgpd": _bool(item.get("assinou_lgpd")),
                        "origem": origem,
                    })

    _collect(d.get("coproprietarios_car"), "socioambiental")
    for idx, im in enumerate(im_list, start=1):
        _collect(im.get("coproprietarios_car"), im.get("numero_car") or f"imovel_{idx}")

    todos_incluidos = _bool(d.get("todos_coproprietarios_car_incluidos"))
    nao_cadastrados = [c for c in coprops if c.get("cadastrado_basa_ambiental") is False]
    sem_lgpd = [c for c in coprops if c.get("assinou_lgpd") is False]
    sem_doc = [c for c in coprops if not c.get("cpf_cnpj")]

    informado = bool(coprops) or todos_incluidos is not None
    alertas: List[str] = []
    bloqueios: List[str] = []

    if todos_incluidos is False:
        bloqueios.append(
            "Nem todos os proprietários listados no Recibo do CAR foram incluídos na "
            "plataforma BASA Ambiental (cônjuges/condôminos ausentes travam a análise)."
        )
    if nao_cadastrados:
        nomes = ", ".join(c["nome"] for c in nao_cadastrados)
        bloqueios.append(
            f"Coproprietário(s) do CAR não cadastrado(s) no BASA Ambiental: {nomes}."
        )
    if sem_lgpd:
        nomes = ", ".join(c["nome"] for c in sem_lgpd)
        bloqueios.append(
            f"Coproprietário(s) do CAR sem assinatura na Declaração LGPD: {nomes}."
        )
    if sem_doc and coprops:
        alertas.append(
            f"{len(sem_doc)} coproprietário(s) do CAR sem CPF/CNPJ informado para cadastro no BASA Ambiental."
        )

    return {
        "informado": informado,
        "qtd_coproprietarios": len(coprops),
        "coproprietarios": coprops,
        "todos_incluidos": todos_incluidos if todos_incluidos is not None else (not nao_cadastrados if coprops else None),
        "conforme": (len(bloqueios) == 0) if informado else None,
        "bloqueios": bloqueios,
        "alertas": alertas,
    }


_GMS_RE = re.compile(r"[°º′'″\"]|\b\d{1,3}\s*[NSLOEWnsloew]\b")


def _contar_casas_decimais(valor: Any) -> Tuple[Optional[float], int, bool]:
    """Retorna (float_val, num_casas_decimais, is_gms)."""
    if isinstance(valor, bool) or valor is None:
        return None, 0, False
    if isinstance(valor, str):
        s = valor.strip()
        if not s:
            return None, 0, False
        if _GMS_RE.search(s):
            return None, 0, True
        s_norm = s.replace(" ", "").replace(",", ".")
        try:
            dec = Decimal(s_norm)
        except InvalidOperation:
            return None, 0, False
        if not dec.is_finite():
            return None, 0, False
        exp = dec.as_tuple().exponent
        casas = max(0, -exp) if isinstance(exp, int) else 0
        return float(dec), casas, False
    if isinstance(valor, (int, float)):
        try:
            dec = Decimal(str(valor))
        except InvalidOperation:
            return None, 0, False
        if not dec.is_finite():
            return None, 0, False
        exp = dec.as_tuple().exponent
        casas = max(0, -exp) if isinstance(exp, int) else 0
        return float(dec), casas, False
    return None, 0, False


def validar_coordenadas_sirgas2000(
    dados: Any,
    *,
    area_imovel_ha: Optional[float] = None,
    exigir_shapefile: bool = True,
) -> Dict[str, Any]:
    """Validador técnico de Geodésia SIRGAS2000 (NP 440 — Anexo 7 / MCR 2-1-2).

    Aceita lista de glebas (``[{"nome": ..., "vertices_sirgas2000": [...], ...}]``),
    dict de uma gleba/coordenadas, ou dict contendo ``glebas`` / ``vertices_sirgas2000``.
    Regras duras:
    - Datum = SIRGAS2000 (rejeita WGS84/SAD69/outros);
    - Grau Decimal com >= 6 casas decimais (rejeita GMS e < 6 casas);
    - Altitude Ortométrica (Geoide) obrigatória;
    - Arquivo vetorial Shapefile (.shp) obrigatório quando ``exigir_shapefile=True``.
    """
    glebas_in: List[Dict[str, Any]] = []
    if isinstance(dados, (list, tuple)):
        glebas_in = [_as_dict(g) for g in dados if isinstance(g, dict)]
    elif isinstance(dados, dict):
        if isinstance(dados.get("glebas"), (list, tuple)):
            glebas_in = [_as_dict(g) for g in dados["glebas"] if isinstance(g, dict)]
        else:
            glebas_in = [dados]

    erros: List[str] = []
    alertas: List[str] = []
    glebas_validadas: List[Dict[str, Any]] = []
    area_total_glebas_ha = 0.0
    total_vertices = 0

    if not glebas_in:
        return {
            "informado": False,
            "valido": False,
            "datum_exigido": DATUM_OFICIAL_SIRGAS2000,
            "min_casas_decimais": MIN_CASAS_DECIMAIS_SIRGAS2000,
            "total_glebas": 0,
            "total_vertices": 0,
            "area_total_glebas_ha": 0.0,
            "glebas": [],
            "erros": ["Nenhuma gleba ou coordenada SIRGAS2000 informada."],
            "alertas": [],
        }

    for g_idx, g in enumerate(glebas_in, start=1):
        nome_g = str(g.get("nome") or f"Gleba {g_idx:02d}").strip()
        erros_g: List[str] = []
        alertas_g: List[str] = []

        datum_raw = str(g.get("datum") or g.get("sistema_referencia") or "").strip()
        datum_norm = re.sub(r"[\s_-]+", "", _norm(datum_raw)).upper()
        if datum_raw and datum_norm != "SIRGAS2000":
            erros_g.append(
                f"{nome_g}: Datum '{datum_raw}' inválido — NP 440 exige obrigatoriamente SIRGAS2000."
            )
        elif not datum_raw:
            alertas_g.append(
                f"{nome_g}: Datum não declarado explicitamente — confirmar referência em SIRGAS2000."
            )

        area_ha = _float_or_none(g.get("area_ha") if "area_ha" in g else g.get("area_gleba"))
        if area_ha is not None:
            if area_ha <= 0:
                erros_g.append(f"{nome_g}: Área da gleba deve ser > 0 ha.")
            else:
                area_total_glebas_ha += area_ha

        area_nc = _float_or_none(
            g.get("area_nao_cultivada_ha")
            if "area_nao_cultivada_ha" in g
            else g.get("areaNaoCultivadaGleba")
        )
        if area_nc is not None and area_nc < 0:
            erros_g.append(f"{nome_g}: Área interna não cultivada não pode ser negativa.")
        elif area_nc is not None and area_ha is not None and area_nc > area_ha:
            erros_g.append(
                f"{nome_g}: Área interna não cultivada ({area_nc:.2f} ha) excede a área da gleba ({area_ha:.2f} ha)."
            )

        # Shapefile (.shp + .shx/.dbf/.prj)
        shp_url = str(g.get("shapefile_url") or g.get("arquivo_shp") or "").strip()
        shp_arquivos = [str(a).strip().lower() for a in _as_list(g.get("shapefile_arquivos")) if str(a).strip()]
        tem_shp = bool(
            (shp_url and ".shp" in shp_url.lower())
            or any(a.endswith(".shp") for a in shp_arquivos)
            or _bool(g.get("possui_shapefile")) is True
        )
        if exigir_shapefile and not tem_shp:
            erros_g.append(
                f"{nome_g}: Arquivo vetorial Shapefile (.shp) obrigatório pela NP 440 não informado."
            )
        elif tem_shp and shp_arquivos:
            falt_comp = [ext for ext in (".shx", ".dbf", ".prj") if not any(a.endswith(ext) for a in shp_arquivos)]
            if falt_comp:
                alertas_g.append(
                    f"{nome_g}: Shapefile deve acompanhar {', '.join(falt_comp)} além do .shp."
                )

        # Vértices (lista explícita ou lat/lon diretos no dict da gleba)
        verts_raw = g.get("vertices_sirgas2000") or g.get("vertices") or g.get("coordenadas")
        if isinstance(verts_raw, (list, tuple)):
            verts = [_as_dict(v) for v in verts_raw]
        elif any(k in g for k in ("latitude", "lat", "lat_6d", "longitude", "lon", "lng", "lon_6d")):
            verts = [g]
        else:
            verts = []

        if not verts:
            erros_g.append(f"{nome_g}: Nenhum vértice/coordenada geodésica informado.")

        verts_ok = 0
        for v_idx, v in enumerate(verts, start=1):
            total_vertices += 1
            lat_raw = v.get("lat_6d") if "lat_6d" in v else (v.get("latitude") if "latitude" in v else v.get("lat"))
            lon_raw = v.get("lon_6d") if "lon_6d" in v else (v.get("longitude") if "longitude" in v else (v.get("lon") if "lon" in v else v.get("lng")))
            alt_raw = (
                v.get("altitude_ortometrica")
                if "altitude_ortometrica" in v
                else (v.get("altitude_ortometrica_m") if "altitude_ortometrica_m" in v else v.get("altitude"))
            )
            tipo_alt = _norm(v.get("tipo_altitude")).strip()

            v_ok = True
            lat_val, lat_casas, lat_gms = _contar_casas_decimais(lat_raw)
            lon_val, lon_casas, lon_gms = _contar_casas_decimais(lon_raw)

            if lat_gms or lon_gms:
                v_ok = False
                erros_g.append(
                    f"{nome_g} V{v_idx}: Coordenadas em GMS (graus/minutos/segundos) rejeitadas — "
                    "NP 440 exige Grau Decimal com >= 6 casas decimais."
                )
            else:
                if lat_val is None or not (-90.0 <= lat_val <= 90.0):
                    v_ok = False
                    erros_g.append(f"{nome_g} V{v_idx}: Latitude inválida ou ausente ({lat_raw!r}).")
                elif lat_casas < MIN_CASAS_DECIMAIS_SIRGAS2000:
                    v_ok = False
                    erros_g.append(
                        f"{nome_g} V{v_idx}: Latitude com {lat_casas} casa(s) decimal(is) — "
                        f"mínimo obrigatório = {MIN_CASAS_DECIMAIS_SIRGAS2000} casas."
                    )
                if lon_val is None or not (-180.0 <= lon_val <= 180.0):
                    v_ok = False
                    erros_g.append(f"{nome_g} V{v_idx}: Longitude inválida ou ausente ({lon_raw!r}).")
                elif lon_casas < MIN_CASAS_DECIMAIS_SIRGAS2000:
                    v_ok = False
                    erros_g.append(
                        f"{nome_g} V{v_idx}: Longitude com {lon_casas} casa(s) decimal(is) — "
                        f"mínimo obrigatório = {MIN_CASAS_DECIMAIS_SIRGAS2000} casas."
                    )

            alt_val = _float_or_none(alt_raw)
            if alt_val is None:
                v_ok = False
                erros_g.append(
                    f"{nome_g} V{v_idx}: Altitude ortométrica (Geoide, m) obrigatória ausente."
                )
            elif tipo_alt and tipo_alt not in ("ortometrica", "geoide"):
                v_ok = False
                erros_g.append(
                    f"{nome_g} V{v_idx}: Tipo de altitude '{tipo_alt}' inválido — exigir altitude ortométrica."
                )

            if v_ok:
                verts_ok += 1

        erros.extend(erros_g)
        alertas.extend(alertas_g)
        glebas_validadas.append({
            "nome": nome_g,
            "datum": datum_raw or "nao_declarado",
            "area_ha": area_ha,
            "area_nao_cultivada_ha": area_nc,
            "tem_shapefile": tem_shp,
            "shapefile_url": shp_url or None,
            "vertices_total": len(verts),
            "vertices_validos": verts_ok,
            "valida": len(erros_g) == 0,
            "erros": erros_g,
            "alertas": alertas_g,
        })

    if area_imovel_ha is not None and area_imovel_ha > 0 and area_total_glebas_ha > area_imovel_ha + 1e-6:
        erros.append(
            f"Soma da área das glebas ({area_total_glebas_ha:.2f} ha) excede a área total do imóvel ({area_imovel_ha:.2f} ha)."
        )

    return {
        "informado": True,
        "valido": len(erros) == 0,
        "datum_exigido": DATUM_OFICIAL_SIRGAS2000,
        "min_casas_decimais": MIN_CASAS_DECIMAIS_SIRGAS2000,
        "exige_altitude_ortometrica": True,
        "exige_shapefile": exigir_shapefile,
        "total_glebas": len(glebas_validadas),
        "total_vertices": total_vertices,
        "area_total_glebas_ha": round(area_total_glebas_ha, 4),
        "glebas": glebas_validadas,
        "erros": erros,
        "alertas": alertas,
    }


def avaliar_formulario_asg(
    asg_data: Any,
    *,
    bioma: Optional[str] = None,
    tipo_imovel: str = "nao_declarado",
) -> Dict[str, Any]:
    """Avalia o bloco opt-in dos 7 pilares do Formulário ASG (NP 415 — Apêndice G)."""
    asg = _as_dict(asg_data)
    if not asg:
        return {
            "ativo": False,
            "formulario": "ASG (NP 415 — Apêndice G BASA)",
            "total_pilares": len(PILARES_ASG_NP415),
            "pilares": [],
            "score_aderencia_pct": None,
            "bloqueios": [],
            "alertas": [],
        }

    bioma_norm = _norm(asg.get("bioma") or bioma).strip().replace(" ", "_")
    rl_min_pct = RESERVA_LEGAL_MIN_BIOMA_PCT.get(bioma_norm)
    rl_obs_pct = _float_or_none(asg.get("reserva_legal_pct"))

    pilares_out: List[Dict[str, Any]] = []
    bloqueios: List[str] = []
    alertas: List[str] = []
    total_campos = 0
    total_conformes = 0

    for pilar in PILARES_ASG_NP415:
        bloco = _as_dict(asg.get(pilar["codigo"])) or asg
        campos_res: Dict[str, Optional[bool]] = {}
        conformes_p = 0
        respondidos_p = 0
        pendentes_p: List[str] = []

        for campo in pilar["campos"]:
            val = _bool(bloco.get(campo))
            # Suporte a aliases negativos mais intuitivos (ex.: autuacoes_ambientais_2_anos=True -> sem_autuacoes=False)
            if val is None and campo == "sem_autuacoes_ambientais_2_anos" and "autuacoes_ambientais_2_anos" in bloco:
                aut = _bool(bloco.get("autuacoes_ambientais_2_anos"))
                if aut is not None:
                    val = not aut
            if val is None and campo == "sem_autuacoes_trabalhistas_2_anos" and "autuacoes_trabalhistas_2_anos" in bloco:
                aut = _bool(bloco.get("autuacoes_trabalhistas_2_anos"))
                if aut is not None:
                    val = not aut

            campos_res[campo] = val
            if val is not None:
                respondidos_p += 1
            if val is True:
                conformes_p += 1
            elif val is False:
                pendentes_p.append(campo)

        total_campos += len(pilar["campos"])
        total_conformes += conformes_p
        pct_p = round((conformes_p / len(pilar["campos"])) * 100.0, 1) if pilar["campos"] else 0.0

        # Trava específica do Pilar I para imóvel urbano: não aplica regularidade rural
        nao_se_aplica = pilar["numero"] == 1 and tipo_imovel == "urbano"
        if nao_se_aplica:
            status_p = STATUS_NAO_SE_APLICA
            total_campos -= len(pilar["campos"])
            total_conformes -= conformes_p
        elif pendentes_p:
            status_p = STATUS_ATENCAO
        elif respondidos_p == len(pilar["campos"]) and conformes_p == len(pilar["campos"]):
            status_p = STATUS_OK
        else:
            status_p = STATUS_PENDENTE

        pilares_out.append({
            "numero": pilar["numero"],
            "codigo": pilar["codigo"],
            "titulo": pilar["titulo"],
            "base_legal": pilar["base_legal"],
            "status": status_p,
            "respondidos": respondidos_p,
            "conformes": conformes_p,
            "total_itens": len(pilar["campos"]),
            "aderencia_pct": None if nao_se_aplica else pct_p,
            "nao_conformes": pendentes_p,
            "campos": campos_res,
        })

    # Regras críticas e armadilhas do ASG (conhecimento/03 §4 e §6.6)
    aut_amb_2a = _bool(asg.get("autuacoes_ambientais_2_anos"))
    if aut_amb_2a is None and _bool(asg.get("sem_autuacoes_ambientais_2_anos")) is False:
        aut_amb_2a = True
    aut_amb_reg = _bool(asg.get("autuacoes_ambientais_regularizadas"))
    if aut_amb_2a is True and aut_amb_reg is not True:
        bloqueios.append(
            "ASG Pilar III: Autuações ou processos ambientais nos últimos 2 anos sem "
            "comprovação de regularização/TAC cumprido bloqueiam o enquadramento ASG."
        )

    aut_trab_2a = _bool(asg.get("autuacoes_trabalhistas_2_anos"))
    if aut_trab_2a is None and _bool(asg.get("sem_autuacoes_trabalhistas_2_anos")) is False:
        aut_trab_2a = True
    aut_trab_reg = _bool(asg.get("autuacoes_trabalhistas_regularizadas"))
    if aut_trab_2a is True and aut_trab_reg is not True:
        bloqueios.append(
            "ASG Pilar IV: Autuações trabalhistas nos últimos 2 anos sem comprovação de regularização."
        )

    if _bool(asg.get("combate_trabalho_infantil_escravo")) is False:
        bloqueios.append(
            "ASG Pilar IV: Não conformidade declarada no combate ao trabalho infantil/análogo ao escravo."
        )

    if rl_min_pct is not None and rl_obs_pct is not None and rl_obs_pct < rl_min_pct:
        bloqueios.append(
            f"ASG Pilar I: Reserva Legal informada ({rl_obs_pct:.1f}%) abaixo do mínimo legal "
            f"para o bioma '{bioma_norm}' ({rl_min_pct:.0f}%)."
        )

    if _bool(asg.get("avaliacao_risco_climatico")) is False:
        alertas.append("ASG Pilar II: Avaliação de risco climático pendente (item obrigatório do ASG vs. FISA).")
    if _bool(asg.get("tcfa_ibama_atualizada")) is False:
        alertas.append("ASG Pilar II: TCFA/IBAMA desatualizada — regularizar antes do protocolo.")
    if _bool(asg.get("provisao_passivo_ambiental_balanco")) is False:
        alertas.append("ASG Pilar III: Sem provisão financeira/contábil para passivo ambiental no balanço.")
    if _bool(asg.get("codigo_etica_anticorrupcao")) is False:
        alertas.append("ASG Pilar VII: Código de Ética com cláusula anticorrupção/antissuborno ausente (anexo exigido).")

    score_global = round((total_conformes / total_campos) * 100.0, 1) if total_campos > 0 else 100.0

    return {
        "ativo": True,
        "formulario": "ASG (NP 415 — Apêndice G BASA)",
        "bioma": bioma or asg.get("bioma"),
        "reserva_legal_minima_bioma_pct": rl_min_pct,
        "reserva_legal_informada_pct": rl_obs_pct,
        "total_pilares": len(pilares_out),
        "pilares": pilares_out,
        "score_aderencia_pct": score_global,
        "bloqueios": bloqueios,
        "alertas": alertas,
    }


def _normalizar_imoveis(decl: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Normaliza imóveis rurais (CAR, CIB/NIRF, SNCR/CCIR, papel CREDITO/GARANTIA, arrendamento)."""
    imoveis_raw = _as_list(decl.get("imoveis"))
    out: List[Dict[str, Any]] = []
    alertas: List[str] = []
    for idx, raw in enumerate(imoveis_raw, start=1):
        im = _as_dict(raw)
        if not im:
            continue
        papel = str(im.get("papel_operacao") or "CREDITO").upper()
        arrend_reg = _bool(im.get("arrendamento_registrado_cartorio"))
        arrend_prazo = str(im.get("arrendamento_prazo_fim") or "").strip() or None
        if arrend_prazo and arrend_reg is False:
            alertas.append(
                f"Imóvel {idx} ({im.get('numero_car') or im.get('matricula') or 'sem CAR'}): "
                "arrendamento sem registro em cartório pode invalidar o imóvel como local de aplicação."
            )
        out.append({
            "indice": idx,
            "numero_car": im.get("numero_car"),
            "dispensa_car_tipo": resolver_dispensa_car(im.get("dispensa_car_tipo")),
            "car_coletivo_tipo": resolver_car_coletivo(im.get("car_coletivo_tipo")),
            "numero_cib_nirf": im.get("numero_cib_nirf") or im.get("numero_cib"),
            "numero_sncr_ccir": im.get("numero_sncr_ccir") or im.get("numero_sncr"),
            "matricula": im.get("matricula"),
            "papel_operacao": papel,
            "area_total_ha": _float_or_none(im.get("area_total_ha")),
            "bioma": im.get("bioma"),
            "area_rl_ha": _float_or_none(im.get("area_rl_ha")),
            "area_app_ha": _float_or_none(im.get("area_app_ha")),
            "area_uso_legal_ha": _float_or_none(im.get("area_uso_legal_ha")),
            "arrendamento_prazo_fim": arrend_prazo,
            "arrendamento_registrado_cartorio": arrend_reg,
        })
    return out, alertas


# ---------------------------------------------------------------------------
# API pública
# ---------------------------------------------------------------------------

def build_pre_check_socioambiental(
    payload: Any,
    *,
    data_referencia: Any = None,
) -> Dict[str, Any]:
    """Constrói o pré-check socioambiental (determinístico, pt-BR).

    ``payload``: dict do projeto (mesmo shape do evaluate), com bloco
    opcional ``socioambiental`` de autodeclaração. Qualquer malformação é
    tratada como ausência — degrada honestamente, nunca fabrica ``ok``.
    """
    payload = _as_dict(payload)
    decl = _as_dict(payload.get("socioambiental"))
    tipo = _tipo_imovel(decl)
    atividade = _classificar_atividade(payload)

    imoveis_norm, imoveis_alertas = _normalizar_imoveis(decl)
    proto_basa = validar_protocolo_basa_ambiental(
        decl.get("protocolo_basa_ambiental"),
        decl=decl,
        data_referencia=data_referencia or decl.get("data_referencia"),
    )
    glebas_raw = decl.get("glebas")
    if not glebas_raw and isinstance(decl.get("coordenadas_sirgas2000"), (dict, list)):
        glebas_raw = decl.get("coordenadas_sirgas2000")
    area_imovel_ref = _float_or_none(decl.get("area_total_ha"))
    if area_imovel_ref is None:
        areas_im = [im["area_total_ha"] for im in imoveis_norm if im.get("area_total_ha")]
        if areas_im:
            area_imovel_ref = sum(areas_im)
    exigir_shp = _bool(decl.get("exigir_shapefile"))
    sirgas_res = (
        validar_coordenadas_sirgas2000(
            glebas_raw,
            area_imovel_ha=area_imovel_ref,
            exigir_shapefile=True if exigir_shp is None else exigir_shp,
        )
        if glebas_raw
        else None
    )
    veg_densa = validar_vegetacao_densa(
        decl,
        protocolo=decl.get("protocolo_basa_ambiental"),
        glebas=glebas_raw,
    )
    coprop_res = validar_coproprietarios_car(decl, imoveis=decl.get("imoveis"))
    lgpd_res = validar_lgpd_4_assinaturas(decl, protocolo=decl.get("protocolo_basa_ambiental"))
    anexos_raw = decl.get("anexos_basa_ambiental")
    if anexos_raw is None:
        anexos_raw = decl.get("anexos_pdf")
    anexos_res = validar_anexos_basa_ambiental(anexos_raw)
    bioma_ref = decl.get("bioma") or next((im.get("bioma") for im in imoveis_norm if im.get("bioma")), None)
    asg_res = avaliar_formulario_asg(
        decl.get("formulario_asg"),
        bioma=bioma_ref,
        tipo_imovel=tipo,
    )

    dispensa_car_raw = decl.get("dispensa_car_tipo") or next(
        (_as_dict(im).get("dispensa_car_tipo") for im in _as_list(decl.get("imoveis")) if _as_dict(im).get("dispensa_car_tipo")),
        None,
    )
    dispensa_car = resolver_dispensa_car(dispensa_car_raw)
    car_coletivo_raw = decl.get("car_coletivo_tipo") or next(
        (_as_dict(im).get("car_coletivo_tipo") for im in _as_list(decl.get("imoveis")) if _as_dict(im).get("car_coletivo_tipo")),
        None,
    )
    car_coletivo = resolver_car_coletivo(car_coletivo_raw)

    criterios: List[Dict[str, Any]] = []

    # -- EMBARGOS (restritivo, sempre) ---------------------------------------
    emb = _bool(decl.get("embargos_conhecidos"))
    if emb is True:
        criterios.append(_criterio(
            "EMBARGOS", "Embargos e autos de infração ambiental (IBAMA)",
            CLASSE_RESTRITIVO, STATUS_ATENCAO,
            "Proponente declarou conhecimento de embargo ou auto de "
            "infração ambiental sobre a área/atividade — impeditivo até "
            "regularização e comprovação junto ao órgão.",
        ))
    elif emb is False:
        criterios.append(_criterio(
            "EMBARGOS", "Embargos e autos de infração ambiental (IBAMA)",
            CLASSE_RESTRITIVO, STATUS_OK,
            "Proponente declarou inexistência de embargos ou autos de "
            "infração ambiental sobre a área/atividade — confirmar na "
            "consulta pública do IBAMA antes do protocolo.",
        ))
    else:
        criterios.append(_criterio(
            "EMBARGOS", "Embargos e autos de infração ambiental (IBAMA)",
            CLASSE_RESTRITIVO, STATUS_NAO_VERIFICADO,
            "Sem autodeclaração — verificar áreas embargadas e autos de "
            "infração na consulta pública do IBAMA (o banco consulta pelo "
            "CPF/CNPJ do proponente e pelas coordenadas do imóvel).",
        ))

    # -- TRABALHO_ESCRAVO (restritivo, sempre) -------------------------------
    ls = _bool(decl.get("consta_lista_suja"))
    if ls is True:
        criterios.append(_criterio(
            "TRABALHO_ESCRAVO",
            "Cadastro de Empregadores — 'Lista Suja' do trabalho escravo",
            CLASSE_RESTRITIVO, STATUS_ATENCAO,
            "Proponente declarou constar no Cadastro de Empregadores — "
            "impeditivo até exclusão da lista e comprovação de "
            "regularidade junto à inspeção do trabalho.",
        ))
    elif ls is False:
        criterios.append(_criterio(
            "TRABALHO_ESCRAVO",
            "Cadastro de Empregadores — 'Lista Suja' do trabalho escravo",
            CLASSE_RESTRITIVO, STATUS_OK,
            "Proponente declarou não constar no Cadastro de Empregadores "
            "— confirmar a edição vigente da lista antes do protocolo.",
        ))
    else:
        criterios.append(_criterio(
            "TRABALHO_ESCRAVO",
            "Cadastro de Empregadores — 'Lista Suja' do trabalho escravo",
            CLASSE_RESTRITIVO, STATUS_NAO_VERIFICADO,
            "Sem autodeclaração — verificar o CPF/CNPJ do proponente na "
            "edição vigente da lista (o banco consulta na análise).",
        ))

    # -- SOBREPOSICAO_TERRITORIAL (restritivo, rural) ------------------------
    gate = _status_rural_gated(tipo)
    if gate == STATUS_NAO_SE_APLICA:
        criterios.append(_criterio(
            "SOBREPOSICAO_TERRITORIAL",
            "Sobreposição a terra indígena, quilombola ou UC",
            CLASSE_RESTRITIVO, STATUS_NAO_SE_APLICA,
            "Imóvel urbano — critério aplicável a imóveis rurais.",
        ))
    elif gate == STATUS_PENDENTE:
        criterios.append(_criterio(
            "SOBREPOSICAO_TERRITORIAL",
            "Sobreposição a terra indígena, quilombola ou UC",
            CLASSE_RESTRITIVO, STATUS_PENDENTE,
            _DET_TIPO_IMOVEL_PENDENTE,
        ))
    else:
        sob = _bool(decl.get("sobreposicao_territorial"))
        if sob is True:
            criterios.append(_criterio(
                "SOBREPOSICAO_TERRITORIAL",
                "Sobreposição a terra indígena, quilombola ou UC",
                CLASSE_RESTRITIVO, STATUS_ATENCAO,
                "Proponente declarou sobreposição a terra indígena, "
                "território quilombola ou unidade de conservação — "
                "impeditivo até comprovação de não interferência junto a "
                "Funai/INCRA/MMA.",
            ))
        elif sob is False:
            criterios.append(_criterio(
                "SOBREPOSICAO_TERRITORIAL",
                "Sobreposição a terra indígena, quilombola ou UC",
                CLASSE_RESTRITIVO, STATUS_OK,
                "Proponente declarou inexistência de sobreposição a "
                "terras indígenas, quilombolas ou UCs — confirmar com "
                "certidão de imóvel rural e consultas oficiais.",
            ))
        else:
            criterios.append(_criterio(
                "SOBREPOSICAO_TERRITORIAL",
                "Sobreposição a terra indígena, quilombola ou UC",
                CLASSE_RESTRITIVO, STATUS_NAO_VERIFICADO,
                "Sem autodeclaração — verificar sobreposição a terras "
                "indígenas (Funai), territórios quilombolas (INCRA/CNIR) "
                "e unidades de conservação (MMA/CNUC).",
            ))

    # -- CAR (condicional, rural) --------------------------------------------
    if tipo == "urbano":
        criterios.append(_criterio(
            "CAR", "CAR — Cadastro Ambiental Rural",
            CLASSE_CONDICIONAL, STATUS_NAO_SE_APLICA,
            "Imóvel urbano — CAR exigido apenas de imóveis rurais.",
        ))
    elif tipo == "nao_declarado":
        criterios.append(_criterio(
            "CAR", "CAR — Cadastro Ambiental Rural",
            CLASSE_CONDICIONAL, STATUS_PENDENTE,
            _DET_TIPO_IMOVEL_PENDENTE,
        ))
    else:
        possui = _bool(decl.get("possui_car"))
        numero_raw = decl.get("car_numero")
        numero = numero_raw.strip() if isinstance(numero_raw, str) else ""
        if dispensa_car:
            disp_info = DISPENSAS_CAR_OFICIAIS[dispensa_car]
            tem_prop_part = _bool(decl.get("possui_propriedade_rural_particular"))
            doc_pesca = _bool(decl.get("documento_orgao_pesca"))
            ocup_uc = _bool(decl.get("ocupante_uc"))
            if tem_prop_part is True or (dispensa_car == "PESCADOR_ARTESANAL" and doc_pesca is False) or (dispensa_car == "EXTRATIVISTA_SEM_PROPRIEDADE" and ocup_uc is True):
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_ATENCAO,
                    f"Dispensa de CAR '{disp_info['titulo']}' solicitada, mas há incompatibilidade "
                    f"nos requisitos ({disp_info['requisito_comprobatorio']}).",
                ))
            else:
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_OK,
                    f"Dispensado de apresentar CAR ({disp_info['titulo']}) — {disp_info['requisito_comprobatorio']}",
                ))
        elif car_coletivo:
            col_info = CAR_COLETIVOS_OFICIAIS[car_coletivo]
            perim_ok = bool(numero) or _bool(decl.get("perimetro_desenhado_portal")) is True or possui is True
            if perim_ok:
                suf = f" (CAR coletivo nº {numero})" if numero else ""
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_OK,
                    f"CAR Coletivo / Perímetro enquadrado: {col_info['titulo']}{suf} — "
                    "desenho de perímetro/lote no portal BASA Ambiental conforme modalidade.",
                ))
            else:
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_PENDENTE,
                    f"CAR Coletivo identificado ({col_info['titulo']}) — informar nº do CAR "
                    "da UC/território ou confirmar desenho manual do lote/perímetro no portal.",
                ))
        elif dispensa_car_raw or car_coletivo_raw:
            criterios.append(_criterio(
                "CAR", "CAR — Cadastro Ambiental Rural",
                CLASSE_CONDICIONAL, STATUS_ATENCAO,
                f"Modalidade de dispensa/CAR coletivo não reconhecida ('{dispensa_car_raw or car_coletivo_raw}'). "
                "Dispensas oficiais: PESCADOR_ARTESANAL, EXTRATIVISTA_SEM_PROPRIEDADE, INDIGENA_TERRA_INDIGENA. "
                "CAR Coletivos oficiais: UC_USO_SUSTENTAVEL, QUILOMBOLA_TERRITORIO_COLETIVO, ASSENTAMENTO_REFORMA_AGRARIA.",
            ))
        elif possui is True:
            if coprop_res.get("bloqueios"):
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_ATENCAO,
                    f"CAR declarado (nº {numero or 'não informado'}), porém há pendência de "
                    f"coproprietários/LGPD: {'; '.join(coprop_res['bloqueios'])}",
                ))
            else:
                sufixo = f" (nº {numero})" if numero else (
                    " — informar o número do recibo no dossiê"
                )
                criterios.append(_criterio(
                    "CAR", "CAR — Cadastro Ambiental Rural",
                    CLASSE_CONDICIONAL, STATUS_OK,
                    f"CAR declarado pelo proponente{sufixo} — confirmar "
                    "situação 'ativo' no SICAR (insumo do BASA Ambiental).",
                ))
        elif possui is False:
            criterios.append(_criterio(
                "CAR", "CAR — Cadastro Ambiental Rural",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Proponente declarou não possuir CAR — obrigatório para "
                "todo imóvel rural e insumo do BASA Ambiental; providenciar "
                "a inscrição no SICAR antes do protocolo.",
            ))
        else:
            criterios.append(_criterio(
                "CAR", "CAR — Cadastro Ambiental Rural",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Sem autodeclaração — verificar se o imóvel possui CAR "
                "ativo no SICAR e juntar o recibo ao dossiê.",
            ))

    # -- GEODESICAS (condicional, rural) -------------------------------------
    if tipo == "urbano":
        criterios.append(_criterio(
            "GEODESICAS", "Coordenadas geodésicas do imóvel",
            CLASSE_CONDICIONAL, STATUS_NAO_SE_APLICA,
            "Imóvel urbano — declaração de coordenadas geodésicas exigida "
            "de imóveis rurais.",
        ))
    elif tipo == "nao_declarado":
        criterios.append(_criterio(
            "GEODESICAS", "Coordenadas geodésicas do imóvel",
            CLASSE_CONDICIONAL, STATUS_PENDENTE,
            _DET_TIPO_IMOVEL_PENDENTE,
        ))
    else:
        coord = _bool(decl.get("coordenadas_declaradas"))
        if sirgas_res is not None:
            if sirgas_res["valido"]:
                criterios.append(_criterio(
                    "GEODESICAS", "Coordenadas geodésicas do imóvel",
                    CLASSE_CONDICIONAL, STATUS_OK,
                    f"Coordenadas geodésicas SIRGAS2000 validadas (NP 440): "
                    f"{sirgas_res['total_glebas']} gleba(s), {sirgas_res['total_vertices']} "
                    f"vértice(s) em Grau Decimal >= 6 casas, altitude ortométrica e Shapefile (.shp).",
                ))
            else:
                criterios.append(_criterio(
                    "GEODESICAS", "Coordenadas geodésicas do imóvel",
                    CLASSE_CONDICIONAL, STATUS_ATENCAO,
                    "Inconsistência na Declaração de Coordenadas Geodésicas (NP 440 / SIRGAS2000): "
                    + "; ".join(sirgas_res["erros"][:4]),
                ))
        elif coord is True:
            criterios.append(_criterio(
                "GEODESICAS", "Coordenadas geodésicas do imóvel",
                CLASSE_CONDICIONAL, STATUS_OK,
                "Coordenadas geodésicas declaradas — juntar a Declaração "
                "de Coordenadas Geodésicas / Planilha AmazôniaRural ao "
                "dossiê (modelo BASA).",
            ))
        else:
            criterios.append(_criterio(
                "GEODESICAS", "Coordenadas geodésicas do imóvel",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Preencher a Declaração de Coordenadas Geodésicas do "
                "imóvel (modelo BASA / Planilha AmazôniaRural — já exigida "
                "no dossiê rural).",
            ))

    # -- LICENCA_AMBIENTAL (condicional, sempre) -----------------------------
    lic = _bool(decl.get("possui_licenca_ambiental"))
    if atividade == EXIGE_PROVAVEL:
        if lic is True:
            detalhe_lic, status_lic = (
                "Licença ambiental declarada — juntar LP/LI/LO válida ao "
                "dossiê e confirmar vigência junto ao órgão ambiental.",
                STATUS_OK,
            )
        elif lic is False:
            detalhe_lic, status_lic = (
                "Atividade provavelmente exige licenciamento e o "
                "proponente declarou não possuir licença — confirmar o "
                "enquadramento na Naturatins e iniciar o processo de "
                "LP/LI/LO antes do protocolo.",
                STATUS_PENDENTE,
            )
        else:
            detalhe_lic, status_lic = (
                "Atividade provavelmente exige licenciamento ambiental "
                "(LP/LI/LO) — confirmar o enquadramento na Naturatins "
                "(ou IBAMA, se federal) e declarar a situação.",
                STATUS_PENDENTE,
            )
    else:
        if lic is True:
            detalhe_lic, status_lic = (
                "Licença ambiental declarada mesmo para atividade de "
                "baixo impacto — juntar documento ao dossiê.",
                STATUS_OK,
            )
        else:
            detalhe_lic, status_lic = (
                "Atividade de baixo impacto — possível dispensa de "
                "licenciamento; confirmar o enquadramento na Naturatins e "
                "juntar a declaração de dispensa ao dossiê.",
                STATUS_PENDENTE,
            )
    criterios.append(_criterio(
        "LICENCA_AMBIENTAL", "Licenciamento ambiental (LP/LI/LO)",
        CLASSE_CONDICIONAL, status_lic, detalhe_lic,
    ))

    # -- APP_RL (condicional, rural) -----------------------------------------
    if tipo == "urbano":
        criterios.append(_criterio(
            "APP_RL", "APP e Reserva Legal regularizadas",
            CLASSE_CONDICIONAL, STATUS_NAO_SE_APLICA,
            "Imóvel urbano — APP/Reserva Legal aplicáveis a imóveis "
            "rurais.",
        ))
    elif tipo == "nao_declarado":
        criterios.append(_criterio(
            "APP_RL", "APP e Reserva Legal regularizadas",
            CLASSE_CONDICIONAL, STATUS_PENDENTE,
            _DET_TIPO_IMOVEL_PENDENTE,
        ))
    else:
        app = _bool(decl.get("app_rl_regular"))
        if app is True:
            criterios.append(_criterio(
                "APP_RL", "APP e Reserva Legal regularizadas",
                CLASSE_CONDICIONAL, STATUS_OK,
                "Proponente declarou APP e Reserva Legal regularizadas "
                "— confirmar a análise do CAR no SICAR.",
            ))
        elif app is False:
            criterios.append(_criterio(
                "APP_RL", "APP e Reserva Legal regularizadas",
                CLASSE_CONDICIONAL, STATUS_ATENCAO,
                "Proponente declarou APP ou Reserva Legal irregular — "
                "regularizar via CAR retificado e/ou PRA junto à "
                "Naturatins antes do protocolo.",
            ))
        else:
            criterios.append(_criterio(
                "APP_RL", "APP e Reserva Legal regularizadas",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Sem autodeclaração — verificar a situação de APP e "
                "Reserva Legal na análise do CAR (SICAR).",
            ))

    # -- OUTORGA_AGUA (condicional, uso intensivo de água) -------------------
    usa = _bool(decl.get("usa_agua"))
    out = _bool(decl.get("possui_outorga"))
    if usa is False:
        criterios.append(_criterio(
            "OUTORGA_AGUA", "Outorga de uso de recursos hídricos",
            CLASSE_CONDICIONAL, STATUS_NAO_SE_APLICA,
            "Proponente declarou que o empreendimento não capta/utiliza "
            "recursos hídricos de forma significativa.",
        ))
    elif usa is True:
        if out is True:
            criterios.append(_criterio(
                "OUTORGA_AGUA", "Outorga de uso de recursos hídricos",
                CLASSE_CONDICIONAL, STATUS_OK,
                "Outorga de uso de água declarada — juntar o ato de "
                "outorga válido ao dossiê.",
            ))
        elif out is False:
            criterios.append(_criterio(
                "OUTORGA_AGUA", "Outorga de uso de recursos hídricos",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Proponente declarou uso de recursos hídricos sem outorga "
                "— providenciar a outorga junto à ANA (rios de domínio da "
                "União) ou Naturatins (domínio estadual).",
            ))
        else:
            criterios.append(_criterio(
                "OUTORGA_AGUA", "Outorga de uso de recursos hídricos",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Uso de recursos hídricos declarado — confirmar a "
                "necessidade e a situação da outorga (ANA/Naturatins).",
            ))
    else:
        criterios.append(_criterio(
            "OUTORGA_AGUA", "Outorga de uso de recursos hídricos",
            CLASSE_CONDICIONAL, STATUS_PENDENTE,
            "Sem autodeclaração — declarar se o empreendimento capta "
            "água (irrigação, poço, processo produtivo) e, em caso "
            "positivo, a situação da outorga.",
        ))

    # -- CTF_IBAMA (condicional, atividade potencialmente poluidora) ---------
    if atividade == POSSIVEL_DISPENSA:
        criterios.append(_criterio(
            "CTF_IBAMA", "Cadastro Técnico Federal (CTF) do IBAMA",
            CLASSE_CONDICIONAL, STATUS_NAO_SE_APLICA,
            "Atividade enquadrada como baixo impacto — CTF normalmente "
            "não exigido; confirmar o enquadramento em caso de dúvida.",
        ))
    else:
        ctf = _bool(decl.get("possui_ctf"))
        if ctf is True:
            criterios.append(_criterio(
                "CTF_IBAMA", "Cadastro Técnico Federal (CTF) do IBAMA",
                CLASSE_CONDICIONAL, STATUS_OK,
                "Inscrição no CTF declarada — juntar a certidão de "
                "regularidade do CTF ao dossiê.",
            ))
        elif ctf is False:
            criterios.append(_criterio(
                "CTF_IBAMA", "Cadastro Técnico Federal (CTF) do IBAMA",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Atividade potencialmente poluidora e proponente declarou "
                "não possuir inscrição no CTF — providenciar a inscrição "
                "no IBAMA antes do protocolo.",
            ))
        else:
            criterios.append(_criterio(
                "CTF_IBAMA", "Cadastro Técnico Federal (CTF) do IBAMA",
                CLASSE_CONDICIONAL, STATUS_PENDENTE,
                "Atividade potencialmente poluidora — verificar a "
                "necessidade de inscrição no CTF do IBAMA e declarar a "
                "situação.",
            ))

    # -- DISPENSA_DOCUMENTAL (informativo, baixo impacto) --------------------
    if atividade == POSSIVEL_DISPENSA:
        criterios.append(_criterio(
            "DISPENSA_DOCUMENTAL",
            "Declaração de dispensa de licenciamento",
            CLASSE_INFORMATIVO, STATUS_PENDENTE,
            "Atividade de baixo impacto — juntar ao dossiê a declaração "
            "de dispensa de licenciamento (modelos disponíveis no "
            "checklist BASA / Orientações de Fomento e confirmáveis na "
            "Naturatins).",
        ))
    else:
        criterios.append(_criterio(
            "DISPENSA_DOCUMENTAL",
            "Declaração de dispensa de licenciamento",
            CLASSE_INFORMATIVO, STATUS_NAO_SE_APLICA,
            "Atividade provavelmente exige licenciamento — declaração de "
            "dispensa não se aplica.",
        ))

    # -- Resumo e shape de saída ---------------------------------------------
    abertos = (STATUS_PENDENTE, STATUS_ATENCAO, STATUS_NAO_VERIFICADO)
    resumo = {
        "restritivos_abertos": sum(
            1 for c in criterios
            if c["classe"] == CLASSE_RESTRITIVO and c["status"] in abertos
        ),
        "condicionais_abertos": sum(
            1 for c in criterios
            if c["classe"] == CLASSE_CONDICIONAL and c["status"] in abertos
        ),
        "informativos": sum(
            1 for c in criterios
            if c["classe"] == CLASSE_INFORMATIVO
            and c["status"] != STATUS_NAO_SE_APLICA
        ),
        "nao_se_aplica": sum(
            1 for c in criterios if c["status"] == STATUS_NAO_SE_APLICA
        ),
    }

    docs_brutos: List[Any] = []
    for c in criterios:
        if c["status"] != STATUS_NAO_SE_APLICA and c["codigo"] in _DOCUMENTOS_POR_CRITERIO:
            doc_info = dict(_DOCUMENTOS_POR_CRITERIO[c["codigo"]])
            doc_info["status_criterio"] = c["status"]
            docs_brutos.append(doc_info)
    for extra_doc in _as_list(decl.get("documentos")):
        docs_brutos.append(extra_doc)
    documentos_referenciados = deduplicar_documentos(docs_brutos)

    bloqueios_2026: List[str] = []
    bloqueios_2026.extend(proto_basa["bloqueios"])
    bloqueios_2026.extend(veg_densa["bloqueios"])
    bloqueios_2026.extend(coprop_res["bloqueios"])
    if sirgas_res is not None and not sirgas_res["valido"]:
        bloqueios_2026.extend(sirgas_res["erros"])
    bloqueios_2026.extend(asg_res["bloqueios"])

    alertas_2026: List[str] = []
    alertas_2026.extend(proto_basa["alertas"])
    alertas_2026.extend(veg_densa["alertas"])
    alertas_2026.extend(coprop_res["alertas"])
    alertas_2026.extend(lgpd_res["alertas"])
    alertas_2026.extend(anexos_res["alertas"])
    alertas_2026.extend(imoveis_alertas)
    if sirgas_res is not None:
        alertas_2026.extend(sirgas_res["alertas"])
    alertas_2026.extend(asg_res["alertas"])

    conformidade_basa_2026: Dict[str, Any] = {
        "portal": {
            "nome": "BASA Ambiental",
            "url": PORTAL_BASA_AMBIENTAL_URL,
            "obrigatorio_desde": PORTAL_BASA_AMBIENTAL_OBRIGATORIO_DESDE,
            "substituiu": "TERRAS",
            "validade_dias": VALIDADE_PROTOCOLO_BASA_AMBIENTAL_DIAS,
            "limite_upload_pdf_mb": LIMITE_UPLOAD_PDF_MB,
            "limite_upload_pdf_bytes": LIMITE_UPLOAD_PDF_BYTES,
            "limite_vegetacao_densa_ha": LIMITE_VEGETACAO_DENSA_HA,
        },
        "protocolo_basa_ambiental": proto_basa,
        "vegetacao_densa": veg_densa,
        "car_detalhado": {
            "dispensa_car_tipo": dispensa_car,
            "dispensa_car_info": DISPENSAS_CAR_OFICIAIS.get(dispensa_car) if dispensa_car else None,
            "dispensas_oficiais_catalogo": list(DISPENSAS_CAR_OFICIAIS.values()),
            "car_coletivo_tipo": car_coletivo,
            "car_coletivo_info": CAR_COLETIVOS_OFICIAIS.get(car_coletivo) if car_coletivo else None,
            "car_coletivos_catalogo": list(CAR_COLETIVOS_OFICIAIS.values()),
            "coproprietarios": coprop_res,
        },
        "lgpd": lgpd_res,
        "geodesia_sirgas2000": sirgas_res or {
            "informado": False,
            "valido": None,
            "datum_exigido": DATUM_OFICIAL_SIRGAS2000,
            "min_casas_decimais": MIN_CASAS_DECIMAIS_SIRGAS2000,
            "exige_altitude_ortometrica": True,
            "exige_shapefile": True,
            "total_glebas": 0,
            "total_vertices": 0,
            "glebas": [],
            "erros": [],
            "alertas": [],
        },
        "anexos_pdf": anexos_res,
        "imoveis": imoveis_norm,
        "formulario_asg": asg_res,
        "apto_basa_ambiental": len(bloqueios_2026) == 0,
        "bloqueios": bloqueios_2026,
        "alertas": alertas_2026,
    }

    return {
        "criterios": criterios,
        "resumo": resumo,
        "documentos_referenciados": documentos_referenciados,
        "derivado_de": {
            "atividade_licenciamento": atividade,
            "tipo_imovel": tipo,
        },
        "conformidade_basa_2026": conformidade_basa_2026,
        "disclaimer": DISCLAIMER_PRE_CHECK,
    }


def render_socioambiental_md(packet: Any) -> str:
    """Renderiza o pré-check em Markdown pt-BR para o dossiê (determinístico)."""
    packet = _as_dict(packet)
    criterios = [
        _as_dict(c) for c in _as_list(packet.get("criterios"))
        if isinstance(c, dict)
    ]
    resumo = _as_dict(packet.get("resumo"))
    deriv = _as_dict(packet.get("derivado_de"))

    lines: List[str] = [
        "# PRÉ-CHECK SOCIOAMBIENTAL — BASA Ambiental",
        "",
        "**Enquadramento de licenciamento derivado:** "
        f"`{deriv.get('atividade_licenciamento') or EXIGE_PROVAVEL}`",
        f"**Tipo do imóvel:** `{deriv.get('tipo_imovel') or 'nao_declarado'}`",
        "",
        "## Resumo",
        f"- Critérios restritivos em aberto: "
        f"{resumo.get('restritivos_abertos', 0)}",
        f"- Critérios condicionais em aberto: "
        f"{resumo.get('condicionais_abertos', 0)}",
        f"- Critérios informativos: {resumo.get('informativos', 0)}",
        f"- Não se aplica: {resumo.get('nao_se_aplica', 0)}",
        "",
        "## Critérios",
        "",
    ]

    if not criterios:
        lines.append("- Nenhum critério avaliado.")
        lines.append("")
    for c in criterios:
        lines.append(f"### {c.get('codigo', '?')} — {c.get('titulo', '')}")
        lines.append(
            f"- **Classe:** {c.get('classe', '')} | "
            f"**Status:** `{c.get('status', '')}`"
        )
        if c.get("detalhe"):
            lines.append(f"- {c['detalhe']}")
        if c.get("onde_verificar"):
            lines.append(f"- Onde verificar: {c['onde_verificar']}")
        if c.get("fonte_legal"):
            lines.append(f"- Fonte legal: {c['fonte_legal']}")
        lines.append("")

    conf = _as_dict(packet.get("conformidade_basa_2026"))
    if conf:
        portal = _as_dict(conf.get("portal"))
        proto = _as_dict(conf.get("protocolo_basa_ambiental"))
        veg = _as_dict(conf.get("vegetacao_densa"))
        car_det = _as_dict(conf.get("car_detalhado"))
        lgpd = _as_dict(conf.get("lgpd"))
        geo = _as_dict(conf.get("geodesia_sirgas2000"))
        anexos = _as_dict(conf.get("anexos_pdf"))
        asg = _as_dict(conf.get("formulario_asg"))

        lines.append("## Conformidade BASA Ambiental 2026, SIRGAS2000 (NP 440) e ASG (NP 415)")
        lines.append("")
        lines.append(
            f"- **Portal oficial:** {portal.get('url', PORTAL_BASA_AMBIENTAL_URL)} "
            f"(obrigatório desde {portal.get('obrigatorio_desde', PORTAL_BASA_AMBIENTAL_OBRIGATORIO_DESDE)} "
            f"em substituição ao TERRAS; validade {portal.get('validade_dias', 90)} dias no SICAR; "
            f"anexos exclusivamente em PDF <= {portal.get('limite_upload_pdf_mb', 3.0):.0f} MB)"
        )
        if proto.get("informado"):
            val_txt = (
                "VENCIDO (> 90d)"
                if proto.get("vencido")
                else (
                    f"Válido ({proto.get('dias_restantes')}d restantes de 90d)"
                    if proto.get("dias_restantes") is not None
                    else "Data não informada"
                )
            )
            lines.append(
                f"- **Protocolo BASA Ambiental:** nº `{proto.get('numero') or '—'}` · "
                f"Emissão `{proto.get('data_emissao') or '—'}` · Validade: {val_txt} · "
                f"Status `{proto.get('status') or '—'}`"
            )
        if veg.get("informado"):
            lines.append(
                f"- **Vegetação densa (limite {LIMITE_VEGETACAO_DENSA_HA:.1f} ha):** "
                f"{'ACIMA DE 0,5 HA — BLOQUEIO/CONTESTAÇÃO' if veg.get('acima_limite_05ha') else 'Dentro do limite (<= 0,5 ha)'}"
            )
        if car_det.get("dispensa_car_tipo"):
            info = _as_dict(car_det.get("dispensa_car_info"))
            lines.append(f"- **Dispensa de CAR:** `{car_det['dispensa_car_tipo']}` — {info.get('titulo', '')}")
        if car_det.get("car_coletivo_tipo"):
            info = _as_dict(car_det.get("car_coletivo_info"))
            lines.append(f"- **CAR Coletivo / Perímetro:** `{car_det['car_coletivo_tipo']}` — {info.get('titulo', '')}")
        coprop = _as_dict(car_det.get("coproprietarios"))
        if coprop.get("informado"):
            lines.append(
                f"- **Coproprietários do CAR:** {coprop.get('qtd_coproprietarios', 0)} registrado(s) · "
                f"Conforme: `{'SIM' if coprop.get('conforme') else 'PENDENTE/BLOQUEADO'}`"
            )
        if lgpd.get("informado"):
            lines.append(
                f"- **Declaração LGPD (4 assinaturas):** "
                f"{lgpd.get('assinantes_ok_qtd', 0)}/{lgpd.get('total_obrigatorio', 4)} · "
                f"Faltantes: {', '.join(lgpd.get('faltantes') or []) or 'nenhuma'}"
            )
        if geo.get("informado"):
            lines.append(
                f"- **Geodésia SIRGAS2000 (NP 440):** "
                f"{'CONFORME' if geo.get('valido') else 'INVÁLIDO'} · "
                f"{geo.get('total_glebas', 0)} gleba(s), {geo.get('total_vertices', 0)} vértice(s), "
                f"área total {geo.get('area_total_glebas_ha', 0.0):.2f} ha"
            )
        if anexos.get("total_anexos", 0) > 0:
            lines.append(
                f"- **Anexos PDF (<= 3 MB):** {anexos.get('total_anexos')} arquivo(s) · "
                f"Rejeitados: {anexos.get('rejeitados_qtd', 0)}"
            )
        if asg.get("ativo"):
            lines.append(
                f"- **Formulário ASG (NP 415 — 7 Pilares):** Ativo · "
                f"Aderência global: {asg.get('score_aderencia_pct', 0.0):.1f}%"
            )
            for p in _as_list(asg.get("pilares")):
                p = _as_dict(p)
                lines.append(
                    f"  - {p.get('titulo')}: `{p.get('status')}` "
                    f"({p.get('conformes', 0)}/{p.get('total_itens', 0)})"
                )
        for bl in _as_list(conf.get("bloqueios")):
            lines.append(f"- **[BLOQUEIO BASA AMBIENTAL]** {bl}")
        for al in _as_list(conf.get("alertas")):
            lines.append(f"- **[ALERTA]** {al}")
        lines.append("")

    docs_ref = [
        _as_dict(d) for d in _as_list(packet.get("documentos_referenciados"))
        if isinstance(d, dict)
    ]
    if docs_ref:
        lines.append("## Documentos referenciados")
        lines.append("")
        for d in docs_ref:
            nome = d.get("documento") or d.get("doc_id") or ""
            crit = d.get("criterio") or ""
            sufixo = f" (`{crit}`)" if crit else ""
            if nome:
                lines.append(f"- {nome}{sufixo}")
        lines.append("")

    lines.append(f"*{packet.get('disclaimer') or DISCLAIMER_PRE_CHECK}*")
    return "\n".join(lines)
