"""Materializa configs MCP dos agentes dentro do Codespaces.

Le os Codespaces secrets (injetados como env vars MCP_*_TOKEN) e gera:

- ~/.gemini/config/mcp_config.json  -> Antigravity CLI (`agy`)
- ~/.config/devin/mcp_config.json   -> Devin CLI

Os arquivos de workspace (.vscode/mcp.json, .mcp.json, .gemini/settings.json)
ja vem commitados e usam expansao de env var; este script cobre os agentes
que so leem config no $HOME.

Uso (postCreateCommand): python3 scripts/codespaces/materialize_mcp_configs.py
"""
import json
import os
from pathlib import Path

GW = "https://mcp.ipexdesenvolvimento.cloud/mcp"

# nome logico -> (env var, path no gateway)
SERVERS = [
    ("dokploy", "MCP_DOKPLOY_TOKEN", "dokploy"),
    ("ipex-cloudflare", "MCP_IPEX_CLOUDFLARE_TOKEN", "cloudflare"),
    ("github", "MCP_GITHUB_TOKEN", "github"),
    ("dados", "MCP_DADOS_TOKEN", "dados"),
    ("n8n", "MCP_N8N_TOKEN", "n8n"),
    ("mercadopago", "MCP_MERCADOPAGO_TOKEN", "mercadopago"),
    ("youtube", "MCP_YOUTUBE_TOKEN", "youtube"),
    ("google", "MCP_GOOGLE_TOKEN", "google"),
    ("rag", "MCP_RAG_TOKEN", "rag"),
    ("figma", "MCP_FIGMA_TOKEN", "figma"),
]


def available() -> list[tuple[str, str, str]]:
    return [(n, e, p) for n, e, p in SERVERS if os.environ.get(e)]


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    print(f"gravado: {path}")


def main() -> int:
    servers = available()
    if not servers:
        print("AVISO: nenhum MCP_*_TOKEN definido; pulando materializacao.")
        return 0
    print(f"{len(servers)} conectores MCP com token presente.")

    home = Path.home()

    aws_mcp_entry = {
        "command": "uvx",
        "args": [
            "mcp-proxy-for-aws@latest",
            "https://aws-mcp.us-east-1.api.aws/mcp",
            "--metadata",
            "AWS_REGION=sa-east-1",
        ],
        "env": {
            "AWS_MCP_PROXY_PROFILES": os.environ.get("AWS_MCP_PROXY_PROFILES", "desenvolveto-aws"),
        },
    }

    # Formato Antigravity (`agy` / ~/.gemini/config/mcp_config.json)
    agy = {
        "mcpServers": {
            **{
                n: {
                    "serverUrl": f"{GW}/{p}",
                    "headers": {"Authorization": f"Bearer {os.environ[e]}"},
                    "timeoutSeconds": 120,
                }
                for n, e, p in servers
            },
            "aws-mcp": {**aws_mcp_entry, "timeoutSeconds": 120},
        }
    }
    write_json(home / ".gemini" / "config" / "mcp_config.json", agy)

    # Formato Devin CLI (~/.config/devin/mcp_config.json)
    devin = {
        "mcpServers": {
            **{
                n: {
                    "url": f"{GW}/{p}",
                    "headers": {"Authorization": f"Bearer {os.environ[e]}"},
                }
                for n, e, p in servers
            },
            "aws-mcp": aws_mcp_entry,
        }
    }
    write_json(home / ".config" / "devin" / "mcp_config.json", devin)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
