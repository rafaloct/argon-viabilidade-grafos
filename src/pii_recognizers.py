"""Reconhecedores de padrão (PatternRecognizers) de PII brasileiro.

Camada de detecção de PII nacional no pipeline LLM (FILA-PII-01). O benchmark
do Presidio de fábrica (spaCy ``pt_core_news_sm``, 11 casos BR — ver
docs/AGENDA-PESQUISA-2026-11-26.md) detectou apenas 6/11: falhou em CPF, CNPJ
e placa Mercosul e reclassificou RG como ``PERSON``, CEP e cartão como
``LOCATION``. Aqui cada entidade tem o próprio tipo e os documentos com
dígito verificador são conferidos por ``validate-docbr`` (mod-11 oficial),
eliminando falso negativo nos formatos válidos e reclassificação de
sequências numéricas que só *parecem* documentos.

Regras de aceite por candidato:

- **Com pontuação** (``529.982.247-25``, ``11.222.333/0001-81``): o formato já
  é evidência forte — detecta mesmo com DV inválido (pode ser typo de um
  documento real; mascarar é o lado seguro da LGPD).
- **Sem pontuação** (``52998224725``, ``11222333000181``): exige DV válido —
  uma corrida de 11/14 dígitos nus só é PII quando de fato valida como
  CPF/PIS/CNH/CNPJ, evitando mascarar valores, protocolos e telefones.
- **Sem DV nacional** (RG, placa, CEP, e-mail, telefone, endereço): regex de
  formato/contexto, como já era em ``guardrails``.
- **Cartão**: grupos 4×4 ou 16 dígitos; número nu exige Luhn.
- **Placa**: Mercosul ``LLLNLNN`` (``BRA2E19``) sempre; formato antigo só com
  hífen ou contexto (``placa``/``veículo``/``carro``/``moto``/``renavam``) —
  códigos como ``FNO 2026``/``ABC1234`` solto não são placa.

Resolução de sobreposição: todos os candidatos disputam; o hit de maior
``score`` (DV válido > formato > contexto) no mesmo trecho vence, garantindo
zero reclassificação entre CPF/PIS/CNH/CNPJ/cartão/telefone.

Contrato ZDR (Zero Data Retention) — LGPD art. 12/13 (pseudonimização
reversível): ``PiiTokenVault`` troca PII por tokens ``{{PII:<tipo>.<rand8>}}``
não-adivinháveis por requisição e reidrata localmente após a resposta do
modelo — o provedor nunca vê o valor, o mapa nunca sai da memória do backend
e é descartado ao fim do fluxo. Provedores pagos usados pelo pipeline (AWS
Bedrock, que não retém nem treina com prompts por contrato de serviço AWS;
modelos OpenRouter pagos sob política de retenção do provedor) recebem só o
texto pseudonimizado; modelos ``:free`` **não possuem ZDR garantido** e por
isso seguem bloqueados por ``free_tier_pii_allowed()`` em
``src/guardrails.py`` quando ``detect_pii`` encontra qualquer tipo.
"""

from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

from validate_docbr import CNH as _DocbrCNH
from validate_docbr import CNPJ as _DocbrCNPJ
from validate_docbr import CPF as _DocbrCPF
from validate_docbr import PIS as _DocbrPIS

_CPF = _DocbrCPF()
_CNPJ = _DocbrCNPJ()
_CNH = _DocbrCNH()
_PIS = _DocbrPIS()


def _luhn_ok(digits: str) -> bool:
    """Dígito verificador de cartão (Luhn): o benchmark usa 4111 1111 1111 1111."""
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


# ---------------------------------------------------------------------------
# Padrões de formato
# ---------------------------------------------------------------------------

