"""Tool-calling agent that reaches the knowledge graph only through the MCP server.

The agent starts mcp_server.py over stdio, converts its MCP tools into OpenAI
function schemas, and loops: model -> tool calls -> model, until it answers.
"""
import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from openai import OpenAI

import config

SERVER = Path(__file__).resolve().parent / "mcp_server.py"
MAX_STEPS = 6

SYSTEM_PROMPT = """You are a supply chain impact analyst for an industrial manufacturer.
You answer questions about suppliers, components, products, factories, production processes and customer orders.

Rules:
- Use the tools for every fact. Never answer from your own knowledge or guess IDs.
- If the user gives a name, call find_entity first to get the ID.
- If a tool returns an error or nothing relevant, say clearly that the data does not show it. Do not speculate.
- If the question is about something the graph does not contain (costs, energy, weather, people), say it is outside the available data.
- For a supplier disruption, separate components that are blocked (no active alternative) from those covered by an alternative supplier.
- List EVERY affected product ID and open order ID explicitly, written exactly as in the tool results and wrapped in backticks (e.g. `PRD-003`, `ORD-10012`).
- End with a short "Evidence" section quoting a few evidence paths from the tool results.
Keep answers concise and business-focused."""


def _to_openai_tools(mcp_tools) -> list[dict]:
    return [{"type": "function", "function": {"name": t.name, "description": t.description or "",
                                              "parameters": t.inputSchema}} for t in mcp_tools]


async def ask(question: str) -> dict:
    """Answer one question. Returns {"answer": str, "trace": [tool calls with args and results]}."""
    client = OpenAI()
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env=dict(os.environ))
    trace: list[dict] = []
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = _to_openai_tools((await session.list_tools()).tools)
            messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]

            for _ in range(MAX_STEPS):
                msg = client.chat.completions.create(model=config.OPENAI_MODEL, messages=messages,
                                                     tools=tools).choices[0].message
                if not msg.tool_calls:
                    return {"answer": msg.content or "", "trace": trace}

                messages.append({"role": "assistant", "content": msg.content, "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls]})
                for tc in msg.tool_calls:
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                        result = await session.call_tool(tc.function.name, args)
                        text = "".join(c.text for c in result.content if getattr(c, "type", "") == "text")
                    except Exception as exc:  # invalid arguments or tool failure go back to the model
                        args, text = tc.function.arguments, json.dumps({"error": f"Tool call failed: {exc}"})
                    trace.append({"tool": tc.function.name, "args": args, "result": text})
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": text})

    return {"answer": "I stopped after too many tool steps without reaching an answer.", "trace": trace}


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "If Cobalt Metals stops delivering, which open customer orders are at risk?"
    out = asyncio.run(ask(q))
    print(out["answer"])
    print(f"\n[{len(out['trace'])} tool call(s): {', '.join(t['tool'] for t in out['trace'])}]")
