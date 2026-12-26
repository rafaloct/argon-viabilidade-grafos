import os, shutil, httpx
from datetime import date
from src import embrapa_agroapi as a
def p(*x): print("PROVA-EMBRAPA", *x, flush=True)
def usadas(): return a.situacao()["usadas"]
enviar = a._enviar
def espiar(api, metodo, caminho, **k):
    r = enviar(api, metodo, caminho, **k)
    try:
        j = r.json()
        d = j.get("data", j) if isinstance(j, dict) else j
        i = d[0] if isinstance(d, list) and d else d
        p("real", api, r.status_code, r.headers.get("content-type"), "topo", sorted(j) if isinstance(j, dict) else type(j).__name__,
          "itens", len(d) if isinstance(d, list) else "-", "campos", sorted(i) if isinstance(i, dict) else type(i).__name__,
          "validade" if api == "token" else "exemplo", j.get("expires_in") if api == "token" else str(i)[:420])
    except Exception as e: p("real", api, r.status_code, "corpo ilegivel", type(e).__name__)
    return r
a._enviar = espiar
a.VARIAVEIS_CLIMA = {"apcpsfc": a.VARIAVEIS_CLIMA["apcpsfc"]}
def soja():
    s = [c for c in a.culturas()["dados"] if c["nome"].upper().startswith("SOJA")]
    p("culturas", len(a.culturas()["dados"]), "soja", s[:3]); return s[0]["id"]
def tudo():
    for nome, f in (("zarc", lambda: a.zarc("Palmas", soja(), date(2026, 11, 5))), ("clima", lambda: a.clima("Palmas"))):
        antes = usadas()
        try:
            r = f(); q = r.get("plantio") or {}
            p(nome, "ok gastou", usadas() - antes, "desatualizado", r["desatualizado"], "em", r["consultado_em"],
              len(r.get("janelas", [])), "janelas", str(q.get("riscos", ""))[:260], r.get("rodada", ""), str(r.get("series", ""))[:300])
        except (a.AgroIndisponivel, a.AgroEntradaInvalida) as e: p(nome, "falhou", getattr(e, "motivo", "entrada"), "gastou", usadas() - antes)
        except Exception as e: p(nome, "erro", type(e).__name__)
try:
    s = a.situacao(); p("inicio", s)
    if s["ativa"] and (s["usadas"] == 0 or a._ler_cache("clima:rodadas")):
        tudo(); p("segunda vez"); tudo(); p("fim", a.situacao())
        copia = "/tmp/prova.sqlite3"; shutil.copy(os.environ["EMBRAPA_AGROAPI_ESTADO_PATH"], copia)
        os.environ["EMBRAPA_AGROAPI_ESTADO_PATH"] = copia; a._em_volume = lambda _: True
        def cair(_): raise httpx.ConnectError("simulado")
        a._transporte = httpx.MockTransport(cair); t = a._agora(); a._agora = lambda: t + 31 * a.DIA
        r = a.zarc("Palmas", next(c["id"] for c in a.culturas()["dados"] if c["nome"].upper().startswith("SOJA")))
        p("stale em copia, sem rede: desatualizado", r["desatualizado"], "janelas", len(r["janelas"])); os.remove(copia)
except Exception as e: p("interrompida", type(e).__name__, getattr(e, "motivo", ""))
