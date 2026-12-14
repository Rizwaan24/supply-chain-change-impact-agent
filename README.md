# Supply Chain Change Impact Agent

An agentic AI application that answers questions like:

> "If a supplier is disrupted, or a component changes, which products, factories, production processes and customer orders are affected?"

It joins data from four simulated business systems into an enterprise ontology in Neo4j. An LLM agent then answers questions by calling read-only graph tools exposed through an MCP server, and cites the graph evidence for every answer.

**Independent portfolio project. All data is synthetic.**

## Architecture

```
4 messy source systems (CSV)        Procurement, ERP, MES, CRM
        │  data/generate.py
        ▼
Cleaning + ID resolution            pipeline/clean.py  (Pandas, rapidfuzz, resolution log)
        │
        ▼
Neo4j knowledge graph               kg/load.py  (constraints, business rules)  see ONTOLOGY.md
        │
        ▼
MCP server (read-only tools)        mcp_server.py  ->  kg/queries.py (parameterised Cypher)
        │                     │
   stdio│                     │Streamable HTTP + bearer token
        ▼                     ▼
Python agent + Streamlit     Next.js app (web/)
agent.py, app.py,            Vercel AI SDK: streamText + MCP client + useChat
evaluation/                  Evidence panel, guardrails, Supabase logging, /stats monitoring
```

There are two front ends on the same MCP server. The Python agent is used for the scripted evaluation. The Next.js app is the deployable web version.

### Design choices
- **No free-form Cypher from the LLM.** The agent can only call five parameterised, read-only tools. That keeps answers grounded and stops the model inventing queries.
- **MCP as the boundary.** The graph tools are a standard MCP server, so the same tools work from this agent, Claude Desktop or MCP Inspector.
- **Independent ground truth.** The evaluation computes expected answers with Pandas from the clean CSVs, not with the same Cypher, so it tests the whole chain.
- **Refusals are tested.** Two scenarios check the agent says the data is missing instead of guessing.
- **Guardrails in the web app.** Tool allowlist, input length limit, per-IP rate limit, a capped number of agent steps, and a clear "service unavailable" response instead of an ungrounded answer if the MCP server is down.
- **Observability.** Each web request logs the tools called, latency, token usage, estimated cost and errors to Supabase, shown on the /stats page.

## MCP tools

| Tool | Purpose |
|---|---|
| `find_entity` | Look up any entity by partial ID or name |
| `supplier_disruption_impact` | Blocked components, affected products, factories, processes and open orders, with evidence paths |
| `component_change_impact` | Everything downstream of a component change |
| `component_alternatives` | All suppliers for a component, with status and lead time |
| `single_source_components` | Components with at most one active supplier |

## Setup

Requirements: Python 3.11+, Docker, an OpenAI API key.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # then add your OPENAI_API_KEY

docker compose up -d        # Neo4j at http://localhost:7474 (neo4j / supplychain123)

python -m data.generate     # 1. create messy source data
python -m pipeline.clean    # 2. clean and resolve IDs
python -m kg.load           # 3. build the knowledge graph
python agent.py "If Cobalt Metals stops delivering, which open orders are at risk?"
streamlit run app.py        # 4. the app
python -m evaluation.run_eval   # 5. evaluation, writes evaluation/results.json
```

## Web app (Next.js + Vercel AI SDK)

`web/` is a Next.js 16 app using AI SDK 7. The route handler `web/app/api/chat/route.ts` opens an MCP client to the HTTP MCP server, keeps only allowlisted tools, and streams the answer with `streamText`. The page uses `useChat` and shows every tool call and its graph output in an evidence panel.

### Run locally
```bash
# terminal 1: MCP server over HTTP (Neo4j must be running and loaded)
MCP_AUTH_TOKEN=dev-token python mcp_server.py --http     # Windows PowerShell: $env:MCP_AUTH_TOKEN="dev-token"; python mcp_server.py --http

# terminal 2: web app (Node 22+)
cd web
cp .env.example .env.local      # set OPENAI_API_KEY, and MCP_AUTH_TOKEN=dev-token
npm install
npm run dev                     # http://localhost:3000
```

### Optional: Supabase logging
1. Create a Supabase project and run `web/supabase/migrations/001_chat_logs.sql` in the SQL editor.
2. Set `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `web/.env.local`.
3. Ask a few questions, then open http://localhost:3000/stats.

### Deploy
1. **Graph:** create a free Neo4j AuraDB instance. Locally, set `NEO4J_URI` (the `neo4j+s://...` address), `NEO4J_USER` and `NEO4J_PASSWORD` in `.env`, then run `python -m kg.load` to load it.
2. **MCP server:** on Render, create a Blueprint from this repo (`render.yaml`). Set the three Neo4j variables. Render generates `MCP_AUTH_TOKEN`; copy it. The free plan sleeps when idle, so the first question after a break can take up to a minute.
3. **Web app:** on Vercel, import the repo and set the root directory to `web`. Add the variables from `web/.env.example`, with `MCP_SERVER_URL=https://<your-render-service>.onrender.com/mcp` and the same `MCP_AUTH_TOKEN`.
4. **Protect your API key:** set a monthly spending limit on your OpenAI account before sharing the link.

## Example questions
- If Cobalt Metals stops delivering, which open customer orders are at risk?
- We are changing component CMP-0012. What products, factories and orders are affected?
- Which components are single-source?
- What are the alternative suppliers for CMP-0005?

## Limitations
- Synthetic data at small scale (12 suppliers, 40 components, 10 products, 3 factories, 60 orders).
- Identifier resolution is rule-based and fuzzy matching, not machine learning.
- The Python agent is single-turn. The web app keeps the last few messages as context.
- The scripted evaluation runs against the Python agent. Both use the same MCP tools and system prompt, but the web app's answers are not separately scored.
- The web rate limit is per server instance, not global.
- No inventory or stock levels, so "at risk" means dependent on a blocked component, not a confirmed shortfall.

## Built with
Python, Pandas, rapidfuzz, Neo4j, Cypher, MCP (Python SDK), OpenAI API tool calling, Streamlit, Next.js, React, TypeScript, Vercel AI SDK, Supabase, Tailwind CSS. Developed with Claude Code, with generated code reviewed and tested.
