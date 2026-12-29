# MCP da transparência municipal do Tocantins

Servidor MCP local, só de leitura e sem credencial. Regras, cobertura e limites: `docs/TRANSPARENCIA_MUNICIPAL.md`.

```bash
pip install -r requirements.txt -r integrations/mcp_transparencia/requirements.txt
python -m integrations.mcp_transparencia.servidor
```

Para usar em um agente, com a pasta do repositório como diretório de trabalho:

```json
{"mcpServers": {"transparencia-to": {"command": "python", "args": ["-m", "integrations.mcp_transparencia.servidor"]}}}
```

Atrás de proxy, repasse `HTTPS_PROXY` e `SSL_CERT_FILE` em `env`: o cliente MCP não repassa o ambiente sozinho.

| Ferramenta | Para quê |
|---|---|
| `listar_municipios` | Os 139, com filtro por situação ou sistema |
| `obter_info_portal` | Portal, sistema, evidência, documentação e rotas de um município |
| `consultar_dados_abertos` | Licitações, contratos, dispensas, convênios, leis, estrutura ou ouvidoria |
| `chamar_endpoint_customizado` | Outra rota de leitura, só se a documentação daquele portal a descreve |
