"""MCP server exposing read-only supply chain graph tools.

Two ways to run it:
  python mcp_server.py           stdio, used by the Python agent (agent.py)
  python mcp_server.py --http    Streamable HTTP on $PORT (default 8000) at /mcp,
                                 used by the Next.js app and for deployment.

In HTTP mode, set MCP_AUTH_TOKEN and every request must send
"Authorization: Bearer <token>". /health is open for uptime checks.
"""
import json
import os
import sys

from mcp.server.fastmcp import FastMCP

from kg import queries

# stateless_http + json_response: each request is independent, which suits
# serverless clients (Vercel functions) that open a fresh connection per chat turn.
mcp = FastMCP("supply-chain-graph", stateless_http=True, json_response=True)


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


class BearerAuth:
    """Minimal ASGI middleware: reject HTTP requests without the shared bearer token."""

    def __init__(self, app, token: str | None):
        self.app, self.token = app, token

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            if scope["path"] == "/health":
                return await self._respond(send, 200, {"status": "ok"})
            if self.token:
                auth = dict(scope["headers"]).get(b"authorization", b"").decode()
                if auth != f"Bearer {self.token}":
                    return await self._respond(send, 401, {"error": "unauthorized"})
        await self.app(scope, receive, send)

    @staticmethod
    async def _respond(send, status: int, body: dict):
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json")]})
        await send({"type": "http.response.body", "body": json.dumps(body).encode()})


def run_http():
    import uvicorn

    token = os.getenv("MCP_AUTH_TOKEN")
    if not token:
        print("WARNING: MCP_AUTH_TOKEN is not set, so the HTTP server is open to anyone who can reach it.")
    app = BearerAuth(mcp.streamable_http_app(), token)
    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "8000")))


if __name__ == "__main__":
    run_http() if "--http" in sys.argv else mcp.run()
