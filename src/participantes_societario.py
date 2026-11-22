"""Entidade & Validação Multi-Participantes, Árvore Societária, Capital Social,
Outorga Conjugal, Carta de Anuência e Contrato FIP_CONTROPER (GAP-06).

Fontes oficiais:
- ``obsidian-vault/Desenvolve TO/conhecimento/01-linhas-fomento-basa-elegibilidade.md §2.2``
  (Grupo Econômico obrigatório >= 10% do capital ou ingerência);
- ``obsidian-vault/Desenvolve TO/conhecimento/05-planilha-projeto-economico-e-roteiros-basa.md §1``
  (Carta Consulta BASA 2021 — Blocos 1, 2 e 3: Capital Social autorizado/subscrito/
  integralizado, Direção e Controle Societário, Árvore Societária do Grupo Econômico);
- ``obsidian-vault/Desenvolve TO/conhecimento/06-declaracoes-termos-comprovacao-e-dossie-spdoc.md §2``
  (Declaração Sócio-Administrador NP 438 Anexo 10, Carta de Anuência Anexo 12 com
  assinatura obrigatória do cônjuge, outorga conjugal);
- ``docs/design/MODELO-DADOS-OFICIAL-BASA.md §4.1 & §5.2``
  (``Frm_Participantes.frm``, ``DADOS_RURAL_PARTICIPANTES``, ``titularPrincipal``,
  ``demaisParticipantes[]``, ``proprietarios[]`` do contrato JSON ``FIP_CONTROPER``).

Invariante Golden Master:
- Defaults vazios (``participantes=[]``, ``grupo_economico=[]``, ``capital_social={}``)
  preservam bit a bit todos os cálculos financeiros do ``FinancialViabilityDAG``.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from src import legal

# Códigos oficiais de participação (Frm_Participantes.frm / PesquisaCodParticControper)
PAPEIS_CONTROPER_CODIGO: Dict[str, int] = {
    "TITULAR": 1,
    "CONJUGE": 2,
    "COEMITENTE": 3,
    "AVALISTA": 4,
    "GARANTIDOR": 5,
    "SOCIO_ADMINISTRADOR": 6,
    "SOCIO": 7,
    "PROPRIETARIO_IMOVEL": 8,
    "ASSISTENCIA_TECNICA": 9,
    "CONDOMINO": 10,
}

PAPEIS_LABEL_PT: Dict[str, str] = {
    "TITULAR": "Titular / Proponente Principal",
    "CONJUGE": "Cônjuge / Companheiro(a)",
    "COEMITENTE": "Coemitente",
    "AVALISTA": "Avalista",
    "GARANTIDOR": "Interveniente Garantidor",
    "SOCIO_ADMINISTRADOR": "Sócio-Administrador",
    "SOCIO": "Sócio / Acionista",
    "PROPRIETARIO_IMOVEL": "Proprietário do Imóvel (Anuente)",
    "ASSISTENCIA_TECNICA": "Assistência Técnica / Projetista",
    "CONDOMINO": "Condômino / Parceiro Rural",
}

_PAPEL_ALIASES: Dict[str, str] = {
    "titular": "TITULAR",
    "proponente": "TITULAR",
    "titular_principal": "TITULAR",
    "conjuge": "CONJUGE",
    "companheiro": "CONJUGE",
    "companheira": "CONJUGE",
    "esposa": "CONJUGE",
    "marido": "CONJUGE",
    "coemitente": "COEMITENTE",
    "co_emitente": "COEMITENTE",
    "avalista": "AVALISTA",
    "garantidor": "GARANTIDOR",
    "interveniente": "GARANTIDOR",
    "interveniente_garantidor": "GARANTIDOR",
    "fiador": "AVALISTA",
    "socio_administrador": "SOCIO_ADMINISTRADOR",
    "socio administrador": "SOCIO_ADMINISTRADOR",
    "socio-administrador": "SOCIO_ADMINISTRADOR",
    "socio_adm": "SOCIO_ADMINISTRADOR",
    "socio-adm": "SOCIO_ADMINISTRADOR",
    "administrador": "SOCIO_ADMINISTRADOR",
    "dirigente": "SOCIO_ADMINISTRADOR",
    "socio": "SOCIO",
    "acionista": "SOCIO",
    "cotista": "SOCIO",
    "proprietario_imovel": "PROPRIETARIO_IMOVEL",
    "proprietario": "PROPRIETARIO_IMOVEL",
    "proprietario-imovel": "PROPRIETARIO_IMOVEL",
    "anuente": "PROPRIETARIO_IMOVEL",
    "arrendador": "PROPRIETARIO_IMOVEL",
    "assistencia_tecnica": "ASSISTENCIA_TECNICA",
    "projetista": "ASSISTENCIA_TECNICA",
    "responsavel_tecnico": "ASSISTENCIA_TECNICA",
    "condomino": "CONDOMINO",
    "parceiro": "CONDOMINO",
}

_ESTADO_CIVIL_ALIASES: Dict[str, str] = {
    "solteiro": "SOLTEIRO",
    "solteira": "SOLTEIRO",
    "casado": "CASADO",
    "casada": "CASADO",
    "uniao_estavel": "UNIAO_ESTAVEL",
    "uniao estavel": "UNIAO_ESTAVEL",
    "divorciado": "DIVORCIADO",
    "divorciada": "DIVORCIADO",
    "separado": "SEPARADO",
    "separada": "SEPARADO",
    "viuvo": "VIUVO",
    "viuva": "VIUVO",
}

_REGIME_BENS_ALIASES: Dict[str, str] = {
    "comunhao_parcial": "COMUNHAO_PARCIAL",
    "comunhao parcial": "COMUNHAO_PARCIAL",
    "comunhao parcial de bens": "COMUNHAO_PARCIAL",
    "comunhao_universal": "COMUNHAO_UNIVERSAL",
    "comunhao universal": "COMUNHAO_UNIVERSAL",
    "comunhao universal de bens": "COMUNHAO_UNIVERSAL",
    "separacao_total": "SEPARACAO_TOTAL",
    "separacao total": "SEPARACAO_TOTAL",
    "separacao absoluta": "SEPARACAO_TOTAL",
    "separacao de bens": "SEPARACAO_TOTAL",
    "separacao convencional": "SEPARACAO_TOTAL",
    "participacao_final_aquestos": "PARTICIPACAO_FINAL_AQUESTOS",
    "participacao final nos aquestos": "PARTICIPACAO_FINAL_AQUESTOS",
}

PAPEIS_EXIGEM_OUTORGA_CONJUGAL = frozenset({
    "AVALISTA",
    "GARANTIDOR",
    "COEMITENTE",
    "PROPRIETARIO_IMOVEL",
})

ESTADOS_CIVIS_COM_CONJUGE = frozenset({"CASADO", "UNIAO_ESTAVEL"})

FONTE_NORMATIVA_SOCIETARIO = (
    "Roteiro Carta Consulta BASA (2021) — Blocos 1, 2 e 3 (conhecimento/05 §1); "
    "Enquadramento de Grupo Econômico >= 10% ou ingerência (conhecimento/01 §2.2); "
    "NP 438 Anexo 10 (Sócio-Administrador), Anexo 12 (Carta de Anuência c/ assinatura do cônjuge), "
    "Art. 1.647 Código Civil (outorga conjugal) e contrato JSON FIP_CONTROPER (MODELO-DADOS §4.1/§5.2)."
)


def _norm_ascii(value: Any) -> str:
    txt = unicodedata.normalize("NFKD", str(value or ""))
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return " ".join(txt.strip().lower().replace("-", " ").split())


def _only_digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or isinstance(val, bool):
        return default
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(val) else default
    txt = str(val).strip().replace("R$", "").replace("%", "").strip()
    if not txt:
        return default
    if "," in txt and "." in txt:
        if txt.rfind(",") > txt.rfind("."):
            txt = txt.replace(".", "").replace(",", ".")
        else:
            txt = txt.replace(",", "")
    elif "," in txt:
        txt = txt.replace(",", ".")
    try:
        out = float(txt)
        return out if math.isfinite(out) else default
    except ValueError:
        return default


def _to_optional_float(val: Any) -> Optional[float]:
    if val is None or val == "" or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val) if math.isfinite(val) else None
    txt = str(val).strip().replace("R$", "").replace("%", "").strip()
    if not txt:
        return None
    return _to_float(txt, 0.0)


def _to_optional_bool(val: Any) -> Optional[bool]:
    if val is None or val == "":
        return None
    if isinstance(val, bool):
        return val
    tok = _norm_ascii(val)
    if tok in ("true", "1", "sim", "s", "yes", "ok", "obtida", "assinada"):
        return True
    if tok in ("false", "0", "nao", "n", "no", "pendente", "ausente"):
        return False
    return None


def _get_attr(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def normalizar_papel(papel: Any) -> str:
    raw = papel.value if hasattr(papel, "value") else papel
    tok = _norm_ascii(raw)
    if not tok:
        return "SOCIO"
    return _PAPEL_ALIASES.get(tok) or _PAPEL_ALIASES.get(tok.replace(" ", "_")) or "SOCIO"


def normalizar_estado_civil(estado: Any) -> Optional[str]:
    raw = estado.value if hasattr(estado, "value") else estado
    tok = _norm_ascii(raw)
    if not tok:
        return None
    return _ESTADO_CIVIL_ALIASES.get(tok) or _ESTADO_CIVIL_ALIASES.get(tok.replace(" ", "_")) or tok.upper()


def normalizar_regime_bens(regime: Any) -> Optional[str]:
    raw = regime.value if hasattr(regime, "value") else regime
    tok = _norm_ascii(raw)
    if not tok:
        return None
    return _REGIME_BENS_ALIASES.get(tok) or _REGIME_BENS_ALIASES.get(tok.replace(" ", "_")) or tok.upper()


def _item_to_dict(item: Any) -> Dict[str, Any]:
    if isinstance(item, dict):
        return dict(item)
    if hasattr(item, "model_dump"):
        return item.model_dump()
    if hasattr(item, "dict"):
        return item.dict()
    return {}


def normalizar_participante(raw: Any, idx: int = 0) -> Dict[str, Any]:
    """Normaliza um registro de participante (titular, sócio, cônjuge, avalista, anuente)."""
    d = _item_to_dict(raw)
    papel = normalizar_papel(d.get("papel") or d.get("tipo_participacao"))
    cpf_cnpj = str(d.get("cpf_cnpj") or d.get("cpf") or d.get("cnpj") or "").strip()
    digits = _only_digits(cpf_cnpj)
    tipo_pessoa = str(d.get("tipo_pessoa") or "").strip().upper()
    if tipo_pessoa not in ("PF", "PJ"):
        tipo_pessoa = "PJ" if len(digits) == 14 else "PF"

    estado_civil = normalizar_estado_civil(d.get("estado_civil"))
    regime_bens = normalizar_regime_bens(d.get("regime_bens"))
    conjuge_nome = str(d.get("conjuge_nome") or "").strip() or None
    conjuge_cpf = str(d.get("conjuge_cpf") or "").strip() or None

    outorga_obtida = _to_optional_bool(d.get("outorga_conjugal_obtida"))
    carta_anuencia_assinada = _to_optional_bool(
        d.get("carta_anuencia_assinada")
        if d.get("carta_anuencia_assinada") is not None
        else d.get("carta_anuencia_terceiros")
    )
    nao_servidor_federal = _to_optional_bool(d.get("nao_servidor_federal"))

    part_pct = _to_optional_float(
        d.get("participacao_pct") if d.get("participacao_pct") is not None else d.get("pct_participacao")
    )
    part_rs = _to_optional_float(
        d.get("participacao_rs") if d.get("participacao_rs") is not None else d.get("valor_participacao_rs")
    )

    exige_outorga = (
        tipo_pessoa == "PF"
        and papel in PAPEIS_EXIGEM_OUTORGA_CONJUGAL
        and estado_civil in ESTADOS_CIVIS_COM_CONJUGE
        and regime_bens != "SEPARACAO_TOTAL"
    )

    cod_controper = d.get("codigo_tipo_participacao_controper")
    if cod_controper is None:
        cod_controper = PAPEIS_CONTROPER_CODIGO.get(papel, 7)

    id_pessoa_raw = d.get("id_pessoa_basa") or d.get("idPessoa")
    try:
        id_pessoa_basa = int(id_pessoa_raw) if id_pessoa_raw is not None else (100000 + idx + 1)
    except (TypeError, ValueError):
        id_pessoa_basa = 100000 + idx + 1

    imoveis_raw = d.get("imoveis")
    imoveis = [dict(im) for im in imoveis_raw if isinstance(im, dict)] if isinstance(imoveis_raw, list) else []

    return {
        "cpf_cnpj": cpf_cnpj,
        "cpf_cnpj_digits": digits,
        "nome": str(d.get("nome") or d.get("razao_social") or f"Participante #{idx + 1}").strip(),
        "tipo_pessoa": tipo_pessoa,
        "papel": papel,
        "papel_label": PAPEIS_LABEL_PT.get(papel, papel),
        "cargo_funcao": str(d.get("cargo_funcao") or d.get("cargo") or "").strip() or None,
        "telefone": str(d.get("telefone") or "").strip() or None,
        "email": str(d.get("email") or "").strip() or None,
        "participacao_pct": round(part_pct, 4) if part_pct is not None else None,
        "participacao_rs": round(part_rs, 2) if part_rs is not None else None,
        "estado_civil": estado_civil,
        "regime_bens": regime_bens,
        "conjuge_nome": conjuge_nome,
        "conjuge_cpf": conjuge_cpf,
        "conjuge_de_cpf_cnpj": str(d.get("conjuge_de_cpf_cnpj") or "").strip() or None,
        "exige_outorga_conjugal": exige_outorga,
        "outorga_conjugal_obtida": outorga_obtida,
        "carta_anuencia_assinada": carta_anuencia_assinada,
        "imovel_terceiros": bool(d.get("imovel_terceiros")) or (papel == "PROPRIETARIO_IMOVEL"),
        "registro_cartorio_ok": _to_optional_bool(d.get("registro_cartorio_ok")),
        "nao_servidor_federal": nao_servidor_federal,
        "endividamento_autorizado": _to_optional_bool(d.get("endividamento_autorizado")),
        "codigo_agencia_conta": d.get("codigo_agencia_conta"),
        "numero_conta_corrente": d.get("numero_conta_corrente"),
        "debito_automatico": _to_optional_bool(d.get("debito_automatico")),
        "numero_dap_caf": str(d.get("numero_dap_caf") or d.get("numeroDap") or "").strip() or None,
        "codigo_tipo_beneficiario_sicor": d.get("codigo_tipo_beneficiario_sicor"),
        "id_pessoa_basa": id_pessoa_basa,
        "codigo_tipo_participacao_controper": int(cod_controper),
        "imoveis": imoveis,
    }


def merge_grupo_economico(
    grupo_economico: Optional[List[Any]] = None,
    empresas_grupo_economico: Optional[List[Any]] = None,
) -> List[Dict[str, Any]]:
    """Mescla ``grupo_economico[]`` e ``empresas_grupo_economico[]`` sem duplicar por CNPJ/nome."""
    combinado: List[Dict[str, Any]] = []
    vistos: set[str] = set()
    for raw in list(empresas_grupo_economico or []) + list(grupo_economico or []):
        d = _item_to_dict(raw)
        if not d:
            continue
        cnpj = str(d.get("cnpj") or d.get("cnpj_ou_cpf") or "").strip()
        nome = str(d.get("razao_social") or d.get("nome") or "").strip()
        chave = _only_digits(cnpj) or _norm_ascii(nome)
        if chave and chave in vistos:
            continue
        if chave:
            vistos.add(chave)
        pct = _to_float(d.get("pct_participacao"), 0.0)
        ingerencia = bool(d.get("ingerencia") or d.get("ingerencia_bool") or False)
        rob = max(0.0, _to_float(d.get("rob_anual_rs") or d.get("rob_rs"), 0.0))
        combinado.append(
            {
                "cnpj": cnpj,
                "razao_social": nome or f"Empresa Grupo #{len(combinado) + 1}",
                "pct_participacao": round(pct, 2),
                "ingerencia": ingerencia,
                "rob_anual_rs": round(rob, 2),
                "vinculo_societario": str(d.get("vinculo_societario") or "").strip() or None,
                "participantes_vinculados": d.get("participantes_vinculados") or [],
            }
        )
    return combinado


def avaliar_capital_social(
    inp: Any,
    financiamento_rs: float = 0.0,
) -> Dict[str, Any]:
    """Consolida e valida o Capital Social (autorizado / subscrito / integralizado — Bloco 1)."""
    cap_raw = _item_to_dict(_get_attr(inp, "capital_social", None))
    cap_int_legacy = _to_optional_float(_get_attr(inp, "capital_social_integralizado_rs", None))

    autorizado = _to_optional_float(cap_raw.get("autorizado_rs") or cap_raw.get("capital_social_autorizado_rs"))
    subscrito = _to_optional_float(cap_raw.get("subscrito_rs") or cap_raw.get("capital_social_subscrito_rs"))
    integralizado = _to_optional_float(
        cap_raw.get("integralizado_rs")
        if cap_raw.get("integralizado_rs") is not None
        else cap_raw.get("capital_social_integralizado_rs")
    )
    if integralizado is None:
        integralizado = cap_int_legacy

    tipo_part = str(cap_raw.get("tipo_participacao") or "").strip() or None
    qtd_quotas = _to_optional_float(cap_raw.get("quantidade_quotas_acoes") or cap_raw.get("quotas"))
    val_unit = _to_optional_float(cap_raw.get("valor_unitario_rs"))
    a_integralizar = (
        round(max(0.0, subscrito - (integralizado or 0.0)), 2)
        if subscrito is not None
        else None
    )

    alertas: List[str] = []
    if integralizado is not None and subscrito is not None and integralizado > subscrito + 0.01:
        alertas.append(
            f"Capital social integralizado (R$ {integralizado:,.2f}) maior que o subscrito (R$ {subscrito:,.2f})."
        )
    if subscrito is not None and autorizado is not None and autorizado > 0 and subscrito > autorizado + 0.01:
        alertas.append(
            f"Capital social subscrito (R$ {subscrito:,.2f}) excede o capital autorizado (R$ {autorizado:,.2f})."
        )

    cobertura_endiv_pct: Optional[float] = None
    if integralizado is not None and financiamento_rs > 0.01:
        cobertura_endiv_pct = round((integralizado / financiamento_rs) * 100.0, 2)

    informado = any(v is not None for v in (autorizado, subscrito, integralizado, tipo_part, qtd_quotas))
    return {
        "informado": informado,
        "autorizado_rs": round(autorizado, 2) if autorizado is not None else None,
        "subscrito_rs": round(subscrito, 2) if subscrito is not None else None,
        "integralizado_rs": round(integralizado, 2) if integralizado is not None else None,
        "a_integralizar_rs": a_integralizar,
        "tipo_participacao": tipo_part,
        "quantidade_quotas_acoes": qtd_quotas,
        "valor_unitario_rs": round(val_unit, 4) if val_unit is not None else None,
        "cobertura_endividamento_pct": cobertura_endiv_pct,
        "atende_piso_checkup_30pct": (
            (cobertura_endiv_pct >= 30.0) if cobertura_endiv_pct is not None else None
        ),
        "alertas": alertas,
    }


def _garantias_de_terceiros_itens(inp: Any) -> List[Dict[str, Any]]:
    raw = _get_attr(inp, "garantias_estruturadas", None) or []
    out: List[Dict[str, Any]] = []
    for g in raw:
        gd = _item_to_dict(g)
        if gd and (gd.get("de_terceiros") or gd.get("carta_anuencia_terceiros") is not None):
            out.append(gd)
    return out


def avaliar_estrutura_societaria(
    inp: Any,
    result: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Avalia multi-participantes, árvore societária, capital social, outorga conjugal,
    Carta de Anuência (Anexo 12) e bloco FIP_CONTROPER (GAP-06)."""
    res = dict(result) if isinstance(result, dict) else {}
    usos = res.get("usos_e_fontes") or {}
    proj_anual = res.get("projecao_anual") or {}
    fin_rs = _to_float(usos.get("financiamento_fomento_rs"), 0.0)
    rob_ano1 = _to_float((proj_anual.get("rob_rs") or [0.0])[0] if proj_anual.get("rob_rs") else 0.0, 0.0)

    raw_parts = _get_attr(inp, "participantes", None) or []
    participantes = [normalizar_participante(p, idx) for idx, p in enumerate(raw_parts)]

    conjuge_cpfs_cadastrados = {
        p["conjuge_de_cpf_cnpj"]
        for p in participantes
        if p["papel"] == "CONJUGE" and p.get("conjuge_de_cpf_cnpj")
    }
    tem_conjuge_no_array = any(p["papel"] == "CONJUGE" for p in participantes)

    # 1. Capital Social (Bloco 1)
    capital_social = avaliar_capital_social(inp, financiamento_rs=fin_rs)

    # 2. Grupo Econômico (Bloco 3 + GAP-04)
    grupo_merged = merge_grupo_economico(
        _get_attr(inp, "grupo_economico", None),
        _get_attr(inp, "empresas_grupo_economico", None),
    )
    rob_grupo_inf = _to_optional_float(_get_attr(inp, "rob_grupo_economico_rs", None))
    grupo_calc = legal.calcular_rob_grupo_economico(
        rob_proponente_rs=rob_ano1,
        rob_grupo_economico_rs=rob_grupo_inf,
        empresas_grupo_economico=grupo_merged,
    )

    # 3. Verificações societárias, Outorga Conjugal, Carta de Anuência e NP 438 Anexo 10
    bloqueios: List[str] = []
    pendencias: List[str] = []
    alertas: List[str] = list(capital_social["alertas"])

    # Soma de quotas/ações dos sócios
    socios_direcao = [
        p for p in participantes if p["papel"] in ("TITULAR", "SOCIO_ADMINISTRADOR", "SOCIO")
    ]
    pcts_informados = [p["participacao_pct"] for p in socios_direcao if p["participacao_pct"] is not None]
    soma_participacao_pct = round(sum(pcts_informados), 2) if pcts_informados else None
    if soma_participacao_pct is not None and (soma_participacao_pct > 100.01 or (len(pcts_informados) >= 1 and soma_participacao_pct < 99.9)):
        alertas.append(
            f"Soma das participações societárias informadas ({soma_participacao_pct:.2f}%) diverge de 100%."
        )

    # Outorga conjugal para avalistas, garantidores, coemitentes e proprietários de imóvel
    outorgas_conjugais: List[Dict[str, Any]] = []
    for p in participantes:
        if p["papel"] not in PAPEIS_EXIGEM_OUTORGA_CONJUGAL or p["tipo_pessoa"] != "PF":
            continue
        ec = p["estado_civil"]
        rb = p["regime_bens"]
        conj_cadastrado = bool(
            p["conjuge_nome"]
            or p["conjuge_cpf"]
            or (p["cpf_cnpj"] and p["cpf_cnpj"] in conjuge_cpfs_cadastrados)
            or tem_conjuge_no_array
        )
        if ec in ESTADOS_CIVIS_COM_CONJUGE and rb != "SEPARACAO_TOTAL":
            exige = True
            obtida = p["outorga_conjugal_obtida"]
            if obtida is False:
                status_out = "BLOQUEADO_SEM_OUTORGA"
                bloqueios.append(
                    f"{p['papel_label']} '{p['nome']}' ({ec}, regime {rb or 'não informado'}) "
                    "sem outorga conjugal obrigatória (Art. 1.647 CC / BASA)."
                )
            elif obtida is True:
                status_out = "CONFORME"
                if not conj_cadastrado:
                    alertas.append(
                        f"Outorga conjugal marcada como obtida para '{p['nome']}', mas dados do cônjuge não foram cadastrados."
                    )
            else:
                status_out = "PENDENTE_ASSINATURA" if conj_cadastrado else "PENDENTE_CONJUGE_E_OUTORGA"
                pendencias.append(
                    f"Colher outorga conjugal obrigatória do cônjuge de {p['papel_label']} '{p['nome']}' "
                    f"({ec}, regime {rb or 'comunhão/não informado'})."
                )
        elif ec is None and p["papel"] in ("AVALISTA", "PROPRIETARIO_IMOVEL"):
            exige = None
            obtida = p["outorga_conjugal_obtida"]
            status_out = "CONFORME" if obtida is True else "VERIFICAR_ESTADO_CIVIL"
            if obtida is False:
                status_out = "BLOQUEADO_SEM_OUTORGA"
                bloqueios.append(
                    f"{p['papel_label']} '{p['nome']}' com outorga conjugal pendente/negada."
                )
            elif obtida is None:
                pendencias.append(
                    f"Informar estado civil/regime de bens de {p['papel_label']} '{p['nome']}' para aferir exigência de outorga conjugal."
                )
        else:
            exige = False
            obtida = True
            status_out = "DISPENSADA"

        outorgas_conjugais.append(
            {
                "nome": p["nome"],
                "cpf_cnpj": p["cpf_cnpj"],
                "papel": p["papel"],
                "estado_civil": ec,
                "regime_bens": rb,
                "exige_outorga": exige,
                "conjuge_cadastrado": conj_cadastrado,
                "outorga_conjugal_obtida": obtida,
                "status": status_out,
            }
        )

    # Carta de Anuência (Anexo 12 — imóvel de terceiros + assinatura obrigatória do cônjuge do anuente)
    anuentes = [p for p in participantes if p["papel"] == "PROPRIETARIO_IMOVEL" or p.get("imovel_terceiros")]
    garantias_terceiros = _garantias_de_terceiros_itens(inp)
    exige_carta_anuencia = bool(anuentes or garantias_terceiros)
    itens_anuencia: List[Dict[str, Any]] = []

    for p in anuentes:
        assinada = p["carta_anuencia_assinada"]
        precisa_conj = p["exige_outorga_conjugal"]
        out_conj = p["outorga_conjugal_obtida"]
        reg_ok = p["registro_cartorio_ok"]
        conj_ok = (out_conj is True) if precisa_conj else (out_conj is not False)
        conforme = (assinada is True) and conj_ok
        if assinada is False:
            bloqueios.append(
                f"Carta de Anuência (Anexo 12) recusada/não assinada pelo proprietário anuente '{p['nome']}'."
            )
        elif assinada is None:
            pendencias.append(
                f"Anexar Carta de Anuência (Anexo 12 BASA) assinada por '{p['nome']}' e registrada em cartório."
            )
        if precisa_conj and out_conj is False:
            bloqueios.append(
                f"Carta de Anuência (Anexo 12) de '{p['nome']}' inválida sem assinatura do cônjuge (outorga conjugal)."
            )
        elif precisa_conj and out_conj is None:
            pendencias.append(
                f"Colher assinatura obrigatória do cônjuge de '{p['nome']}' na Carta de Anuência (Anexo 12)."
            )
        if reg_ok is False:
            alertas.append(
                f"Contrato/Carta de Anuência de '{p['nome']}' ainda sem registro em cartório (prazo deve >= vigência do financiamento)."
            )
        itens_anuencia.append(
            {
                "origem": "participante",
                "nome": p["nome"],
                "cpf_cnpj": p["cpf_cnpj"],
                "carta_anuencia_assinada": assinada,
                "outorga_conjugal_obtida": out_conj,
                "exige_assinatura_conjuge": precisa_conj,
                "registro_cartorio_ok": reg_ok,
                "conforme": conforme,
            }
        )

    for g in garantias_terceiros:
        desc = str(g.get("descricao") or g.get("description") or "Imóvel de terceiros")
        assinada = _to_optional_bool(g.get("carta_anuencia_terceiros"))
        out_conj = _to_optional_bool(g.get("outorga_conjugal_obtida"))
        if assinada is False:
            bloqueios.append(f"Garantia de terceiros '{desc}' sem Carta de Anuência (Anexo 12 BASA).")
        elif assinada is None:
            pendencias.append(f"Confirmar Carta de Anuência (Anexo 12) da garantia de terceiros '{desc}'.")
        if out_conj is False:
            bloqueios.append(f"Garantia de terceiros '{desc}' sem assinatura do cônjuge na Carta de Anuência.")
        itens_anuencia.append(
            {
                "origem": "garantia_estruturada",
                "nome": desc,
                "cpf_cnpj": g.get("titular_cpf_cnpj"),
                "carta_anuencia_assinada": assinada,
                "outorga_conjugal_obtida": out_conj,
                "exige_assinatura_conjuge": out_conj is False or out_conj is True,
                "registro_cartorio_ok": None,
                "conforme": (assinada is True) and (out_conj is not False),
            }
        )

    carta_anuencia = {
        "aplicavel": exige_carta_anuencia,
        "conforme": all(it["conforme"] for it in itens_anuencia) if exige_carta_anuencia else True,
        "itens": itens_anuencia,
        "base_legal": "Carta de Anuência — Anexo 12 BASA (conhecimento/06 §2: assinatura obrigatória do cônjuge + registro em cartório)",
    }

    # Declaração de Sócio-Administrador Não Servidor Federal (NP 438 — Anexo 10)
    programa = str(_get_attr(inp, "programa_fomento", "FNO") or "FNO").upper()
    socios_adm = [p for p in participantes if p["papel"] == "SOCIO_ADMINISTRADOR"]
    declaracao_nao_servidor: List[Dict[str, Any]] = []
    for p in socios_adm:
        st = p["nao_servidor_federal"]
        if st is False and "FNO" in programa:
            bloqueios.append(
                f"Sócio-administrador '{p['nome']}' declarou vínculo como servidor público federal — vedado no FNO (NP 438 Anexo 10)."
            )
        elif st is None and "FNO" in programa:
            pendencias.append(
                f"Colher Declaração de Não Servidor Público Federal (NP 438 Anexo 10) do sócio-administrador '{p['nome']}'."
            )
        declaracao_nao_servidor.append(
            {
                "nome": p["nome"],
                "cpf_cnpj": p["cpf_cnpj"],
                "nao_servidor_federal": st,
                "conforme": st is True,
            }
        )

    # Identificação & Bloco 1 / 13 adicionais
    dados_bancarios = _item_to_dict(_get_attr(inp, "dados_bancarios", None))
    rating_externo = _item_to_dict(_get_attr(inp, "rating_externo", None))
    identificacao_complementar = {
        "data_constituicao": _get_attr(inp, "data_constituicao", None),
        "telefone_contato": _get_attr(inp, "telefone_contato", None),
        "lucro_liquido_atual_rs": _to_optional_float(_get_attr(inp, "lucro_liquido_atual_rs", None)),
        "patrimonio_liquido_atual_rs": _to_optional_float(_get_attr(inp, "patrimonio_liquido_atual_rs", None)),
        "rating_externo": rating_externo if rating_externo else None,
        "dados_bancarios": dados_bancarios if dados_bancarios else None,
    }

    # Bloco FIP_CONTROPER (titularPrincipal + demaisParticipantes[] + proprietarios[])
    fip_controper = build_fip_controper_participantes(inp, participantes=participantes)

    ativo = bool(
        participantes
        or grupo_merged
        or capital_social["informado"]
        or any(v is not None for v in identificacao_complementar.values())
        or bool(garantias_terceiros)
    )

    return {
        "ativo": ativo,
        "identificacao_complementar": identificacao_complementar,
        "capital_social": capital_social,
        "participantes": participantes,
        "qtd_participantes": len(participantes),
        "direcao_e_socios": socios_direcao,
        "soma_participacao_societaria_pct": soma_participacao_pct,
        "avalistas": [p for p in participantes if p["papel"] == "AVALISTA"],
        "conjuges": [p for p in participantes if p["papel"] == "CONJUGE"],
        "grupo_economico": {
            "empresas": grupo_merged,
            "qtd_empresas": len(grupo_merged),
            **grupo_calc,
        },
        "outorga_conjugal": {
            "itens": outorgas_conjugais,
            "exige_alguma": any(bool(o.get("exige_outorga")) for o in outorgas_conjugais),
            "todas_conformes": all(o["status"] in ("CONFORME", "DISPENSADA") for o in outorgas_conjugais),
        },
        "carta_anuencia": carta_anuencia,
        "declaracao_nao_servidor_federal": declaracao_nao_servidor,
        "fip_controper_participantes": fip_controper,
        "bloqueios": bloqueios,
        "pendencias": pendencias,
        "alertas": alertas,
        "apto_protocolo_societario": len(bloqueios) == 0,
        "fonte_normativa": FONTE_NORMATIVA_SOCIETARIO,
    }


