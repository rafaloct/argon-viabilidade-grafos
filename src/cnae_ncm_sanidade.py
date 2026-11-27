"""Sanidade CNAE × NCM e faixas setoriais — FILA-QMC-01.

Tabela **versionada e curada** de concordância entre o CNAE da atividade
(declarado ou sugerido) e o NCM do produto principal dos casos-base do
Tocantins, ancorada em:

- **CNAE 2.0/2.3 (IBGE/CONCLA)** — estrutura seções A–U, divisões,
  grupos, classes e subclasses. Os códigos de referência de cada preset
  foram conferidos na API oficial de classificações do IBGE
  (``servicodados.ibge.gov.br/api/v2/cnae/…``, snapshot 2026-11-27).
- **PIA/PAC (IBGE)** — enquadramento setorial do estabelecimento:
  a PIA classifica indústrias por CNAE (seções B–E) e a PAC o comércio
  (seção G); a faixa setorial derivada da divisão CNAE deve ser coerente
  com o ``setor`` MVPS declarado no caso-base.
- **NCM (TIPI/RFB)** — capítulo (2 dígitos) do produto principal deve
  pertencer à família mercadológica típica da divisão CNAE produtora —
  a concordância usada nas tabelas CNAE×NCM do IBGE e nos sistemas
  aduaneiros/estatísticos (PIA-Produto, Comex Stat).

A tabela não inventa classificação fiscal: serve de **checagem de
sanidade** (alerta consultivo) — a classificação definitiva continua
sendo a do contador/fisco, como registrado em ``rtc_fonte``.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

VERSAO_TABELA = "cnae2.3_subclasses_ibge_2026-11-27+ncm+pia_pac_v1"

# ---------------------------------------------------------------------------
# CNAE 2.0: seções por faixa de divisão (estrutura oficial IBGE/CONCLA).
# (div_ini, div_fim, seção, denominação resumida)
# ---------------------------------------------------------------------------
SECOES_CNAE20 = (
    (1, 3, "A", "Agricultura, pecuária, produção florestal, pesca e aquicultura"),
    (5, 9, "B", "Indústrias extrativas"),
    (10, 33, "C", "Indústrias de transformação"),
    (35, 35, "D", "Eletricidade e gás"),
    (36, 39, "E", "Águas, esgoto, resíduos e descontaminação"),
    (41, 43, "F", "Construção"),
    (45, 47, "G", "Comércio e reparação de veículos"),
    (49, 53, "H", "Transporte, armazenagem e correio"),
    (55, 56, "I", "Alojamento e alimentação"),
    (58, 63, "J", "Informação e comunicação"),
    (64, 66, "K", "Atividades financeiras e seguros"),
    (68, 68, "L", "Atividades imobiliárias"),
    (69, 75, "M", "Atividades profissionais, científicas e técnicas"),
    (77, 82, "N", "Atividades administrativas e complementares"),
    (84, 84, "O", "Administração pública e seguridade social"),
    (85, 85, "P", "Educação"),
    (86, 88, "Q", "Saúde humana e serviços sociais"),
    (90, 93, "R", "Artes, cultura, esporte e recreação"),
    (94, 96, "S", "Outras atividades de serviços"),
    (97, 97, "T", "Serviços domésticos"),
    (99, 99, "U", "Organismos internacionais"),
)

# ---------------------------------------------------------------------------
# Concordância divisão CNAE → capítulos NCM (2 dígitos) típicos do produto.
# Curada para as cadeias dos casos-base TO; divisões fora da tabela recebem
# status "fora_escopo" (informativo — sem lastro para julgar).
# ---------------------------------------------------------------------------
CONCORDANCIA_DIVISAO_NCM: Dict[int, Dict[str, Any]] = {
    1: {  # Produção animal (pecuária, apicultura)
        "capitulos": frozenset(range(1, 15)),
        "nota": "Produtos agropecuários in natura — animais vivos (cap. 01-05), mel (04), produtos vegetais.",
    },
    2: {
        "capitulos": frozenset(range(1, 15)),
        "nota": "Produção vegetal — cereais, frutas e produtos da lavoura in natura.",
    },
    3: {  # Pesca e aquicultura
        "capitulos": frozenset({1, 3, 5, 15, 16}),
        "nota": "Peixes vivos (01), pescados e aquicultura (03), produtos da pesca (05/15/16).",
    },
    10: {  # Indústria de alimentos (PIA)
        "capitulos": frozenset({2, 4, 7, 8, 9, 11, 12, 15, 16, 17, 18, 19, 20, 21, 22, 23}),
        "nota": "Produtos alimentícios processados — carnes (02), laticínios (04), hortifruti processado (07-20), moagem (11).",
    },
    16: {  # Madeira e artefatos de palha/vime trançados
        "capitulos": frozenset({44, 45, 46}),
        "nota": "Madeira e obras (44), cortiça (45), cestaria e artefatos de matérias trançadas (46).",
    },
    23: {  # Minerais não metálicos (cerâmica/cimento)
        "capitulos": frozenset({25, 68, 69, 70}),
        "nota": "Produtos de pedra/cimento (25/68), cerâmica de construção (69) e vidro (70).",
    },
    32: {  # Outras indústrias de transformação (bijuterias/artesanato industrial)
        "capitulos": frozenset({46, 71, 96, 97}),
        "nota": "Produtos diversos — bijuterias (71), artefatos trançados (46) e miscelâneas (96/97).",
    },
    43: {  # Construção especializada — SERVIÇO; NCM refere-se a mercadoria vinculada
        "capitulos": frozenset(range(1, 98)),
        "permissivo": True,
        "nota": "Divisão de serviço (instalações): o NCM identifica a mercadoria vendida/instalada junto ao serviço — concordância informativa, não produtiva.",
    },
}

# Faixa setorial esperada por seção CNAE (PIA/PAC IBGE):
# A→agropecuária, B-E→indústria (PIA), G→comércio (PAC), demais→serviços.
_FAIXA_POR_SECAO = {
    "A": "AGROPECUARIA",
    "B": "INDUSTRIA", "C": "INDUSTRIA", "D": "INDUSTRIA", "E": "INDUSTRIA",
    "G": "COMERCIO",
}


def secao_cnae(divisao: int) -> Optional[Dict[str, Any]]:
    """Seção CNAE 2.0 que contém a divisão (2 dígitos)."""
    for ini, fim, letra, den in SECOES_CNAE20:
        if ini <= divisao <= fim:
            return {"secao": letra, "denominacao": den, "divisao": divisao}
    return None


def setor_por_divisao(divisao: int) -> str:
    """Faixa setorial MVPS derivada da divisão CNAE (espelha
    ``enrich.cnae_to_setor`` — A→AGROPECUARIA, B–E→INDUSTRIA, G→COMERCIO)."""
    sec = secao_cnae(divisao)
    if sec is None:
        return "SERVICOS"
    return _FAIXA_POR_SECAO.get(sec["secao"], "SERVICOS")


def normalizar_cnae(cnae: Optional[str]) -> Dict[str, Any]:
    """Normaliza código CNAE: dígitos puros → formato oficial NNNN-N/NN.

    Aceita 7 dígitos (subclasse), 5 (classe), 3 (grupo) ou 2 (divisão) —
    níveis mais agregados retornam ``nivel`` correspondente.
    """
    if not cnae or not str(cnae).strip():
        return {"informado": None, "digitos": None, "normalizado": None, "valido": False}
    bruto = str(cnae).strip()
    d = re.sub(r"\D", "", bruto)
    if len(d) == 7:
        return {"informado": bruto, "digitos": d, "normalizado": f"{d[:4]}-{d[4]}/{d[5:]}", "valido": True, "nivel": "subclasse"}
    if len(d) == 5:
        return {"informado": bruto, "digitos": d, "normalizado": f"{d[:4]}-{d[4]}", "valido": True, "nivel": "classe"}
    if len(d) == 3:
        return {"informado": bruto, "digitos": d, "normalizado": d, "valido": True, "nivel": "grupo"}
    if len(d) == 2:
        return {"informado": bruto, "digitos": d, "normalizado": d, "valido": True, "nivel": "divisao"}
    return {"informado": bruto, "digitos": d or None, "normalizado": None, "valido": False}


def capitulo_ncm(ncm: Optional[str]) -> Optional[int]:
    """Capítulo NCM (2 primeiros dígitos) de um código de 8 dígitos válido."""
    d = re.sub(r"\D", "", str(ncm or ""))
    if len(d) != 8:
        return None
    return int(d[:2])


def validar_cnae_ncm(cnae: Optional[str], ncm: Optional[str]) -> Dict[str, Any]:
    """Checagem de sanidade CNAE × NCM × faixa setorial.

    Retorna o veredito estruturado: ``concordancia`` em
    ``conforme`` (capítulo NCM dentro da família da divisão CNAE),
    ``informativo`` (divisão de serviço/fora do escopo da tabela — a
    mercadoria acompanha o serviço, sem lastro para julgar) ou
    ``divergente`` (capítulo NCM incompatível com a divisão — revisar
    classificação antes do protocolo).
    """
    cn = normalizar_cnae(cnae)
    alertas: List[str] = []
    if not cn["valido"]:
        alertas.append("CNAE fora do formato oficial (7, 5, 3 ou 2 dígitos) — conferir no cartão CNPJ.")
    ncm_norm = re.sub(r"\D", "", str(ncm or ""))
    cap = capitulo_ncm(ncm)
    if ncm and cap is None:
        alertas.append("NCM fora do formato oficial de 8 dígitos — conferir na tabela TIPI/NCM.")

    divisao = int(cn["digitos"][:2]) if cn["valido"] else None
    sec = secao_cnae(divisao) if divisao is not None else None
    setor_derivado = setor_por_divisao(divisao) if divisao is not None else None

    concordancia = "informativo"
    regra = "sem_base"
    if divisao is not None and cap is not None:
        regra_div = CONCORDANCIA_DIVISAO_NCM.get(divisao)
        if regra_div is None:
            concordancia = "informativo"
            regra = "divisao_sem_curadoria"
            alertas.append(
                f"Divisão CNAE {divisao:02d} sem concordância NCM curada na tabela {VERSAO_TABELA} — validação manual recomendada."
            )
        elif regra_div.get("permissivo"):
            concordancia = "informativo"
            regra = "divisao_servico_mercadoria"
        elif cap in regra_div["capitulos"]:
            concordancia = "conforme"
            regra = "capitulo_compativel"
        else:
            concordancia = "divergente"
            regra = "capitulo_incompativel"
            alertas.append(
                f"NCM capítulo {cap:02d} não pertence à família mercadológica típica da divisão CNAE {divisao:02d} "
                "— revisar a classificação do produto ou o CNAE da atividade antes do protocolo."
            )

    return {
        "versao_tabela": VERSAO_TABELA,
        "cnae": {
            "informado": cn["informado"],
            "normalizado": cn["normalizado"],
            "formato_valido": cn["valido"],
            "nivel": cn.get("nivel"),
            "divisao": divisao,
            "secao": sec,
            "setor_derivado": setor_derivado,
        },
        "ncm": {
            "informado": ncm,
            "digitos": ncm_norm or None,
            "formato_valido": cap is not None,
            "capitulo": cap,
        },
        "concordancia": concordancia,
        "regra": regra,
        "alertas": alertas,
    }


# ---------------------------------------------------------------------------
# CNAE de referência por caso-base TO (curadoria FILA-QMC-01).
# Códigos de subclasse conferidos na API CNAE/IBGE (2026-11-27); o ``setor``
# MVPS declarado no preset é comparado à faixa derivada da divisão.
# ---------------------------------------------------------------------------
PRESET_CNAE: Dict[str, Dict[str, Any]] = {
    "charque_bovino": {
        "cnae": "1013-9/01",
        "descricao": "Fabricação de produtos de carne",
    },
    "queijo_coalho": {
        "cnae": "1052-0/00",
        "descricao": "Fabricação de laticínios",
    },
    "polpa_frutas": {
        "cnae": "1031-7/00",
        "descricao": "Fabricação de conservas de frutas",
        "observacao": "Polpa de fruta congelada — CNAE usual de polpas/polpas congeladas; alternativa defensável: 1033-3/02 (sucos não concentrados).",
    },
    "farinha_mandioca": {
        "cnae": "1063-5/00",
        "descricao": "Fabricação de farinha de mandioca e derivados",
    },
    "mel_abelhas": {
        "cnae": "0159-8/01",
        "descricao": "Apicultura",
        "observacao": "Mel envasado pelo próprio produtor permanece na apicultura (div. 01); casas de beneficiamento autônomas → div. 10/46.",
        "setor_divergente_tolerado": "Preset declara setor INDUSTRIA pelo envasamento; a atividade-rainha (apiário) é agropecuária — divergência documentada, não erro.",
    },
    "piscicultura_tilapia": {
        "cnae": "0322-1/01",
        "descricao": "Criação de peixes em água doce",
    },
    "ceramica_tijolo": {
        "cnae": "2342-7/02",
        "descricao": "Fabricação de artefatos de cerâmica e barro cozido para uso na construção, exceto azulejos e pisos",
    },
    "capim_dourado_artesanato": {
        "cnae": "1629-3/02",
        "descricao": "Fabricação de artefatos diversos de cortiça, bambu, palha, vime e outros materiais trançados, exceto móveis",
        "observacao": "Cestaria de capim dourado trançado; biojoias → alternativa 3212-4/00.",
    },
    "bovinocultura_corte": {
        "cnae": "0151-2/01",
        "descricao": "Criação de bovinos para corte",
    },
    "energia_solar_rural": {
        "cnae": "4321-5/00",
        "descricao": "Instalação e manutenção elétrica",
        "observacao": "Integradora fotovoltaica é serviço especializado (div. 43); o NCM 8541 refere-se ao kit revendido/instalado — concordância informativa.",
    },
}


def resumo_preset(preset_id: str) -> Dict[str, Any]:
    """Bloco ``sanidade_cnae_ncm`` de um caso-base: CNAE de referência +
    veredito de concordância com o NCM curado (``PRESET_NCM``) e a faixa
    setorial declarada no preset."""
    from src.rtc_fonte import PRESET_NCM  # lazy: evita ciclo presets_to→sanidade

    ref = PRESET_CNAE.get(preset_id)
    ncm_ref = PRESET_NCM.get(preset_id) or {}
    if not ref:
        return {"presente": False}
    v = validar_cnae_ncm(ref["cnae"], ncm_ref.get("ncm"))
    return {
        "presente": True,
        "versao_tabela": VERSAO_TABELA,
        "cnae_referencia": ref,
        "ncm_referencia": ncm_ref.get("ncm"),
        "concordancia": v["concordancia"],
        "regra": v["regra"],
        "alertas": v["alertas"],
        "detalhe": v,
    }


def sanidade_presets() -> List[Dict[str, Any]]:
    """Varredura completa dos casos-base: CNAE válido, NCM de 8 dígitos,
    concordância CNAE×NCM e faixa setorial declarada × derivada."""
    from src.presets_to import PRESETS_TO  # lazy: presets_to importa este módulo

    out: List[Dict[str, Any]] = []
    for p in PRESETS_TO:
        pid = p.get("id") or ""
        ref = PRESET_CNAE.get(pid)
        ncm = (p.get("inputs") or {}).get("ncm_produto")
        setor_decl = str((p.get("inputs") or {}).get("setor") or "").upper()
        item: Dict[str, Any] = {"preset_id": pid, "cnae_referencia": ref, "ncm": ncm, "setor_declarado": setor_decl}
        if not ref:
            item.update({"valido": False, "motivo": "sem CNAE de referência curado"})
            out.append(item)
            continue
        v = validar_cnae_ncm(ref["cnae"], ncm)
        setor_deriv = v["cnae"]["setor_derivado"]
        divergente = bool(setor_deriv and setor_decl and setor_deriv != setor_decl)
        tolerada = divergente and bool(ref.get("setor_divergente_tolerado"))
        item.update({
            "valido": (
                v["cnae"]["formato_valido"]
                and v["ncm"]["formato_valido"]
                and v["concordancia"] in ("conforme", "informativo")
                and (not divergente or tolerada)
            ),
            "concordancia": v["concordancia"],
            "regra": v["regra"],
            "setor_derivado_cnae": setor_deriv,
            "setor_divergente": divergente,
            "setor_divergente_tolerado": tolerada,
            "justificativa_divergencia": ref.get("setor_divergente_tolerado") if tolerada else None,
            "alertas": v["alertas"],
        })
        out.append(item)
    return out