# Telefone (AUD-MET-25): exige contexto, para não mascarar valores monetários
# de 10-11 dígitos ("financiamento de 1234567890 reais"). Três formas aceitas:
#   1. palavra-chave (tel|fone|celular|whats|zap) + DDD válido + número;
#   2. DDD entre parênteses ou seguido de separador + separador interno
#      (``(63) 98450-5563``, ``63 3215-1234``, ``+55 63 98450-5563``);
#   3. corrida sem separadores só com DDD válido + prefixo ``9`` (11 dígitos),
#      fora de contexto monetário (``R$``, vírgula/ponto decimal).
_DDD = r"(?:1[1-9]|2[12478]|3[1-578]|4[1-9]|5[1345]|6[1-9]|7[134579]|8[1-9]|9[1-9])"
PHONE_RE = re.compile(
    rf"(?i:\b(?:tel(?:efone)?|fone|cel(?:ular)?|whats(?:app)?|zap)\b[\s:.\-nº°]*)"
    rf"(?:\+?55[\s-]?)?\(?{_DDD}\)?[\s.-]?9?\d{{4}}[-.\s]?\d{{4}}(?![\d])"
    rf"|(?<![\d.,])(?:\+?55[\s-]?)?(?:\({_DDD}\)[\s.-]?|{_DDD}[\s.-])"
    rf"9?\d{{4}}[-.\s]\d{{4}}(?!\d)"
    rf"|(?<![\d.,$])(?<!\$\s)(?:\+?55)?{_DDD}9\d{{8}}(?!\d|[.,]\d)"
)

# Corrida de dígitos nus: não cola em número maior nem em sequência
# pontuada/hifenizada vizinha (evita comer pedaços de protocolos longos).
_BARE11 = r"(?<![\d.,/-])\d{11}(?!\d|[-.,/]\d)"
_BARE14 = r"(?<![\d.,/-])\d{14}(?!\d|[-.,/]\d)"
_BARE16 = r"(?<![\d.,/-])\d{16}(?!\d|[-.,/]\d)"

_CTX_WINDOW = 48
_CTX_CPF = re.compile(r"(?i)\bcpf\b")
_CTX_CNPJ = re.compile(r"(?i)\bcnpj\b|\binscri[çc][ãa]o\s+estadual\b")
_CTX_PIS = re.compile(r"(?i)\bpis\b|\bpasep\b|\bnit\b")
_CTX_CNH = re.compile(r"(?i)\bcnh\b|carteira\s+nacional|habilita[çc][ãa]o")
_CTX_PLACA = re.compile(r"(?i)\bplaca\b|ve[íi]culo|carro|moto|renavam")
_CTX_CARTAO = re.compile(r"(?i)cart[ãa]o|cr[ée]dito|d[ée]bito")


def _accept_doc(trecho: str, digits: str, dv_ok: bool, has_ctx: bool) -> bool:
    """Documento com DV: pontuado sempre entra (typo de doc real ainda é
    sensível); corrida nua só entra com dígito verificador válido."""
    return dv_ok or bool(re.search(r"[^\d]", trecho))


def _accept_placa(trecho: str, digits: str, dv_ok: bool, has_ctx: bool) -> bool:
    """Mercosul ``LLLNLNN`` sempre entra (formato exclusivo — não colide com
    protocolos ``FNO-2026-777``); modelo antigo ``LLL-NNNN``/``LLL NNNN`` só
    entra com contexto (``placa``/``veículo``/``carro``/``moto``/``renavam``)
    — códigos como ``FNO-2026``, ``FNO 2026`` e ``ABC1234`` soltos em texto
    normativo não são placa."""
    if re.fullmatch(r"[A-Z]{3}\d[A-Z]\d{2}", trecho):
        return True
    return has_ctx


def _accept_cartao(trecho: str, digits: str, dv_ok: bool, has_ctx: bool) -> bool:
    """Agrupado 4×4 já é evidência; 16 dígitos nus exigem Luhn."""
    return dv_ok or bool(re.search(r"[\s-]", trecho))


