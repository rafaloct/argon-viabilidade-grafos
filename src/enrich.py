"""Enriquecimento de inputs MVPS a partir do CNPJ via BrasilAPI.

Consulta pública https://brasilapi.com.br/api/cnpj/v1/{cnpj} — espelho da base
pública de CNPJ da Receita Federal — e mapeia os campos cadastrais para os
nós-raiz do MVPS, derivando o setor a partir do CNAE fiscal.

TRIB-2 (CNPJ autofill inteligente): além de razão social/município/setor, o
enriquecimento agora lê a flag ``opcao_pelo_simples`` da Receita para sugerir o
``regime_tributario`` efetivo e resolve o CNAE fiscal para uma cadeia produtiva
dos casos-base do Tocantins (``PRESETS_TO``), eliminando o fallback genérico de
coeficientes na Etapa 2 da Trilha — o produtor recebe o *modelo da própria
atividade* como ponto de partida, não números de outra cadeia.
"""

from __future__ import annotations
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

import httpx

from src import cnae_ncm_sanidade as _cnae_sanidade
from src.engine import detect_missing_human_inputs
from src.presets_to import PRESETS_TO, _PRESET_KEYWORDS

BRASILAPI_CNPJ_URL = "https://brasilapi.com.br/api/cnpj/v1/"
TIMEOUT_SECONDS = 10.0

_REGIMES_VALIDOS = ("legado", "lucro_real", "lucro_presumido", "simples_anexo_ii")


def cnae_to_setor(codigo: Any) -> str:
    """Mapeia os 2 primeiros dígitos do CNAE fiscal para o setor MVPS."""
    try:
        prefix = int(str(codigo).strip()[:2])
    except (TypeError, ValueError):
        return "SERVICOS"
    if prefix in (1, 2, 3):
        return "AGROPECUARIA"
    if 5 <= prefix <= 33:
        return "INDUSTRIA"
    if prefix in (45, 46, 47):
        return "COMERCIO"
    return "SERVICOS"


def _norm_txt(s: Any) -> str:
    txt = unicodedata.normalize("NFD", str(s or "").lower())
    return re.sub(r"\s+", " ", "".join(c for c in txt if unicodedata.category(c) != "Mn")).strip()


# CNAE fiscal (7 dígitos) → cadeia produtiva dos casos-base do Tocantins.
# Chave = prefixo do código CNAE 2.3 (grupo de 3 dígitos, classe de 4 ou
# subclasse de 7); o primeiro prefixo que casar vence — entradas mais longas
# vêm primeiro. Mapeamento conservador: só divisões cuja atividade corresponde
# inequivocamente à cadeia de um preset; casos fora do mapa caem no fallback
# por palavras-chave da descrição do CNAE.
_CADEIA_POR_CNAE: Tuple[Tuple[str, str], ...] = (
    ("0159801", "mel_abelhas"),        # subclasse CNAE 2.3: apicultura (0159802 = criação de animais de estimação)
    ("0151", "bovinocultura_corte"),   # classe: criação de bovinos
    ("1063", "farinha_mandioca"),      # classe: farinha de mandioca e derivados
    ("101", "charque_bovino"),         # grupo: abate + produtos de carne
    ("105", "queijo_coalho"),          # grupo: produtos lácteos
    ("103", "polpa_frutas"),           # grupo: conservas/sucos/polpas de frutas
    ("031", "piscicultura_tilapia"),   # grupo: aquicultura
    ("032", "piscicultura_tilapia"),   # grupo: pesca
    ("233", "ceramica_tijolo"),        # grupo: artefatos de cimento/concreto
    ("234", "ceramica_tijolo"),        # grupo: produtos cerâmicos
)


def cadeia_from_cnae(codigo: Any, descricao: Any = "") -> Optional[str]:
    """Resolve o CNAE fiscal para o id da cadeia produtiva (preset) mais próxima.

    1. Mapa explícito por prefixo do código (grupo/classe/subclasse CNAE 2.3);
    2. Fallback: palavras-chave na *descrição* do CNAE — as mesmas
       ``_PRESET_KEYWORDS`` usadas pela Trilha (JS) e por
       ``match_and_scale_preset_to_inputs``, com vitória da palavra mais longa.
    """
    digits = re.sub(r"\D", "", str(codigo or ""))
    for prefix, cadeia in _CADEIA_POR_CNAE:
        if digits.startswith(prefix):
            return cadeia
    desc = _norm_txt(descricao)
    best: Optional[str] = None
    best_len = 0
    if desc:
        for pid, kws in _PRESET_KEYWORDS:
            for kw in kws:
                k = _norm_txt(kw)
                if k and k in desc and len(k) > best_len:
                    best, best_len = pid, len(k)
    return best


def _format_cnae(codigo: Any) -> str:
    """1052000 → '1052-0/00' (formato de exibição CNAE 2.3)."""
    d = re.sub(r"\D", "", str(codigo or ""))
    if len(d) != 7:
        return ""
    return f"{d[:4]}-{d[4]}/{d[5:]}"


def _regime_sugerido(data: Dict[str, Any]) -> Optional[str]:
    """Flag Simples Nacional da Receita → ``regime_tributario`` do motor.

    - ``opcao_pelo_simples`` ou ``opcao_pelo_mei`` verdadeiro → ``simples_anexo_ii``
      (único modo Simples do motor; o anexo exato depende do CNAE — II é o
      típico da indústria/agroindústria, confirmar com o contador);
    - ``opcao_pelo_simples`` explicitamente falso → ``lucro_presumido``
      (modalidade mais comum de ME/EPP fora do Simples — sugestão revisável);
    - flag ausente (nunca optou / base sem informação) → ``None``: não inventa.
    """
    if data.get("opcao_pelo_simples") is True or data.get("opcao_pelo_mei") is True:
        return "simples_anexo_ii"
    if data.get("opcao_pelo_simples") is False:
        return "lucro_presumido"
    return None


