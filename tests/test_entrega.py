"""Entrega: commit em /health, sincronização, trava do CI e vigia (sem rede)."""

import json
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
AGORA = datetime(2026, 12, 27, 3, 0, tzinfo=timezone.utc)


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
    assert pub["rules"] == [{"if": '$CI_COMMIT_BRANCH == "main" || $CI_COMMIT_BRANCH == "develop"'}]
    assert ci[".entrega"]["interruptible"] is False and ci["default"]["interruptible"] is True
    assert not any("allow_failure" in j for j in ci.values() if isinstance(j, dict))
    texto = (RAIZ / ".gitlab-ci.yml").read_text(encoding="utf-8")
    assert "ssh" not in texto.lower()


def test_builds_web_nao_fazem_o_ensaio_de_webassembly():
    for arq in (".gitlab-ci.yml", "Dockerfile"):
        linhas = [x for x in (RAIZ / arq).read_text(encoding="utf-8").splitlines() if "flutter build web" in x]
        assert linhas and all("--no-wasm-dry-run" in x for x in linhas)


# --- GitHub de mentira -------------------------------------------------------


@pytest.fixture
def gh(monkeypatch):
    class GH:
        cabecas = {"main": (A, AGORA), "develop": (B, AGORA), "publicado/producao": (A, AGORA)}
        prs, compara, patch, chamadas = [], "ahead", 200, []

        def __call__(self, caminho, metodo="GET", dados=None):
            self.chamadas.append((metodo, caminho, dados))
            if metodo == "PATCH":
                return self.patch, None
            if caminho.startswith("pulls"):
                return 200, self.prs
            if caminho.startswith("compare/"):
                return 200, {"status": self.compara}
            ramo = caminho.split("/", 1)[1].replace("%2F", "/")
            sha, quando = self.cabecas[ramo]
            return 200, {"sha": sha, "commit": {"committer": {"date": quando.isoformat().replace("+00:00", "Z")}}}

    g = GH()
    g.chamadas = []
    monkeypatch.setattr(entrega, "github", g)
    monkeypatch.setenv("CI_COMMIT_BRANCH", "main")
    monkeypatch.setenv("CI_COMMIT_SHA", A)
    return g


def test_sincroniza_main_develop_e_so_pr_recente_deste_repositorio(gh):
    c, d = "c" * 40, "d" * 40
    gh.cabecas = {**gh.cabecas, c: (c, AGORA - timedelta(hours=1)), d: (d, AGORA - timedelta(days=3))}
    pr = lambda n, sha, repo: {"number": n, "head": {"sha": sha, "repo": {"full_name": repo}}}
    gh.prs = [pr(7, c, entrega.REPO), pr(8, d, entrega.REPO), pr(9, c, "alguem/copia"), {"number": 10, "head": {"sha": c, "repo": None}}]
    assert entrega.ramos_do_github(AGORA) == {"main": A, "develop": B, "pr-7": c}


def test_promove_sem_forcar_e_recusa_commit_fora_do_ramo(gh):
    entrega.promover()
    assert gh.chamadas[-1] == ("PATCH", "git/refs/heads/publicado/producao", {"sha": A, "force": False})
    gh.cabecas = {**gh.cabecas, "main": (B, AGORA)}
    gh.compara = "diverged"
    gh.chamadas.clear()
    with pytest.raises(entrega.Falha, match="não está em main"):
        entrega.promover()
    assert not [c for c in gh.chamadas if c[0] == "PATCH"]


def test_promover_trata_recusa_do_github(gh):
    gh.patch = 422
    entrega.promover()  # o publicado já contém o commit
    gh.patch = 403
    with pytest.raises(entrega.Falha, match="403"):
        entrega.promover()


