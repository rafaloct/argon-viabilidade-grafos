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

import re
import unicodedata
from typing import Any, Dict, List, Optional

# ---------------------------------------------------------------------------
# Constantes de status, classe e disclaimer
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
# API pública
# ---------------------------------------------------------------------------

def build_pre_check_socioambiental(payload: Any) -> Dict[str, Any]:
    """Constrói o pré-check socioambiental (determinístico, pt-BR).

    ``payload``: dict do projeto (mesmo shape do evaluate), com bloco
    opcional ``socioambiental`` de autodeclaração. Qualquer malformação é
    tratada como ausência — degrada honestamente, nunca fabrica ``ok``.
    """
    payload = _as_dict(payload)
    decl = _as_dict(payload.get("socioambiental"))
    tipo = _tipo_imovel(decl)
    atividade = _classificar_atividade(payload)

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
        if possui is True:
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
        if coord is True:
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

    return {
        "criterios": criterios,
        "resumo": resumo,
        "documentos_referenciados": documentos_referenciados,
        "derivado_de": {
            "atividade_licenciamento": atividade,
            "tipo_imovel": tipo,
        },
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
