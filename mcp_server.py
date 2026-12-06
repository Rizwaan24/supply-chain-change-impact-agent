"""MCP server exposing read-only supply chain graph tools.

Any MCP client can use it (the agent in agent.py, Claude Desktop, MCP Inspector).
Run directly for stdio: python mcp_server.py
"""
from mcp.server.fastmcp import FastMCP

from kg import queries

mcp = FastMCP("supply-chain-graph")


@mcp.tool()
def find_entity(text: str) -> dict:
    """Look up suppliers, components, products, factories or orders by partial ID or name.
    Use this first when the user gives a name instead of an ID."""
    return queries.find_entity(text)


@mcp.tool()
def supplier_disruption_impact(supplier_id: str) -> dict:
    """If a supplier stops delivering, return the components with no active alternative supplier,
    plus the affected products, factories, production processes and open customer orders, with evidence paths."""
    return queries.supplier_disruption_impact(supplier_id)


@mcp.tool()
def component_change_impact(component_id: str) -> dict:
    """If a component changes or becomes unavailable, return every product using it, plus the
    affected factories, production processes and open customer orders, with evidence paths."""
    return queries.component_change_impact(component_id)


@mcp.tool()
def component_alternatives(component_id: str) -> dict:
    """List all suppliers for a component with their status, preferred flag and lead time."""
    return queries.component_alternatives(component_id)


@mcp.tool()
def single_source_components() -> dict:
    """List components with at most one active supplier (a supply risk business rule)."""
    return queries.single_source_components()


if __name__ == "__main__":
    mcp.run()
