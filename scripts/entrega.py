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
import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = "rafaloct/argon-viabilidade-grafos"
# Chave de deploy: só este repositório, só git. Porta 443 passa por qualquer rede.
GITHUB = f"ssh://git@ssh.github.com:443/{REPO}.git"
# Identidade pública do servidor, publicada em api.github.com/meta.
GITHUB_HOST = "[ssh.github.com]:443 ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl\n"
# ramo de origem -> (ramo que o Dokploy publica, endereço público)
AMBIENTES = {
    "main": ("publicado/producao", "https://desenvolveto.ipexdesenvolvimento.cloud"),
    "develop": ("publicado/staging", "https://staging-dto.ipexdesenvolvimento.cloud"),
}
RAMO_AUTOMACAO = "automacao"
PR_RECENTE = timedelta(hours=24)
CARENCIA = timedelta(minutes=60)
ESPERA_S, PAUSA_S = 15 * 60, 15
# Leitura parada é abandonada e repetida: o passo inteiro costuma levar 30 s. Envio
# não se repete, porque muda o que vai ao ar.
LEITURAS, LEITURA_S, TENTATIVAS, ENVIO_S = {"fetch", "ls-remote"}, 120, 3, 300


class Falha(Exception):
    """Mensagem segura para o log."""


def alvos() -> list[str]:
    """O que está ligado, em ENTREGA_ALVOS: main, develop e prs. Vazio não faz nada."""
    pedidos = os.environ.get("ENTREGA_ALVOS", "").replace(",", " ").split()
    if set(pedidos) - {*AMBIENTES, "prs"}:
        raise Falha("ENTREGA_ALVOS aceita só main, develop e prs")
    return pedidos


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
    except (OSError, http.client.HTTPException):  # resposta cortada na troca do contêiner
        return 0, b""


# --- git ---------------------------------------------------------------------