def enrich_from_cnpj(cnpj_digits: str, client: Optional[httpx.Client] = None) -> Dict[str, Any]:
    """
    Busca dados cadastrais do CNPJ na BrasilAPI e retorna:

    - ``resolved``: campos do MVPS preenchidos (razao_social, municipio, uf,
      setor via CNAE, cnpj_ou_cpf, cnae_principal e — quando a Receita informa
      a opção pelo Simples — regime_tributario sugerido);
    - ``unresolved``: nós-raiz humanos que permanecem pendentes;
    - ``fonte``: origem dos dados;
    - ``cnae``: bloco do CNAE fiscal (código, formato oficial, descrição,
      setor e cadeia produtiva derivados);
    - ``simples``: flags brutas da Receita (opcao_pelo_simples/mei + datas);
    - ``empresa``: situação cadastral, porte, capital social, nome fantasia,
      matriz/filial e código IBGE do município;
    - ``sugestao``: cadeia produtiva + preset casos-base sugeridos pelo CNAE;
    - ``alertas``: inconsistências cadastrais relevantes ao crédito.

    Levanta ``ValueError`` para CNPJ inválido e ``httpx.HTTPError`` em falhas
    de rede/HTTP da BrasilAPI.
    """
    digits = re.sub(r"\D", "", cnpj_digits or "")
    if len(digits) != 14:
        raise ValueError("CNPJ deve ter 14 dígitos numéricos")

    owns_client = client is None
    http = client or httpx.Client(timeout=TIMEOUT_SECONDS)
    try:
        resp = http.get(f"{BRASILAPI_CNPJ_URL}{digits}")
        resp.raise_for_status()
        data = resp.json()
    finally:
        if owns_client:
            http.close()

    uf = str(data.get("uf") or "").strip().upper()
    setor = cnae_to_setor(data.get("cnae_fiscal"))
    cnae_fmt = _format_cnae(data.get("cnae_fiscal"))
    regime = _regime_sugerido(data)
    cadeia = cadeia_from_cnae(data.get("cnae_fiscal"), data.get("cnae_fiscal_descricao"))
    preset = next((p for p in PRESETS_TO if p.get("id") == cadeia), None) if cadeia else None

    resolved = {
        "cnpj_ou_cpf": digits,
        "razao_social": data.get("razao_social") or "",
        "municipio": data.get("municipio") or "",
        "uf": uf,
        "setor": setor,
        "cnae_principal": cnae_fmt,
        "regime_tributario": regime,
    }
    resolved = {k: v for k, v in resolved.items() if v not in ("", None)}

    unresolved = [
        m["node_id"]
        for m in detect_missing_human_inputs({"cnpj_ou_cpf": digits})
    ]

    situacao = str(data.get("descricao_situacao_cadastral") or "").strip()
    alertas: List[str] = []
    if situacao and situacao.upper() != "ATIVA":
        alertas.append(
            f"Situação cadastral na Receita: {situacao} — bancos só aceitam "
            "proposta de empresa ATIVA; regularize antes de protocolar."
        )
    if uf and uf != "TO":
        alertas.append(
            f"Empresa sediada em {uf} — a plataforma está calibrada para os 139 "
            "municípios do Tocantins; confira município e enquadramento do fundo."
        )

    sugestao = None
    if preset:
        sugestao = {
            "cadeia_id": cadeia,
            "preset_id": preset["id"],
            "preset_nome": preset.get("nome") or preset["id"],
            "produto": (preset.get("inputs") or {}).get("produto_principal"),
            "regime_tributario": regime,
            "cnae_descricao": data.get("cnae_fiscal_descricao") or "",
            # FILA-QMC-01: sanidade CNAE×NCM — valida o CNAE real da Receita
            # contra o NCM curado do caso-base sugerido (tabela versionada
            # CNAE 2.0 + PIA/PAC IBGE).
            "sanidade_cnae_ncm": _cnae_sanidade.validar_cnae_ncm(
                cnae_fmt or data.get("cnae_fiscal"),
                (preset.get("inputs") or {}).get("ncm_produto"),
            ),
        }

    return {
        "resolved": resolved,
        "unresolved": unresolved,
        "fonte": "brasilapi",
        "cnae": {
            "codigo": data.get("cnae_fiscal"),
            "codigo_formatado": cnae_fmt,
            "descricao": data.get("cnae_fiscal_descricao"),
            "setor_derivado": setor,
            "cadeia_derivada": cadeia,
        },
        "simples": {
            "opcao_pelo_simples": data.get("opcao_pelo_simples"),
            "data_opcao_pelo_simples": data.get("data_opcao_pelo_simples"),
            "opcao_pelo_mei": data.get("opcao_pelo_mei"),
        },
        "empresa": {
            "situacao_cadastral": situacao,
            "porte": data.get("descricao_porte") or data.get("porte"),
            "capital_social": data.get("capital_social"),
            "nome_fantasia": data.get("nome_fantasia") or "",
            "matriz_filial": data.get("descricao_identificador_matriz_filial")
            or data.get("descricao_matriz_filial"),
            "codigo_municipio_ibge": data.get("codigo_municipio_ibge"),
            "cnaes_secundarios": [
                {"codigo": c.get("codigo"), "descricao": c.get("descricao")}
                for c in (data.get("cnaes_secundarios") or [])
                if isinstance(c, dict)
            ],
        },
        "sugestao": sugestao,
        "alertas": alertas,
    }
