"""Entrega: commit em /health, sincronização, trava do CI e vigia (sem rede)."""

import base64
import http.client
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from scripts import entrega
from src import commit_publicado
from src.api import app

RAIZ = Path(__file__).resolve().parents[1]
A, B = "a" * 40, "b" * 40


# --- commit publicado --------------------------------------------------------


def test_le_o_commit_do_git_solto_compactado_e_solto_do_ramo(tmp_path):
    (tmp_path / "HEAD").write_text("ref: refs/heads/publicado/producao\n")
    assert commit_publicado.ler_git(tmp_path) == ""
    (tmp_path / "packed-refs").write_text(f"# pack-refs\n{B} refs/heads/outro\n{A} refs/heads/publicado/producao\n")
    assert commit_publicado.ler_git(tmp_path) == A
    ref = tmp_path / "refs/heads/publicado/producao"
    ref.parent.mkdir(parents=True)
    ref.write_text(B + "\n")
    assert commit_publicado.ler_git(tmp_path) == B  # o solto é o mais novo
    (tmp_path / "HEAD").write_text(A)
    assert commit_publicado.ler_git(tmp_path) == A


def test_health_mostra_o_commit_e_nunca_texto_estranho(tmp_path, monkeypatch):
    for conteudo, esperado in ((A, A), ("", None), ("segredo qualquer", None)):
        arq = tmp_path / "COMMIT"
        arq.write_text(conteudo)
        monkeypatch.setattr(commit_publicado, "ARQUIVO", arq)
        commit_publicado.atual.cache_clear()
        assert TestClient(app).get("/health").json()["commit"] == esperado
    commit_publicado.atual.cache_clear()


# --- pipeline ----------------------------------------------------------------


def test_pipeline_so_publica_com_os_quatro_verdes():
    ci = yaml.safe_load((RAIZ / ".gitlab-ci.yml").read_text(encoding="utf-8"))
    pub = ci["publicar"]
    assert set(pub["needs"]) == {"verify-python", "verify-flutter", "build-web", "build-aab-debug"}
    # Cada ambiente precisa estar ligado; a produção ainda não está.
    assert [r["if"] for r in pub["rules"]] == [
        f'$CI_COMMIT_BRANCH == "{x}" && $ENTREGA_ALVOS =~ /\\b{x}\\b/' for x in ("develop", "main")
    ]
    assert ci["variables"]["ENTREGA_ALVOS"] == "develop"
    # As chaves têm o escopo do ambiente "entrega": teste e build não entram nele.
    com_chave = {k for k, j in ci.items() if isinstance(j, dict) and j.get("extends") == ".entrega"}
    assert com_chave == {"sincronizar", "vigiar", "publicar"}
    assert ci[".entrega"]["environment"] == {"name": "entrega", "action": "access"}
    assert [k for k, j in ci.items() if isinstance(j, dict) and "environment" in j] == [".entrega"]
    assert ci[".entrega"]["interruptible"] is False and ci["default"]["interruptible"] is True
    assert not any("allow_failure" in j for j in ci.values() if isinstance(j, dict))
    texto = (RAIZ / ".gitlab-ci.yml").read_text(encoding="utf-8")
    assert "ssh" not in texto.lower()


def test_builds_web_nao_fazem_o_ensaio_de_webassembly():
    for arq in (".gitlab-ci.yml", "Dockerfile"):
        linhas = [x for x in (RAIZ / arq).read_text(encoding="utf-8").splitlines() if "flutter build web" in x]
        assert linhas and all("--no-wasm-dry-run" in x for x in linhas)


# --- git de verdade no lugar do GitHub e do espelho ---------------------------


class Origem:
    def __init__(self, pasta: Path) -> None:
        self.pasta = pasta
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        self.commit("inicio")

    def git(self, *a, quando=None):
        amb = {**os.environ, **({"GIT_COMMITTER_DATE": quando.isoformat()} if quando else {})}
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=self.pasta, env=amb, check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, texto, ramo="main", quando=None):
        if ramo != self.git("branch", "--show-current"):
            self.git("checkout", "-q", *([] if self.sha(f"refs/heads/{ramo}") else ["-b"]), ramo)
        (self.pasta / "x").write_text(texto)
        self.git("add", ".")
        self.git("commit", "-qm", texto, quando=quando)
        return self.git("rev-parse", "HEAD")

    def sha(self, ref):
        return self.git("for-each-ref", "--format=%(objectname)", ref)