class Repo:
    """Repositório temporário com acesso ao GitHub e ao espelho do GitLab."""

    def __init__(self, pasta: str, gitlab: str = "") -> None:
        self.pasta, self.gitlab = pasta, gitlab
        self.ssh = ""
        self.git("init", "-q", "--bare", ".")

    def git(self, *args: str, ok: bool = True) -> str:
        amb = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        if self.ssh:
            amb["GIT_SSH_COMMAND"] = self.ssh
        if self.gitlab and self.gitlab in args:  # pelo ambiente: fora da linha de comando, da URL e do log
            basico = base64.b64encode(f"gitlab-ci-token:{_segredo('CI_JOB_TOKEN')}".encode()).decode()
            amb |= {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.extraHeader", "GIT_CONFIG_VALUE_0": f"Authorization: Basic {basico}"}
        leitura = args[0] in LEITURAS
        limite = LEITURA_S if leitura else ENVIO_S
        for falta in reversed(range(TENTATIVAS if leitura else 1)):
            try:
                r = subprocess.run(["git", *args], cwd=self.pasta, env=amb, capture_output=True, text=True, timeout=limite)
                break
            except subprocess.TimeoutExpired:
                if not falta:
                    raise Falha(f"git {args[0]} passou de {limite // 60} minutos" + (f" em {TENTATIVAS} tentativas" if leitura else "")) from None
                print(f"git {args[0]} parado há {limite // 60} minutos; tentando de novo")
        if r.returncode and ok:
            raise Falha(f"git {args[0]} falhou (código {r.returncode})")
        return r.stdout.strip() if not r.returncode else ""

    def refs(self, origem: str, *padroes: str) -> dict[str, str]:
        linhas = self.git("ls-remote", origem, *padroes).splitlines()
        return {ref: sha for sha, ref in (x.split("\t") for x in linhas)}

    def cabeca(self, ramo: str) -> str:
        sha = self.refs(GITHUB, f"refs/heads/{ramo}").get(f"refs/heads/{ramo}")
        if not sha:
            raise Falha(f"o ramo {ramo} não existe no GitHub")
        return sha

    def traz(self, *shas: str) -> None:
        self.git("fetch", "-q", GITHUB, *shas)

    def data(self, sha: str) -> datetime:
        return datetime.fromtimestamp(int(self.git("show", "-s", "--format=%ct", sha)), timezone.utc)

    def contem(self, novo: str, antigo: str) -> bool:
        """O commit `novo` é o próprio `antigo` ou vem depois dele?"""
        if novo == antigo:
            return True
        faltam = [s for s in (novo, antigo) if self.git("cat-file", "-t", s, ok=False) != "commit"]
        if faltam:
            self.git("fetch", "-q", GITHUB, *faltam, ok=False)
        base = self.git("merge-base", novo, antigo, ok=False)
        return bool(base) and base == antigo


@contextmanager
def repositorio():
    gitlab = f"{os.environ.get('CI_SERVER_URL', '')}/{os.environ.get('CI_PROJECT_PATH', '')}.git"
    with tempfile.TemporaryDirectory() as d:
        r = Repo(d, gitlab)
        chave, host = Path(d, "chave"), Path(d, "host")
        chave.touch(mode=0o600)
        try:
            chave.write_bytes(base64.b64decode(_segredo("GITHUB_ENTREGA_CHAVE"), validate=True))
        except ValueError:
            raise Falha("GITHUB_ENTREGA_CHAVE não está em base64") from None
        host.write_text(GITHUB_HOST)
        r.ssh = f"ssh -i {chave} -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile={host}"
        yield r


# --- sincronizar -------------------------------------------------------------


def ramos_do_github(r: Repo, agora: datetime) -> dict[str, str]:
    """Ramo no GitLab -> commit do GitHub. Um só nome por PR, sempre pr-<n>."""
    ligados = alvos()
    ramos = {x: r.cabeca(x) for x in AMBIENTES if x in ligados}
    if "prs" in ligados:
        refs = r.refs(GITHUB, "refs/heads/*", "refs/pull/*/head")
        # Só PR de um ramo deste repositório: o executor é nosso.
        nossos = {s for x, s in refs.items() if x.startswith("refs/heads/")}
        principal = refs["refs/heads/main"]
        for ref, sha in refs.items():
            if ref.startswith("refs/pull/") and sha in nossos:
                r.traz(sha)
                if agora - r.data(sha) <= PR_RECENTE and not r.contem(principal, sha):
                    ramos[f"pr-{ref.split('/')[2]}"] = sha
    return ramos


def sincronizar() -> None:
    with repositorio() as r:
        alvo = ramos_do_github(r, datetime.now(timezone.utc))
        atuais = {x.removeprefix("refs/heads/"): s for x, s in r.refs(r.gitlab, "refs/heads/*").items()}
        mudou = {x: s for x, s in alvo.items() if atuais.get(x) != s}
        for ramo, sha in mudou.items():
            r.traz(sha)
            antigo = atuais.get(ramo)
            if antigo and ramo.startswith("pr-"):
                # Mesmo conteúdo já enviado à mão com outro commit: não testa de novo.
                r.git("fetch", "-q", "--depth=1", r.gitlab, antigo, ok=False)
                if r.git("rev-parse", f"{antigo}^{{tree}}", ok=False) == r.git("rev-parse", f"{sha}^{{tree}}"):
                    print(f"{ramo}: conteúdo igual, nada a testar")
                    continue
            r.git("push", "-q", "--force", r.gitlab, f"{sha}:refs/heads/{ramo}")
            print(f"{ramo}: {sha[:7]} enviado")
            try:
                iniciar_ci(ramo)
            except Falha:
                # Sem CI aberto, o ramo volta ao que era: a próxima rodada tenta de novo.
                r.git("push", "-q", "--force", r.gitlab, f"{antigo or ''}:refs/heads/{ramo}")
                raise
        if not mudou:
            print("espelho em dia")


def insistir(url: str, *args, dormir=time.sleep) -> tuple[int, bytes]:
    """Três tentativas quando a rede ou o servidor falha."""
    for n in range(3):
        if n:
            dormir(PAUSA_S)
        codigo, corpo = pedir(url, *args)
        if 0 < codigo < 500 and codigo != 429:
            break
    return codigo, corpo


def iniciar_ci(ramo: str, dormir=time.sleep) -> None:
    """Envio com o token do job não abre pipeline; o gatilho do projeto abre."""
    codigo, _ = insistir(
        f"{os.environ['CI_API_V4_URL']}/projects/{os.environ['CI_PROJECT_ID']}/trigger/pipeline",
        "POST",
        {"token": _segredo("GATILHO_CI_TOKEN"), "ref": ramo},
        dormir=dormir,
    )
    if codigo != 201:
        raise Falha(f"o GitLab respondeu {codigo} ao abrir o CI de {ramo}")
    print(f"{ramo}: CI aberto")


# --- promover e conferir -----------------------------------------------------


def _ambiente() -> tuple[str, str, str, str]:
    ramo, sha = os.environ["CI_COMMIT_BRANCH"], os.environ["CI_COMMIT_SHA"]
    if ramo not in AMBIENTES or ramo not in alvos():
        raise Falha(f"o ramo {ramo} não está ligado em ENTREGA_ALVOS")
    return ramo, sha, *AMBIENTES[ramo]


def promover() -> None:
    ramo, sha, publicado, _ = _ambiente()
    with repositorio() as r:
        if not r.contem(r.cabeca(ramo), sha):
            raise Falha(f"{sha[:7]} não está em {ramo} no GitHub")
        r.traz(sha)
        # A automação só passa a usar um commit que o CI aprovou: um erro aqui
        # travaria a própria entrega. Vale o da main; sem ela ligada, o da develop.
        if ramo == next(x for x in AMBIENTES if x in alvos()):
            r.git("push", "-q", "--force", r.gitlab, f"{sha}:refs/heads/{RAMO_AUTOMACAO}")
        no_ar = r.cabeca(publicado)
        if r.contem(no_ar, sha):
            print(f"{publicado} já está em {no_ar[:7]}")
            return
        # Sem force: o GitHub recusa se for voltar para trás.
        r.git("push", "-q", GITHUB, f"{sha}:refs/heads/{publicado}")
        print(f"{publicado} -> {sha[:7]}; o webhook do Dokploy publica a partir daqui")


def saude(base: str, ler=None) -> dict:
    codigo, corpo = (ler or pedir)(f"{base}/health")
    try:
        return json.loads(corpo) if codigo == 200 else {}
    except ValueError:
        return {}


def conferir(dormir=time.sleep, relogio=time.monotonic) -> None:
    _, sha, _, base = _ambiente()
    fim = relogio() + ESPERA_S
    with repositorio() as r:
        while True:
            s = saude(base)
            servido = s.get("commit") or ""
            # Com o cache frio, abrir o Radar dispara coletas simultâneas: espera aquecer.
            # "snapshot" também serve: fonte externa fora do ar não impede publicar nem reverter.
            if s.get("status") == "ok" and s.get("feed") in ("live+snapshot", "snapshot") and len(servido) == 40 and r.contem(servido, sha):
                break
            if relogio() >= fim:
                raise Falha(
                    f"{base} serve {servido[:7] or 'commit desconhecido'}, esperado {sha[:7]} "
                    f"(status {s.get('status', 'sem resposta')}, fontes {s.get('feed', 'sem resposta')})"
                )
            dormir(PAUSA_S)
    if s["feed"] == "snapshot":
        print("aviso: fontes externas fora do ar; a base gravada está servindo")
    for rota in ("/", "/equipe", "/territorial/municipalities"):
        codigo, corpo = insistir(base + rota, dormir=dormir)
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
    with repositorio() as r:
        for ramo, (_, base) in AMBIENTES.items():
            if ramo not in alvos():
                continue
            esperado = r.cabeca(ramo)
            r.traz(esperado)
            s = saude(base, insistir)
            if s.get("status") != "ok":
                problemas.append(f"{base}: /health não está verde")
                continue
            p = divergencia(s.get("commit") or "", esperado, datetime.now(timezone.utc) - r.data(esperado))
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