def test_ramo_comum_nao_publica(gh, monkeypatch):
    monkeypatch.setenv("CI_COMMIT_BRANCH", "pr-7")
    with pytest.raises(entrega.Falha):
        entrega.promover()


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
    ok = {"status": "ok", "feed": "live+snapshot", "commit": A}
    vistos = _site(monkeypatch, [{**ok, "commit": None}, {**ok, "feed": "inicializando"}, ok])
    entrega.conferir(dormir=lambda s: None)
    assert [v.rsplit(".cloud", 1)[1] for v in vistos] == ["/health"] * 3 + ["/", "/equipe", "/territorial/municipalities"]


@pytest.mark.parametrize("saude, telas", [({"commit": B}, 200), ({"commit": None}, 200), ({"commit": A}, 502)])
def test_confere_falha_com_commit_errado_ou_tela_fora(gh, monkeypatch, saude, telas):
    gh.compara = "diverged"
    _site(monkeypatch, [{"status": "ok", "feed": "live+snapshot", **saude}], telas)
    tempo = iter(range(0, 10**6, 600))
    with pytest.raises(entrega.Falha):
        entrega.conferir(dormir=lambda s: None, relogio=lambda: next(tempo))


def test_vigia_avisa_so_depois_da_carencia(gh, monkeypatch):
    assert entrega.divergencia(A, A, timedelta(days=9)) == ""
    assert entrega.divergencia(B, A, timedelta(minutes=20)) == ""
    assert "esperado aaaaaaa há 90 min" in entrega.divergencia(B, A, timedelta(minutes=90))
    assert "desconhecido" in entrega.divergencia("", A, timedelta(minutes=90))
    antigo = datetime.now(timezone.utc) - timedelta(hours=3)
    gh.cabecas = {"main": (A, antigo), "develop": (B, antigo)}
    _site(monkeypatch, [{"status": "ok", "commit": A}])  # staging serve o commit da main
    with pytest.raises(entrega.Falha) as e:
        entrega.vigiar()
    assert "staging-dto" in str(e.value) and "desenvolveto.ipex" not in str(e.value)


def test_falha_nunca_mostra_o_token(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ENTREGA_TOKEN", "token-de-teste-123")
    monkeypatch.setattr(entrega.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("token-de-teste-123")))
    assert entrega.main(["vigiar"]) == 1
    monkeypatch.delenv("GITHUB_ENTREGA_TOKEN")
    assert entrega.main(["vigiar"]) == 1
    saida = capsys.readouterr().out
    assert "token-de-teste-123" not in saida and "ausente" in saida


def test_sincronizar_com_git_de_verdade(gh, monkeypatch, tmp_path, capsys):
    """Commit idêntico no espelho, sem reenviar o que já está lá."""
    import subprocess

    def g(*a, cwd=tmp_path):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()

    g("init", "-q", "-b", "main", "origem")
    (tmp_path / "origem/x").write_text("1")
    g("add", ".", cwd=tmp_path / "origem")
    g("commit", "-qm", "um", cwd=tmp_path / "origem")
    sha = g("rev-parse", "HEAD", cwd=tmp_path / "origem")
    g("init", "-q", "--bare", "espelho.git")
    real = entrega._git
    monkeypatch.setattr(entrega, "_git", lambda p, *a, **k: real(p, *[str(tmp_path / "origem") if x.startswith("https://github.com") else x for x in a], **k))
    for k, v in {"CI_SERVER_URL": str(tmp_path), "CI_PROJECT_PATH": "espelho", "CI_JOB_TOKEN": "x", "GITHUB_ENTREGA_TOKEN": "y"}.items():
        monkeypatch.setenv(k, v)
    gh.cabecas = {"main": (sha, AGORA), "develop": (sha, AGORA)}
    abertos = []
    monkeypatch.setattr(entrega, "iniciar_ci", abertos.append)
    entrega.sincronizar()
    assert abertos == ["main", "develop"]
    assert {x.split()[1]: x.split()[0] for x in g("ls-remote", "--heads", "espelho.git").splitlines()} == {
        f"refs/heads/{r}": sha for r in ("main", "develop", "automacao")
    }
    entrega.sincronizar()
    assert abertos == ["main", "develop"] and "espelho em dia" in capsys.readouterr().out
