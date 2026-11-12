"""Cria Codespaces user secrets para os tokens dos MCPs do gateway ipex.

Lê os Bearer tokens de ~/.gemini/config/mcp_config.json (Antigravity),
criptografa com libsodium sealed box (chave pública do usuario) e faz
PUT /user/codespaces/secrets/{name} via GitHub API.

Uso: python scripts/codespaces/push_mcp_secrets.py [--dry-run]
Nunca imprime valores de segredos.
"""
import base64
import json
import os
import subprocess
import sys
import urllib.request

import nacl.public

API = "https://api.github.com"
REPO = "rafaloct/argon-viabilidade-grafos"
BASE = f"/repos/{REPO}/codespaces/secrets"
CFG = os.path.expanduser("~/.gemini/config/mcp_config.json")
DRY = "--dry-run" in sys.argv

# servidor -> (env var do Codespaces secret, caminho /mcp/<nome>)
SERVERS = {
    "dokploy": "MCP_DOKPLOY_TOKEN",
    "ipex-cloudflare": "MCP_IPEX_CLOUDFLARE_TOKEN",
    "github": "MCP_GITHUB_TOKEN",
    "dados": "MCP_DADOS_TOKEN",
    "n8n": "MCP_N8N_TOKEN",
    "mercadopago": "MCP_MERCADOPAGO_TOKEN",
    "youtube": "MCP_YOUTUBE_TOKEN",
    "google": "MCP_GOOGLE_TOKEN",
    "rag": "MCP_RAG_TOKEN",
    "figma": "MCP_FIGMA_TOKEN",
}
# mapeia nome logico -> chave usada no config local do Antigravity
LOCAL_KEY = {"ipex-cloudflare": "cloudflare"}


def gh_token() -> str:
    env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GH_TOKEN")}
    return subprocess.run(
        ["gh", "auth", "token"], capture_output=True, text=True, env=env, check=True
    ).stdout.strip()


def api(token: str, method: str, path: str, body: dict | None = None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read()
        return r.status, (json.loads(raw) if raw else {})


def main() -> int:
    cfg = json.load(open(CFG, encoding="utf-8"))
    servers = cfg.get("mcpServers", cfg)
    pub_status, pub = api(gh_token(), "GET", f"{BASE}/public-key")
    if pub_status != 200:
        print(f"ERRO public-key: HTTP {pub_status} {pub}")
        return 1
    pk = nacl.public.PublicKey(base64.b64decode(pub["key"]))
    box = nacl.public.SealedBox(pk)

    ok = fail = 0
    for name, env_name in SERVERS.items():
        local = LOCAL_KEY.get(name, name)
        entry = servers.get(local)
        if not entry:
            print(f"SKIP {name}: nao encontrado em {CFG} (chave '{local}')")
            fail += 1
            continue
        token = (entry.get("headers") or {}).get("Authorization", "")
        if not token.startswith("Bearer "):
            print(f"SKIP {name}: sem header Authorization")
            fail += 1
            continue
        value = token[len("Bearer "):].strip()
        if DRY:
            print(f"DRY {env_name}: selaria token de '{local}' ({len(value)} chars)")
            ok += 1
            continue
        sealed = base64.b64encode(box.encrypt(value.encode())).decode()
        status, resp = api(
            gh_token(),
            "PUT",
            f"{BASE}/{env_name}",
            {"encrypted_value": sealed, "key_id": pub["key_id"]},
        )
        if status in (201, 204):
            print(f"OK {env_name} <- '{local}'")
            ok += 1
        else:
            print(f"ERRO {env_name}: HTTP {status} {resp}")
            fail += 1
    print(f"fim: {ok} ok, {fail} falhas{' (dry-run)' if DRY else ''}")
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