@dataclass(frozen=True)
class PiiRecognizer:
    """Um reconhecedor de padrão BR: regex de candidatos + regra de aceite."""

    tipo: str
    mask_token: str
    pattern: "re.Pattern[str]"
    validator: Optional[Callable[[str], bool]] = None
    context: Optional["re.Pattern[str]"] = None
    accept: Optional[Callable[[str, str, bool, bool], bool]] = None


BR_PII_RECOGNIZERS: Tuple[PiiRecognizer, ...] = (
    PiiRecognizer(
        "email", "[email_removido]",
        re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ),
    PiiRecognizer(
        "cartao", "[cartao_removido]",
        re.compile(rf"\b\d{{4}}(?:[ -]\d{{4}}){{3}}\b|{_BARE16}"),
        validator=_luhn_ok, context=_CTX_CARTAO, accept=_accept_cartao,
    ),
    PiiRecognizer(
        "cnpj", "[cnpj_removido]",
        re.compile(
            rf"\b\d{{2}}[.\s]?\d{{3}}[.\s]?\d{{3}}[/\s]?\d{{4}}[-\s]?\d{{2}}\b"
            rf"|{_BARE14}"),
        validator=_CNPJ.validate, context=_CTX_CNPJ, accept=_accept_doc,
    ),
    PiiRecognizer(
        "cpf", "[cpf_removido]",
        re.compile(
            rf"\b\d{{3}}[.\s]?\d{{3}}[.\s]?\d{{3}}[-.\s]?\d{{2}}\b"
            rf"|{_BARE11}"),
        validator=_CPF.validate, context=_CTX_CPF, accept=_accept_doc,
    ),
    PiiRecognizer(
        "pis", "[pis_removido]",
        re.compile(rf"\b\d{{3}}\.\d{{5}}\.\d{{2}}-\d\b|{_BARE11}"),
        validator=_PIS.validate, context=_CTX_PIS, accept=_accept_doc,
    ),
    PiiRecognizer(
        "cnh", "[cnh_removida]",
        re.compile(_BARE11),
        validator=_CNH.validate, context=_CTX_CNH, accept=_accept_doc,
    ),
    PiiRecognizer(
        "phone", "[fone_removido]", PHONE_RE,
    ),
    PiiRecognizer(
        "placa", "[placa_removida]",
        re.compile(
            r"(?<![A-Za-z0-9])(?:[A-Z]{3}\d[A-Z]\d{2}|[A-Z]{3}[- ]\d{4})"
            r"(?![A-Za-z0-9])"),
        context=_CTX_PLACA, accept=_accept_placa,
    ),
    PiiRecognizer(
        "cep", "[cep_removido]",
        re.compile(
            r"\b\d{5}-\d{3}\b|\bCEP[\s:nº°.]*\d{5}-?\d{3}", re.IGNORECASE),
    ),
    PiiRecognizer(
        "rg", "[rg_removido]",
        re.compile(
            r"\b\d{1,2}\.\d{3}\.\d{3}-[\dXx]\b|\bRG[\s:nº°.]*\d[\d.\-Xx]{5,11}",
            re.IGNORECASE),
    ),
    PiiRecognizer(
        "endereco", "[endereco_removido]",
        re.compile(
            r"\b(?:Rua|Avenida|Av\.?|Travessa|Alameda|Quadra|Qd\.?|Rodovia)(?=\s)"
            r"[^\d\n]{0,40}?\s\d+\b",
            re.IGNORECASE),
    ),
)


@dataclass(frozen=True)
class PiiHit:
    """Ocorrência detectada: ``trecho`` em ``[inicio, fim)`` do texto."""

    tipo: str
    trecho: str
    inicio: int
    fim: int
    mask_token: str
    score: float
    dv_validado: bool