@pytest.fixture
def gh(monkeypatch, tmp_path):
    (tmp_path / "origem").mkdir()
    o = Origem(tmp_path / "origem")
    subprocess.run(["git", "init", "-q", "--bare", "espelho.git"], cwd=tmp_path, check=True)
    monkeypatch.setattr(entrega, "GITHUB", str(o.pasta))
    chave = base64.b64encode(b"chave-de-teste").decode()
    for k, v in {
        "CI_SERVER_URL": str(tmp_path), "CI_PROJECT_PATH": "espelho", "CI_JOB_TOKEN": "x",
        "GITHUB_ENTREGA_CHAVE": chave, "ENTREGA_ALVOS": "main,develop,prs", "CI_COMMIT_BRANCH": "main",
        "CI_COMMIT_SHA": o.sha("refs/heads/main"),
    }.items():
        monkeypatch.setenv(k, v)
    o.git("branch", "develop")
    o.git("branch", "publicado/producao")
    o.git("branch", "publicado/staging")
    o.espelho = lambda: {
        x.split("refs/heads/")[1]: x.split()[0]
        for x in subprocess.run(["git", "ls-remote", "--heads", "espelho.git"], cwd=tmp_path, capture_output=True, text=True).stdout.splitlines()
    }
    return o


def test_sincroniza_o_mesmo_commit_e_nao_repete(gh, monkeypatch, capsys):
    abertos = []
    monkeypatch.setattr(entrega, "iniciar_ci", abertos.append)
    velho = gh.commit("velho", "velho", datetime.now(timezone.utc) - timedelta(days=3))
    gh.git("checkout", "-q", "main")
    novo = gh.commit("novo", "novo")
    gh.git("update-ref", "refs/pull/7/head", novo)
    gh.git("update-ref", "refs/pull/8/head", velho)  # parado há dias
    gh.git("update-ref", "refs/pull/9/head", gh.sha("refs/heads/main"))  # já está na main
    de_fora = gh.commit("de fora", "fora")
    gh.git("update-ref", "refs/pull/10/head", de_fora)
    gh.git("checkout", "-q", "main")
    gh.git("branch", "-qD", "fora")  # não é ramo deste repositório
    entrega.sincronizar()
    principal = gh.sha("refs/heads/main")
    assert gh.espelho() == {"main": principal, "develop": principal, "pr-7": novo}
    assert abertos == ["main", "develop", "pr-7"]
    entrega.sincronizar()
    assert len(abertos) == 3 and "espelho em dia" in capsys.readouterr().out


def test_so_staging_ligado_nao_encosta_na_producao(gh, monkeypatch):
    abertos = []
    monkeypatch.setattr(entrega, "iniciar_ci", abertos.append)
    monkeypatch.setenv("ENTREGA_ALVOS", "develop")
    gh.commit("na main", "main")
    d = gh.commit("na develop", "develop")
    entrega.sincronizar()
    assert gh.espelho() == {"develop": d} and abertos == ["develop"]
    antes = gh.sha("refs/heads/publicado/producao")
    monkeypatch.setenv("CI_COMMIT_SHA", gh.sha("refs/heads/main"))
    for f in (entrega.promover, entrega.conferir):
        with pytest.raises(entrega.Falha, match="não está ligado"):
            f()
    assert gh.sha("refs/heads/publicado/producao") == antes


def test_ci_que_nao_abre_e_tentado_na_rodada_seguinte(gh, monkeypatch):
    monkeypatch.setenv("ENTREGA_ALVOS", "develop")
    antes = gh.sha("refs/heads/develop")
    monkeypatch.setattr(entrega, "iniciar_ci", lambda ramo: None)
    entrega.sincronizar()
    novo = gh.commit("novo", "develop")

    def cai(ramo):
        raise entrega.Falha("o GitLab respondeu 502")

    monkeypatch.setattr(entrega, "iniciar_ci", cai)
    with pytest.raises(entrega.Falha):
        entrega.sincronizar()
    assert gh.espelho() == {"develop": antes}
    abertos = []
    monkeypatch.setattr(entrega, "iniciar_ci", abertos.append)
    entrega.sincronizar()
    assert gh.espelho() == {"develop": novo} and abertos == ["develop"]


