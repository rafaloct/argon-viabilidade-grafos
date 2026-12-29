"""Servidor MCP da transparência municipal do Tocantins, por entrada e saída padrão.

    pip install -r integrations/mcp_transparencia/requirements.txt
    python -m integrations.mcp_transparencia.servidor

Só leitura, só dado público, sem credencial. A lógica toda está em ``src/transparencia``.
"""

from __future__ import annotations

from typing import Any, Optional

from mcp.server.mcpserver import MCPServer

from src.transparencia import servico
from src.transparencia.cliente import Cliente

mcp = MCPServer("transparencia-to", instructions=(
    "Portais de transparência dos 139 municípios do Tocantins. Comece por obter_info_portal. Situação api_pendente ou sem_adaptador quer dizer que "
    "não há leitura possível: não suponha número nem endereço. Total nulo ou resposta sem registros não prova que não exista registro."))
_cliente = Cliente()


@mcp.tool()
def listar_municipios(situacao: str = "", sistema: str = "") -> dict[str, Any]:
    """Municípios com a situação da API e o sistema do portal. situacao: confirmada, api_pendente ou sem_adaptador."""
    return servico.listar_municipios(situacao, sistema)


@mcp.tool()
def obter_info_portal(municipio: str) -> dict[str, Any]:
    """Portal, sistema, evidência, documentação e rotas de um município, pelo nome ou código do IBGE."""
    return servico.obter_info_portal(municipio)


@mcp.tool()
async def consultar_dados_abertos(municipio: str, recurso: str, ano: Optional[int] = None, pagina: int = 1, por_pagina: int = 15,
                                  abertas: bool = False) -> dict[str, Any]:
    """Lê um recurso no portal agora. recurso: licitacoes, contratos, dispensas, convenios, leis, estrutura ou ouvidoria."""
    return await servico.consultar_dados_abertos(_cliente, municipio, recurso, ano, pagina, por_pagina, abertas)


@mcp.tool()
async def chamar_endpoint_customizado(municipio: str, rota: str, parametros: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    """Chama uma rota de leitura que a documentação daquele portal descreve. As rotas aceitas saem em obter_info_portal."""
    return await servico.chamar_endpoint_customizado(_cliente, municipio, rota, parametros)


if __name__ == "__main__":
    mcp.run()