def detect_pii(text: str) -> List[PiiHit]:
    """Detecta PII brasileira com tipos próprios e DV verificado.

    Retorna hits não sobrepostos ordenados por posição. A disputa por trecho
    é por ``score``: contexto (+0,2) e DV válido (+0,5) sobre a base de 0,4;
    empate resolve pela ordem do registro (documentos de maior precedência
    nacional primeiro) — determinístico, sem reclassificação.
    """
    texto = text or ""
    candidatos: List[Tuple[Tuple[int, float, int, int], PiiHit]] = []
    for ordem, rec in enumerate(BR_PII_RECOGNIZERS):
        for m in rec.pattern.finditer(texto):
            trecho = m.group(0)
            digits = re.sub(r"\D", "", trecho)
            dv_ok = bool(rec.validator and digits and rec.validator(digits))
            has_ctx = bool(
                rec.context
                and rec.context.search(
                    texto[max(0, m.start() - _CTX_WINDOW):m.end() + _CTX_WINDOW])
            )
            if rec.accept is not None:
                ok = rec.accept(trecho, digits, dv_ok, has_ctx)
            elif rec.validator is not None:
                ok = dv_ok or bool(re.search(r"[^\d]", trecho))
            else:
                ok = True
            if not ok:
                continue
            score = 0.4 + (0.5 if dv_ok else 0.0) + (0.2 if has_ctx else 0.0)
            hit = PiiHit(rec.tipo, trecho, m.start(), m.end(),
                         rec.mask_token, score, dv_ok)
            chave = (m.start(), -score, -(m.end() - m.start()), ordem)
            candidatos.append((chave, hit))

    claimed: List[Tuple[int, int]] = []
    hits: List[PiiHit] = []
    for _chave, hit in sorted(candidatos, key=lambda c: c[0]):
        if any(hit.inicio < e and s < hit.fim for s, e in claimed):
            continue
        claimed.append((hit.inicio, hit.fim))
        hits.append(hit)
    return hits


def mask_pii(
    text: str,
    vault: Optional["PiiTokenVault"] = None,
) -> Tuple[str, List[str]]:
    """Substitui cada hit por ``[tipo_removido]`` ou por token do ``vault``.

    Com ``vault`` o valor real fica registrado no cofre efêmero e o texto sai
    com ``{{PII:<tipo>.<rand8>}}`` — reversível via ``vault.rehydrate``.
    Sem ``vault`` a máscara é irreversível (uso padrão pré-LLM).
    """
    hits = detect_pii(text)
    found = list(dict.fromkeys(hit.tipo for hit in hits))
    clean = text or ""
    for hit in reversed(hits):
        token = (
            vault.register(hit.tipo, hit.trecho)
            if vault is not None
            else hit.mask_token
        )
        clean = clean[:hit.inicio] + token + clean[hit.fim:]
    return clean, found


_VAULT_TOKEN_RE = re.compile(r"\{\{PII:([a-z_]+)\.([0-9a-f]{8})\}\}")


class PiiTokenVault:
    """Cofre efêmero de tokens PII — vive apenas na requisição.

    Cada valor registrado vira ``{{PII:<tipo>.<rand8>}}`` (``secrets`` —
    não-adivinhável, único por requisição); o mapa token→valor fica só em
    memória no backend e NUNCA é persistido nem enviado a provedores. Após a
    resposta do LLM, ``rehydrate`` restaura os valores localmente
    (pseudonimização reversível, LGPD art. 12/13); ``discard`` zera o cofre.
    """

    def __init__(self) -> None:
        self._map: Dict[str, str] = {}

    def register(self, tipo: str, valor: str) -> str:
        token = f"{{{{PII:{tipo}.{secrets.token_hex(4)}}}}}"
        self._map[token] = valor
        return token

    def mask_text(self, text: str) -> Tuple[str, List[str]]:
        """Detecta PII e mascara com tokens do cofre (reversível)."""
        return mask_pii(text, vault=self)

    def rehydrate(self, text: str) -> str:
        """Restaura tokens conhecidos; tokens estranhos permanecem literais
        (fail-visible — nunca inventa valor)."""
        out = text or ""
        for token, valor in self._map.items():
            out = out.replace(token, valor)
        return out

    def discard(self) -> None:
        self._map.clear()

    @property
    def size(self) -> int:
        return len(self._map)