def test_automacao_so_recebe_commit_aprovado_e_da_fonte_certa(gh, monkeypatch):
    novo = gh.commit("novo", "main")
    monkeypatch.setenv("CI_COMMIT_SHA", novo)
    entrega.promover()
    assert gh.espelho() == {"automacao": novo}
    # Com a main ligada, a develop publica o staging mas não troca a automação.
    dev = gh.commit("dev", "develop")
    monkeypatch.setenv("CI_COMMIT_BRANCH", "develop")
    monkeypatch.setenv("CI_COMMIT_SHA", dev)
    entrega.promover()
    assert gh.sha("refs/heads/publicado/staging") == dev and gh.espelho() == {"automacao": novo}
    monkeypatch.setenv("ENTREGA_ALVOS", "develop")
    entrega.promover()
    assert gh.espelho() == {"automacao": dev}


def test_insiste_so_quando_a_falha_e_passageira(monkeypatch):
    respostas = [0, 502, 201]
    monkeypatch.setattr(entrega, "pedir", lambda *a: (respostas.pop(0), b""))
    assert entrega.insistir("u", dormir=lambda s: None)[0] == 201
    respostas[:] = [401, 201]
    assert entrega.insistir("u", dormir=lambda s: None)[0] == 401 and respostas == [201]


def test_resposta_cortada_conta_como_fora_do_ar(monkeypatch):
    def corta(*a, **k):
        raise http.client.IncompleteRead(b"")

    monkeypatch.setattr(entrega.urllib.request, "urlopen", corta)
    assert entrega.pedir("https://exemplo.invalid") == (0, b"")


@pytest.mark.parametrize("valor", ["producao", "develop;main"])
def test_alvo_desconhecido_e_recusado(monkeypatch, valor):
    monkeypatch.setenv("ENTREGA_ALVOS", valor)
    with pytest.raises(entrega.Falha):
        entrega.alvos()


def test_promove_para_frente_e_recusa_commit_fora_do_ramo(gh, monkeypatch, capsys):
    velho = gh.sha("refs/heads/main")
    novo = gh.commit("novo")
    monkeypatch.setenv("CI_COMMIT_SHA", novo)
    entrega.promover()
    assert gh.sha("refs/heads/publicado/producao") == novo
    monkeypatch.setenv("CI_COMMIT_SHA", velho)  # CI atrasado de um commit antigo
    entrega.promover()
    assert gh.sha("refs/heads/publicado/producao") == novo and "já está em" in capsys.readouterr().out
    monkeypatch.setenv("CI_COMMIT_SHA", gh.commit("solto", "outro"))
    with pytest.raises(entrega.Falha, match="não está em main"):
        entrega.promover()
    assert gh.sha("refs/heads/publicado/producao") == novo


def test_promover_nunca_forca(gh, monkeypatch):
    desvio = gh.commit("desvio", "publicado/producao")
    monkeypatch.setenv("CI_COMMIT_SHA", gh.commit("novo", "main"))
    with pytest.raises(entrega.Falha, match="push"):
        entrega.promover()
    assert gh.sha("refs/heads/publicado/producao") == desvio


def _site(monkeypatch, saudes, telas=200):
    vistos = []

    def pedir(url, *a, **k):
        vistos.append(url)
        if url.endswith("/health"):
            s = saudes.pop(0) if len(saudes) > 1 else saudes[0]
            return 200, json.dumps(s).encode()
        return telas, b"x" * 500

    monkeypatch.setattr(entrega, "pedir", pedir)
    return vistos


def test_confere_espera_o_commit_e_o_aquecimento_antes_das_telas(gh, monkeypatch):
    ok = {"status": "ok", "feed": "live+snapshot", "commit": gh.sha("refs/heads/main")}
    vistos = _site(monkeypatch, [{**ok, "commit": None}, {**ok, "feed": "inicializando"}, ok])
    entrega.conferir(dormir=lambda s: None)
    assert [v.rsplit(".cloud", 1)[1] for v in vistos] == ["/health"] * 3 + ["/", "/equipe", "/territorial/municipalities"]


def test_fonte_externa_fora_do_ar_nao_impede_a_entrega(gh, monkeypatch, capsys):
    _site(monkeypatch, [{"status": "ok", "feed": "snapshot", "commit": gh.sha("refs/heads/main")}])
    entrega.conferir(dormir=lambda s: None)
    assert "base gravada" in capsys.readouterr().out