def build_fip_controper_participantes(
    inp: Any,
    participantes: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Monta os blocos oficiais ``titularPrincipal``, ``proprietarios[]`` e
    ``demaisParticipantes[]`` compatíveis com ``json_FIP_CONTROPER_modelo_03/04.json``."""
    parts = participantes if participantes is not None else [
        normalizar_participante(p, idx)
        for idx, p in enumerate(_get_attr(inp, "participantes", None) or [])
    ]
    dados_banc = _item_to_dict(_get_attr(inp, "dados_bancarios", None))

    titular = next((p for p in parts if p["papel"] == "TITULAR"), None)
    if titular is None and parts:
        # Se há sócio-administrador sem titular explícito, proponente CNPJ continua sendo o titularPrincipal
        titular_fallback_nome = str(_get_attr(inp, "razao_social", "") or "")
    else:
        titular_fallback_nome = ""

    def _to_int_or_zero(v: Any, default: int = 0) -> int:
        if v is None or v == "":
            return default
        digits = _only_digits(v)
        if not digits:
            return default
        try:
            return int(digits)
        except ValueError:
            return default

    id_pessoa_titular = (
        int(titular["id_pessoa_basa"])
        if titular and titular.get("id_pessoa_basa") is not None
        else _to_int_or_zero(dados_banc.get("id_pessoa_basa"), 100001)
    )
    cod_sicor = (
        titular.get("codigo_tipo_beneficiario_sicor")
        if titular and titular.get("codigo_tipo_beneficiario_sicor") is not None
        else dados_banc.get("codigo_tipo_beneficiario_sicor", 1)
    )
    numero_dap = (
        (titular.get("numero_dap_caf") if titular else None)
        or dados_banc.get("numero_dap_caf")
        or ""
    )
    debito_auto = (
        titular["debito_automatico"]
        if titular and titular.get("debito_automatico") is not None
        else bool(dados_banc.get("debito_automatico", True))
    )
    cod_agencia = _to_int_or_zero(
        (titular.get("codigo_agencia_conta") if titular else None)
        or dados_banc.get("codigo_agencia_conta")
        or dados_banc.get("codigo_agencia"),
        0,
    )
    conta_corrente = _to_int_or_zero(
        (titular.get("numero_conta_corrente") if titular else None)
        or dados_banc.get("numero_conta_corrente")
        or dados_banc.get("conta_corrente"),
        0,
    )

    titular_principal = {
        "idPessoa": id_pessoa_titular,
        "codigoTipoBeneficiarioSicor": int(cod_sicor or 1),
        "numeroDap": str(numero_dap),
        "debitoAutomatico": bool(debito_auto),
        "codigoAgenciaConta": cod_agencia,
        "numeroContaCorrente": conta_corrente,
    }

    demais: List[Dict[str, Any]] = []
    proprietarios: List[Dict[str, Any]] = []
    for p in parts:
        if titular is not None and p is titular:
            continue
        demais.append(
            {
                "idPessoa": int(p["id_pessoa_basa"]),
                "codigoTipoParticipacao": int(p["codigo_tipo_participacao_controper"]),
            }
        )
        if p["papel"] == "PROPRIETARIO_IMOVEL" or p.get("imoveis"):
            imoveis_fip = []
            for im in (p.get("imoveis") or []):
                imoveis_fip.append(
                    {
                        "numeroCar": str(im.get("numeroCar") or im.get("numero_car") or ""),
                        "numeroCib": _to_int_or_zero(im.get("numeroCib") or im.get("numero_cib"), 0),
                        "numeroSncr": _to_int_or_zero(im.get("numeroSncr") or im.get("numero_sncr"), 0),
                        "outorgaAgua": _to_int_or_zero(im.get("outorgaAgua") or im.get("outorga_agua"), 0),
                        "percPreservacao": _to_float(im.get("percPreservacao") or im.get("perc_preservacao"), 0.0),
                    }
                )
            proprietarios.append(
                {
                    "idPessoa": int(p["id_pessoa_basa"]),
                    "imoveis": imoveis_fip,
                }
            )

    if not proprietarios and titular and titular.get("imoveis"):
        proprietarios.append(
            {
                "idPessoa": id_pessoa_titular,
                "imoveis": [
                    {
                        "numeroCar": str(im.get("numeroCar") or im.get("numero_car") or ""),
                        "numeroCib": _to_int_or_zero(im.get("numeroCib") or im.get("numero_cib"), 0),
                        "numeroSncr": _to_int_or_zero(im.get("numeroSncr") or im.get("numero_sncr"), 0),
                        "outorgaAgua": _to_int_or_zero(im.get("outorgaAgua") or im.get("outorga_agua"), 0),
                        "percPreservacao": _to_float(im.get("percPreservacao") or im.get("perc_preservacao"), 0.0),
                    }
                    for im in titular["imoveis"]
                ],
            }
        )

    return {
        "titularPrincipal": titular_principal,
        "proprietarios": proprietarios,
        "demaisParticipantes": demais,
        "_titular_nome_referencia": (titular["nome"] if titular else titular_fallback_nome),
    }
