# CLAUDE.md

Project instructions for Claude Code.

## What this is
Supply Chain Change Impact Agent: an independent portfolio project using synthetic data. Four simulated business systems are cleaned and resolved into a Neo4j knowledge graph. An LLM agent answers "what does this change affect?" questions only through read-only MCP tools.

## Layout
- `data/generate.py`: synthetic messy source data (procurement, ERP, MES, CRM)
- `pipeline/clean.py`: cleaning and ID resolution, writes `data/clean/` and `resolution_log.csv`
- `kg/load.py`: loads Neo4j, constraints and business rules (see `ONTOLOGY.md`)
- `kg/queries.py`: the ONLY place Cypher lives. Parameterised and read-only
- `mcp_server.py`: MCP server. stdio by default, `--http` for Streamable HTTP with bearer auth
- `agent.py`, `app.py`: Python agent (OpenAI) and Streamlit UI
- `evaluation/`: scenario evaluation with Pandas ground truth
- `web/`: Next.js app using the Vercel AI SDK, MCP client over HTTP, Supabase logging

## Commands
```bash
docker compose up -d                       # Neo4j
python -m data.generate && python -m pipeline.clean && python -m kg.load
python mcp_server.py --http                # MCP on :8000/mcp
python -m evaluation.run_eval              # Python agent evaluation
cd web && npm run dev                      # Next.js on :3000
cd web && npm run build                    # must pass before committing
```

## Rules
- Never let the model write or run free-form Cypher. New capabilities go in `kg/queries.py` as a parameterised read-only function, then get exposed in `mcp_server.py` and added to `ALLOWED_TOOLS` in `web/lib/prompt.ts`.
- Tools return `{"error": ...}` for unknown IDs rather than raising, so the agent can say the data does not show it.
- Keep the system prompt in `agent.py` and `web/lib/prompt.ts` in sync.
- `SUPABASE_SERVICE_ROLE_KEY` is server-only. Never import `web/lib/logging.ts` from a client component.
- Do not describe the data as real or the project as deployed for customers.
- This version of Next.js (16) and AI SDK (7) differ from older tutorials. Check `web/node_modules/next/dist/docs/` and `web/node_modules/ai/docs/` before changing framework code.

## Before committing
1. `cd web && npm run build` passes
2. If queries changed: rerun `python -m evaluation.run_eval` and update the score in the README
3. Review every generated change, do not commit code you have not read