@pytest.mark.parametrize("commit, telas", [("outro", 200), (None, 200), ("main", 502)])
def test_confere_falha_com_commit_errado_ou_tela_fora(gh, monkeypatch, commit, telas):
    gh.commit("outro", "outro")
    monkeypatch.setenv("CI_COMMIT_SHA", gh.commit("novo", "main"))
    servido = commit and gh.sha(f"refs/heads/{commit}")
    _site(monkeypatch, [{"status": "ok", "feed": "live+snapshot", "commit": servido}], telas)
    tempo = iter(range(0, 10**6, 600))
    with pytest.raises(entrega.Falha):
        entrega.conferir(dormir=lambda s: None, relogio=lambda: next(tempo))


def test_vigia_avisa_so_depois_da_carencia(gh, monkeypatch):
    assert entrega.divergencia(A, A, timedelta(days=9)) == ""
    assert entrega.divergencia(B, A, timedelta(minutes=20)) == ""
    assert "esperado aaaaaaa há 90 min" in entrega.divergencia(B, A, timedelta(minutes=90))
    assert "desconhecido" in entrega.divergencia("", A, timedelta(minutes=90))
    antigo = datetime.now(timezone.utc) - timedelta(hours=3)
    gh.commit("dev", "develop", antigo)
    _site(monkeypatch, [{"status": "ok", "commit": gh.commit("prod", "main", antigo)}])
    with pytest.raises(entrega.Falha) as e:
        entrega.vigiar()  # o staging serve o commit da main
    assert "staging-dto" in str(e.value) and "desenvolveto.ipex" not in str(e.value)


def _git_que_trava(monkeypatch, comando, vezes):
    """`git comando` estoura o limite nas primeiras `vezes` chamadas."""
    original, chamadas = subprocess.run, []

    def _run(cmd, **k):
        if cmd[:2] == ["git", comando] and "timeout" in k:
            chamadas.append(k["timeout"])
            if len(chamadas) <= vezes:
                raise subprocess.TimeoutExpired(cmd, k["timeout"])
        return original(cmd, **k)

    monkeypatch.setattr(entrega.subprocess, "run", _run)
    return chamadas


def test_download_parado_e_tentado_de_novo(gh, monkeypatch, capsys):
    novo = gh.commit("novo")
    monkeypatch.setenv("CI_COMMIT_SHA", novo)
    chamadas = _git_que_trava(monkeypatch, "fetch", 2)
    entrega.promover()
    assert chamadas[:3] == [entrega.LEITURA_S] * 3
    assert gh.sha("refs/heads/publicado/producao") == novo
    assert "tentando de novo" in capsys.readouterr().out


def test_download_que_nao_volta_falha_sem_publicar(gh, monkeypatch):
    antes = gh.sha("refs/heads/publicado/producao")
    monkeypatch.setenv("CI_COMMIT_SHA", gh.commit("novo"))
    chamadas = _git_que_trava(monkeypatch, "fetch", 99)
    with pytest.raises(entrega.Falha, match="em 3 tentativas"):
        entrega.promover()
    assert len(chamadas) == entrega.TENTATIVAS
    assert gh.sha("refs/heads/publicado/producao") == antes


def test_envio_parado_nao_se_repete(gh, monkeypatch):
    monkeypatch.setenv("CI_COMMIT_SHA", gh.commit("novo"))
    chamadas = _git_que_trava(monkeypatch, "push", 99)
    with pytest.raises(entrega.Falha, match="git push passou de 5 minutos"):
        entrega.promover()
    assert chamadas == [entrega.ENVIO_S]


def test_falha_nunca_mostra_a_chave(gh, monkeypatch, capsys):
    monkeypatch.setattr(entrega, "GITHUB", "/caminho/que/nao/existe")
    assert entrega.main(["vigiar"]) == 1
    monkeypatch.setenv("GITHUB_ENTREGA_CHAVE", "chave-de-teste em texto")
    assert entrega.main(["vigiar"]) == 1
    monkeypatch.delenv("GITHUB_ENTREGA_CHAVE")
    assert entrega.main(["vigiar"]) == 1
    saida = capsys.readouterr().out
    assert "chave-de-teste" not in saida and "base64" in saida and "ausente" in saida
