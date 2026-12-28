"""Regras FNO/fomento versionadas em JSON com vigência e integridade (FILA-RULES-01).

Modelo inspirado no temporal OpenFisca/Akoma Ntoso: cada regra é um documento
JSON em ``rules/fno/*.json`` com ``effective_from``/``effective_to`` (janela de
vigência — ``effective_from`` inclusivo, ``effective_to`` exclusivo, ``null`` =
aberta) e o SHA-256 do ato oficial de origem (PDF/HTML arquivado em
``rules/fno/atos/``). ``rules/fno/manifest.json`` ancora o SHA-256 de cada
arquivo do ruleset — gerado por ``scripts/build_rules_manifest.py``.

Semântica de falha (dois níveis, explícitos):

- **Indisponibilidade fail-open**: diretório do ruleset ausente →
  ``RulesNotAvailableError``. O chamador decide o fallback estático
  (``src/legal.py`` é o baseline incorporado ao código);
- **Integridade fail-closed**: manifest ausente/corrompido, arquivo de regra
  ou ato com hash divergente, arquivo não listado no manifest, JSON inválido
  ou schema violado → ``RulesIntegrityError``. Nunca resolve parâmetro sobre
  base normativa adulterada.

Vigência: regra fora da janela é **ignorada** — ``parametro``/``regra_vigente``
devolvem o default do chamador e a regra aparece em ``ignoradas`` com o motivo
(``antes_do_inicio`` | ``expirada``).

Nunca faz fetch em runtime: todos os artefatos são locais/versionados.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src import datas

SCHEMA_RULE = "desenvolveto.rules/v1"
SCHEMA_MANIFEST = "desenvolveto.rules-manifest/v1"
MANIFEST_NAME = "manifest.json"
RULES_DIR_DEFAULT = Path(__file__).resolve().parent.parent / "rules" / "fno"
RULES_FNO_DIR_ENV = "RULES_FNO_DIR"

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RULE_REQUIRED = ("schema", "rule_id", "titulo", "effective_from", "ato_oficial", "parametros")


class RulesNotAvailableError(Exception):
    """Diretório do ruleset inexistente — disponibilidade, não integridade."""


class RulesIntegrityError(Exception):
    """Ruleset adulterado/corrompido — fail-closed, nunca resolve parâmetro."""


# Cache por (rules_dir, on_date): os arquivos são estáticos por versão —
# idêntico ao padrão de ``src/rtc_tables.py``. ``reset_cache`` limpa (testes).
_ruleset_cache: Dict[Tuple[str, str], Dict[str, Any]] = {}


def reset_cache() -> None:
    _ruleset_cache.clear()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rules_dir(rules_dir: Optional[Any] = None) -> Path:
    if rules_dir is not None:
        return Path(rules_dir)
    env = os.environ.get(RULES_FNO_DIR_ENV)
    return Path(env) if env else RULES_DIR_DEFAULT


def _parse_date(value: Optional[str], *, campo: str, rule_id: str) -> Optional[date]:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise RulesIntegrityError(f"{rule_id}: {campo} não é data ISO ({value!r})")
    txt = value.strip()
    try:
        if "T" in txt:
            return datetime.fromisoformat(txt.replace("Z", "+00:00")).date()
        return date.fromisoformat(txt)
    except ValueError as exc:
        raise RulesIntegrityError(f"{rule_id}: {campo} inválido ({value!r})") from exc


def _hoje() -> date:
    return datas.hoje()


def _check_hash(valor: Any, *, onde: str) -> None:
    if not (isinstance(valor, str) and _SHA256_RE.match(valor)):
        raise RulesIntegrityError(f"{onde}: sha256 malformado ({valor!r})")


def _load_manifest(rdir: Path) -> Dict[str, Any]:
    path = rdir / MANIFEST_NAME
    if not path.is_file():
        raise RulesIntegrityError(f"manifest ausente em {rdir}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - JSON corrompido é adulteração
        raise RulesIntegrityError(f"manifest corrompido: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA_MANIFEST:
        raise RulesIntegrityError("manifest fora do schema rules-manifest/v1")
    if not isinstance(manifest.get("arquivos"), dict) or not isinstance(manifest.get("atos"), dict):
        raise RulesIntegrityError("manifest sem seções 'arquivos'/'atos'")
    return manifest


def _verify_integrity(rdir: Path, manifest: Dict[str, Any]) -> Dict[str, Any]:
    """Verifica manifest × filesystem. Qualquer divergência → RulesIntegrityError."""
    declarados = manifest["arquivos"]
    declarados_atos = manifest["atos"]

    presentes = {p.name for p in rdir.glob("*.json") if p.name != MANIFEST_NAME}
    nao_listados = sorted(presentes - set(declarados))
    if nao_listados:
        raise RulesIntegrityError(f"arquivos de regra não listados no manifest: {nao_listados}")

    atos_dir = rdir / "atos"
    atos_presentes = (
        {f"atos/{p.name}" for p in atos_dir.iterdir() if p.is_file()}
        if atos_dir.is_dir()
        else set()
    )
    atos_nao_listados = sorted(atos_presentes - set(declarados_atos))
    if atos_nao_listados:
        raise RulesIntegrityError(f"atos não listados no manifest: {atos_nao_listados}")

    verificados: List[str] = []
    for nome, esperado in {**declarados, **declarados_atos}.items():
        _check_hash(esperado, onde=f"manifest[{nome}]")
        path = rdir / nome
        if not path.is_file():
            raise RulesIntegrityError(f"arquivo declarado ausente: {nome}")
        real = sha256_file(path)
        if real != esperado:
            raise RulesIntegrityError(
                f"hash divergente em {nome}: manifest {esperado[:16]}… ≠ arquivo {real[:16]}…"
            )
        verificados.append(nome)
    return {"verificados": verificados, "total": len(verificados)}


def _validar_regra(rule: Any, *, arquivo: str) -> Dict[str, Any]:
    if not isinstance(rule, dict):
        raise RulesIntegrityError(f"{arquivo}: regra não é objeto JSON")
    faltando = [k for k in _RULE_REQUIRED if k not in rule]
    if faltando:
        raise RulesIntegrityError(f"{arquivo}: campos ausentes {faltando}")
    if rule.get("schema") != SCHEMA_RULE:
        raise RulesIntegrityError(f"{arquivo}: schema divergente ({rule.get('schema')!r})")
    rule_id = rule["rule_id"]
    if not (isinstance(rule_id, str) and rule_id.strip()):
        raise RulesIntegrityError(f"{arquivo}: rule_id vazio")
    if not isinstance(rule["parametros"], dict):
        raise RulesIntegrityError(f"{rule_id}: 'parametros' deve ser objeto")
    ef = _parse_date(rule["effective_from"], campo="effective_from", rule_id=rule_id)
    et = _parse_date(rule.get("effective_to"), campo="effective_to", rule_id=rule_id)
    if ef is None:
        raise RulesIntegrityError(f"{rule_id}: effective_from obrigatório")
    if et is not None and et <= ef:
        raise RulesIntegrityError(f"{rule_id}: effective_to ({et}) <= effective_from ({ef})")

    ato = rule["ato_oficial"]
    if not isinstance(ato, dict) or not str(ato.get("nome") or "").strip():
        raise RulesIntegrityError(f"{rule_id}: ato_oficial sem 'nome'")
    arq = ato.get("arquivo_local")
    if arq is not None and not isinstance(arq, str):
        raise RulesIntegrityError(f"{rule_id}: arquivo_local inválido")
    if ato.get("sha256") is not None:
        _check_hash(ato["sha256"], onde=f"{rule_id}.ato_oficial.sha256")
    for extra in rule.get("atos_adicionais") or []:
        if not isinstance(extra, dict):
            raise RulesIntegrityError(f"{rule_id}: atos_adicionais malformado")
        if extra.get("arquivo_local") is not None and extra.get("sha256") is not None:
            _check_hash(extra["sha256"], onde=f"{rule_id}.atos_adicionais.sha256")
    return rule


def _verify_one_act(
    rdir: Path,
    arq: str,
    esperado: Optional[str],
    rule_id: str,
    integridade: Dict[str, Any],
) -> None:
    """Verifica um ato individual.

    Caminho resolvido **dentro** do ruleset (``atos/…``): obrigatório —
    ausência ou divergência de hash é adulteração → fail-closed.
    Caminho **fora** do ruleset (ex.: vault de fontes oficiais não
    embarcado no artefato de deploy): verificação oportunista — ausência é
    registrada em ``atos_externos_ausentes``; divergência continua fatal.
    """
    path = (rdir / arq).resolve()
    try:
        interno = path.is_relative_to(rdir.resolve())
    except AttributeError:  # Python < 3.9
        interno = str(path).startswith(str(rdir.resolve()) + os.sep)
    if not path.is_file():
        if interno:
            raise RulesIntegrityError(f"{rule_id}: ato arquivado ausente ({arq})")
        integridade.setdefault("atos_externos_ausentes", []).append(arq)
        return
    if esperado is None:
        integridade.setdefault("atos_sem_hash_declarado", []).append(arq)
        return
    real = sha256_file(path)
    if real != esperado:
        raise RulesIntegrityError(f"{rule_id}: sha256 do ato diverge do artefato ({arq})")
    chave = "atos_verificados" if interno else "atos_externos_verificados"
    integridade.setdefault(chave, []).append(arq)


def _verify_act_hashes(rdir: Path, rules: List[Dict[str, Any]], integridade: Dict[str, Any]) -> None:
    """Confere o hash declarado de cada ato contra o artefato local."""
    for rule in rules:
        rule_id = rule["rule_id"]
        ato = rule["ato_oficial"]
        if ato.get("arquivo_local") is not None:
            _verify_one_act(rdir, ato["arquivo_local"], ato.get("sha256"), rule_id, integridade)
        for extra in rule.get("atos_adicionais") or []:
            arq_extra = extra.get("arquivo_local")
            if arq_extra is not None:
                _verify_one_act(
                    rdir, arq_extra, extra.get("sha256"), rule_id, integridade
                )


def _vigencia(rule: Dict[str, Any], on_date: date) -> Tuple[bool, Optional[str]]:
    ef = _parse_date(rule["effective_from"], campo="effective_from", rule_id=rule["rule_id"])
    et = _parse_date(rule.get("effective_to"), campo="effective_to", rule_id=rule["rule_id"])
    if on_date < ef:
        return False, "antes_do_inicio"
    if et is not None and on_date >= et:
        return False, "expirada"
    return True, None


def load_rules(
    rules_dir: Optional[Any] = None,
    on_date: Optional[Any] = None,
) -> Dict[str, Any]:
    """Carrega o ruleset validando integridade (fail-closed) e vigência.

    Retorna ``{ruleset, versao, emitido_em, on_date, vigentes, ignoradas,
    integridade}`` — ``vigentes`` mapeia ``rule_id`` → regra completa;
    ``ignoradas`` lista ``{rule_id, motivo}`` (``antes_do_inicio`` |
    ``expirada``).

    Levanta ``RulesNotAvailableError`` (diretório ausente) e
    ``RulesIntegrityError`` (qualquer divergência de hash/schema).
    """
    rdir = _rules_dir(rules_dir)
    if not rdir.is_dir():
        raise RulesNotAvailableError(f"rules_dir inexistente: {rdir}")

    ref = on_date if isinstance(on_date, date) else _parse_date(
        on_date, campo="on_date", rule_id="<consulta>"
    ) if on_date is not None else _hoje()

    cache_key = (str(rdir.resolve()), ref.isoformat())
    if cache_key in _ruleset_cache:
        return _ruleset_cache[cache_key]

    manifest = _load_manifest(rdir)
    integridade = _verify_integrity(rdir, manifest)

    rules: List[Dict[str, Any]] = []
    for nome in sorted(manifest["arquivos"]):
        try:
            rule = json.loads((rdir / nome).read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise RulesIntegrityError(f"{nome}: JSON inválido ({exc})") from exc
        rules.append(_validar_regra(rule, arquivo=nome))

    _verify_act_hashes(rdir, rules, integridade)

    vigentes: Dict[str, Dict[str, Any]] = {}
    ignoradas: List[Dict[str, str]] = []
    for rule in rules:
        ok, motivo = _vigencia(rule, ref)
        if ok:
            vigentes[rule["rule_id"]] = rule
        else:
            ignoradas.append({"rule_id": rule["rule_id"], "motivo": motivo})

    resultado = {
        "ruleset": manifest.get("ruleset"),
        "versao": manifest.get("versao"),
        "emitido_em": manifest.get("emitido_em"),
        "on_date": ref.isoformat(),
        "vigentes": vigentes,
        "ignoradas": ignoradas,
        "integridade": integridade,
    }
    _ruleset_cache[cache_key] = resultado
    return resultado


def regra_vigente(
    rule_id: str,
    on_date: Optional[Any] = None,
    rules_dir: Optional[Any] = None,
) -> Optional[Dict[str, Any]]:
    """Regra vigente pelo ``rule_id`` ou ``None`` (expirada/inexistente)."""
    return load_rules(rules_dir=rules_dir, on_date=on_date)["vigentes"].get(rule_id)


def parametro(
    rule_id: str,
    caminho: str,
    default: Any = None,
    on_date: Optional[Any] = None,
    rules_dir: Optional[Any] = None,
) -> Any:
    """Resolve ``caminho`` (notação ponto) dentro da regra vigente.

    Retorna ``default`` quando a regra está fora de vigência, não existe ou o
    caminho não resolve. Propaga ``RulesNotAvailableError`` /
    ``RulesIntegrityError`` — o chamador decide o fallback de
    indisponibilidade; integridade nunca é engolida.
    """
    regra = regra_vigente(rule_id, on_date=on_date, rules_dir=rules_dir)
    if regra is None:
        return default
    node: Any = regra
    for parte in caminho.split("."):
        if not isinstance(node, dict) or parte not in node:
            return default
        node = node[parte]
    return node


def parametro_fallback(
    rule_id: str,
    caminho: str,
    default: Any,
    on_date: Optional[Any] = None,
    rules_dir: Optional[Any] = None,
) -> Any:
    """``parametro`` com fallback de disponibilidade embutido.

    ``RulesNotAvailableError`` → ``default`` (baseline incorporado ao código);
    regra ausente/expirada ou caminho não resolvido → ``default``;
    ``RulesIntegrityError`` propaga (fail-closed — nunca resolve parâmetro
    sobre base normativa adulterada).
    """
    try:
        valor = parametro(rule_id, caminho, default=None, on_date=on_date, rules_dir=rules_dir)
    except RulesNotAvailableError:
        return default
    return default if valor is None else valor


def parametro_num(
    rule_id: str,
    caminho: str,
    default: float,
    on_date: Optional[Any] = None,
    rules_dir: Optional[Any] = None,
) -> float:
    """``parametro_fallback`` restrito a números finitos — coage para ``float``
    e devolve ``default`` quando o valor resolvido não é numérico finito."""
    valor = parametro_fallback(rule_id, caminho, None, on_date=on_date, rules_dir=rules_dir)
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return float(default)
    return float(valor)


def regras_status(rules_dir: Optional[Any] = None, on_date: Optional[Any] = None) -> Dict[str, Any]:
    """Resumo de auditoria do ruleset — nunca levanta exceção.

    Superfície de *reporte* (ex.: ``auditoria_grafo``): integridade violada é
    sinalizada em ``integridade_ok: false`` + ``erro``; a recusa efetiva
    (fail-closed) acontece em ``load_rules``/``parametro``.
    """
    try:
        data = load_rules(rules_dir=rules_dir, on_date=on_date)
    except RulesNotAvailableError as exc:
        return {
            "disponivel": False,
            "ruleset": "fno",
            "integridade_ok": None,
            "vigentes": [],
            "ignoradas": [],
            "erro": str(exc),
        }
    except RulesIntegrityError as exc:
        return {
            "disponivel": True,
            "ruleset": "fno",
            "integridade_ok": False,
            "vigentes": [],
            "ignoradas": [],
            "erro": str(exc),
        }
    return {
        "disponivel": True,
        "ruleset": data["ruleset"],
        "versao": data["versao"],
        "on_date": data["on_date"],
        "integridade_ok": True,
        "vigentes": sorted(data["vigentes"]),
        "ignoradas": data["ignoradas"],
        "erro": None,
    }
