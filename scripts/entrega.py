"""Entrega automática: GitHub -> GitLab CI -> Dokploy. Só biblioteca padrão.

    sincronizar  leva main, develop e PRs recentes do GitHub ao espelho do GitLab
    promover     com o CI verde, avança o ramo que o Dokploy publica
    conferir     espera o endereço público servir exatamente o commit promovido
    vigiar       falha (e o GitLab avisa) se o publicado divergir do esperado

Nenhum comando imprime token, cabeçalho ou resposta de erro com credencial.
Fluxo, instalação e emergência: docs/ENTREGA_CI_CD.md.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

REPO = "rafaloct/argon-viabilidade-grafos"
# ramo de origem -> (ramo que o Dokploy publica, endereço público)
AMBIENTES = {
    "main": ("publicado/producao", "https://desenvolveto.ipexdesenvolvimento.cloud"),
    "develop": ("publicado/staging", "https://staging-dto.ipexdesenvolvimento.cloud"),
}
RAMO_AUTOMACAO = "automacao"
PR_RECENTE = timedelta(hours=24)
CARENCIA = timedelta(minutes=60)
ESPERA_S, PAUSA_S = 15 * 60, 15


class Falha(Exception):
    """Mensagem segura para o log."""


def _segredo(nome: str) -> str:
    valor = os.environ.get(nome, "").strip()
    if not valor:
        raise Falha(f"variável {nome} ausente (ver docs/ENTREGA_CI_CD.md)")
    return valor


def pedir(url: str, metodo: str = "GET", dados: dict | None = None, cabecalhos: dict | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(
        url,
        method=metodo,
        data=json.dumps(dados).encode() if dados is not None else None,
        headers={"User-Agent": "desenvolveto-entrega", "Content-Type": "application/json", **(cabecalhos or {})},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 - só https fixo
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (OSError, TimeoutError):
        return 0, b""


def github(caminho: str, metodo: str = "GET", dados: dict | None = None) -> tuple[int, object]:
    codigo, corpo = pedir(
        f"https://api.github.com/repos/{REPO}/{caminho}",
        metodo,
        dados,
        {"Authorization": f"Bearer {_segredo('GITHUB_ENTREGA_TOKEN')}", "Accept": "application/vnd.github+json"},
    )
    return codigo, json.loads(corpo) if corpo else None


def cabeca(ramo: str) -> tuple[str, datetime]:
    codigo, c = github(f"commits/{urllib.parse.quote(ramo, safe='')}")
    if codigo != 200 or not isinstance(c, dict):
        raise Falha(f"GitHub respondeu {codigo} ao ler o ramo {ramo}")
    return c["sha"], datetime.fromisoformat(c["commit"]["committer"]["date"].replace("Z", "+00:00"))


def contem(novo: str, antigo: str) -> bool:
    """O commit `novo` é o próprio `antigo` ou vem depois dele?"""
    if novo == antigo:
        return True
    codigo, c = github(f"compare/{antigo}...{novo}")
    return codigo == 200 and isinstance(c, dict) and c.get("status") == "ahead"


# --- sincronizar -------------------------------------------------------------


def ramos_do_github(agora: datetime) -> dict[str, str]:
    """Ramo no GitLab -> commit do GitHub. Um só nome por PR, sempre pr-<n>."""
    ramos = {r: cabeca(r)[0] for r in AMBIENTES}
    codigo, prs = github("pulls?state=open&sort=updated&direction=desc&per_page=50")
    if codigo != 200 or not isinstance(prs, list):
        raise Falha(f"GitHub respondeu {codigo} ao listar os PRs")
    for pr in prs:
        # PR de outro repositório não roda aqui: o executor é nosso.
        if (pr["head"].get("repo") or {}).get("full_name") != REPO:
            continue
        sha = pr["head"]["sha"]
        if agora - cabeca(sha)[1] <= PR_RECENTE:
            ramos[f"pr-{pr['number']}"] = sha
    return ramos


def _git(pasta: str, *args: str, usuario: str = "", token: str = "", ok: bool = True) -> str:
    amb = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    if token:  # pelo ambiente: não aparece na linha de comando, na URL nem no log
        basico = base64.b64encode(f"{usuario}:{token}".encode()).decode()
        amb |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basico}"}
    r = subprocess.run(["git", *args], cwd=pasta, env=amb, capture_output=True, text=True, timeout=300)
    if r.returncode and ok:
        raise Falha(f"git {args[0]} falhou (código {r.returncode})")
    return r.stdout.strip()


def sincronizar() -> None:
    alvo = ramos_do_github(datetime.now(timezone.utc))
    gl = dict(usuario="gitlab-ci-token", token=_segredo("CI_JOB_TOKEN"))
    gh = dict(usuario="x-access-token", token=_segredo("GITHUB_ENTREGA_TOKEN"))
    url_gl = f"{os.environ['CI_SERVER_URL']}/{os.environ['CI_PROJECT_PATH']}.git"
    with tempfile.TemporaryDirectory() as d:
        _git(d, "init", "-q", "--bare")
        atuais = {
            linha.split("refs/heads/")[1]: linha.split()[0]
            for linha in _git(d, "ls-remote", "--heads", url_gl, **gl).splitlines()
        }
        mudou = {r: s for r, s in alvo.items() if atuais.get(r) != s}
        for ramo, sha in mudou.items():
            _git(d, "fetch", "-q", f"https://github.com/{REPO}.git", sha, **gh)
            antigo = atuais.get(ramo)
            if antigo and ramo.startswith("pr-"):
                # Mesmo conteúdo já enviado à mão com outro commit: não testa de novo.
                _git(d, "fetch", "-q", "--depth=1", url_gl, antigo, ok=False, **gl)
                if _git(d, "rev-parse", f"{antigo}^{{tree}}", ok=False) == _git(d, "rev-parse", f"{sha}^{{tree}}"):
                    print(f"{ramo}: conteúdo igual, nada a testar")
                    continue
            _git(d, "push", "-q", "--force", url_gl, f"{sha}:refs/heads/{ramo}", **gl)
            print(f"{ramo}: {sha[:7]} enviado")
            if ramo == "main":  # a automação usa sempre a versão da main
                _git(d, "push", "-q", "--force", url_gl, f"{sha}:refs/heads/{RAMO_AUTOMACAO}", **gl)
            iniciar_ci(ramo)
        if not mudou:
            print("espelho em dia")


def iniciar_ci(ramo: str) -> None:
    """Envio com o token do job não abre pipeline; o gatilho do projeto abre."""
    codigo, _ = pedir(
        f"{os.environ['CI_API_V4_URL']}/projects/{os.environ['CI_PROJECT_ID']}/trigger/pipeline",
        "POST",
        {"token": _segredo("GATILHO_CI_TOKEN"), "ref": ramo},
    )
    if codigo != 201:
        raise Falha(f"o GitLab respondeu {codigo} ao abrir o CI de {ramo}")
    print(f"{ramo}: CI aberto")


# --- promover e conferir -----------------------------------------------------


def _ambiente() -> tuple[str, str, str, str]:
    ramo, sha = os.environ["CI_COMMIT_BRANCH"], os.environ["CI_COMMIT_SHA"]
    if ramo not in AMBIENTES:
        raise Falha(f"o ramo {ramo} não publica nenhum ambiente")
    return ramo, sha, *AMBIENTES[ramo]


def promover() -> None:
    ramo, sha, publicado, _ = _ambiente()
    if not contem(cabeca(ramo)[0], sha):
        raise Falha(f"{sha[:7]} não está em {ramo} no GitHub")
    # Sem force: nunca volta para trás por engano.
    codigo, _ = github(f"git/refs/heads/{publicado}", "PATCH", {"sha": sha, "force": False})
    if codigo == 200:
        print(f"{publicado} -> {sha[:7]}; o webhook do Dokploy publica a partir daqui")
    elif codigo == 422 and contem(cabeca(publicado)[0], sha):
        print(f"{publicado} já tem um commit mais novo que {sha[:7]}")
    else:
        raise Falha(f"GitHub respondeu {codigo} ao avançar {publicado}")


def saude(base: str) -> dict:
    codigo, corpo = pedir(f"{base}/health")
    try:
        return json.loads(corpo) if codigo == 200 else {}
    except ValueError:
        return {}


def conferir(dormir=time.sleep, relogio=time.monotonic) -> None:
    _, sha, _, base = _ambiente()
    fim = relogio() + ESPERA_S
    while True:
        s = saude(base)
        servido = s.get("commit") or ""
        # Com o cache frio, abrir o Radar dispara coletas simultâneas: espera aquecer.
        if s.get("status") == "ok" and s.get("feed") == "live+snapshot" and len(servido) == 40 and contem(servido, sha):
            break
        if relogio() >= fim:
            raise Falha(f"{base} serve {servido[:7] or 'commit desconhecido'}, esperado {sha[:7]}")
        dormir(PAUSA_S)
    for rota in ("/", "/equipe", "/territorial/municipalities"):
        codigo, corpo = pedir(base + rota)
        if codigo != 200 or len(corpo) < 200:
            raise Falha(f"{base}{rota} respondeu {codigo}")
    print(f"{base} serve {servido[:7]}, /health verde, telas respondendo")


# --- vigiar ------------------------------------------------------------------


def divergencia(servido: str, esperado: str, idade: timedelta) -> str:
    if servido == esperado:
        return ""
    if idade < CARENCIA:
        return ""  # entrega em andamento
    return f"serve {servido[:7] or 'commit desconhecido'}, esperado {esperado[:7]} há {int(idade.total_seconds() // 60)} min"


def vigiar() -> None:
    problemas = []
    for ramo, (_, base) in AMBIENTES.items():
        esperado, quando = cabeca(ramo)
        s = saude(base)
        if s.get("status") != "ok":
            problemas.append(f"{base}: /health não está verde")
            continue
        p = divergencia(s.get("commit") or "", esperado, datetime.now(timezone.utc) - quando)
        if p:
            problemas.append(f"{base}: {p}")
        else:
            print(f"{base}: {ramo} {esperado[:7]} em dia ou em entrega")
    if problemas:
        raise Falha("; ".join(problemas))


COMANDOS = {f.__name__: f for f in (sincronizar, promover, conferir, vigiar)}


def main(args: list[str]) -> int:
    if len(args) != 1 or args[0] not in COMANDOS:
        print(f"uso: python scripts/entrega.py {{{'|'.join(COMANDOS)}}}")
        return 2
    try:
        COMANDOS[args[0]]()
    except Falha as e:
        print(f"FALHA: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
