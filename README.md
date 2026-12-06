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
        │  stdio
        ▼
Tool-calling agent (OpenAI)         agent.py
        │
        ▼
Streamlit app + evaluation          app.py, evaluation/run_eval.py
```

### Design choices
- **No free-form Cypher from the LLM.** The agent can only call five parameterised, read-only tools. That keeps answers grounded and stops the model inventing queries.
- **MCP as the boundary.** The graph tools are a standard MCP server, so the same tools work from this agent, Claude Desktop or MCP Inspector.
- **Independent ground truth.** The evaluation computes expected answers with Pandas from the clean CSVs, not with the same Cypher, so it tests the whole chain.
- **Refusals are tested.** Two scenarios check the agent says the data is missing instead of guessing.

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

## Example questions
- If Cobalt Metals stops delivering, which open customer orders are at risk?
- We are changing component CMP-0012. What products, factories and orders are affected?
- Which components are single-source?
- What are the alternative suppliers for CMP-0005?

## Limitations
- Synthetic data at small scale (12 suppliers, 40 components, 10 products, 3 factories, 60 orders).
- Identifier resolution is rule-based and fuzzy matching, not machine learning.
- Single-turn questions; no conversation memory between questions.
- No inventory or stock levels, so "at risk" means dependent on a blocked component, not a confirmed shortfall.

## Built with
Python, Pandas, rapidfuzz, Neo4j, Cypher, MCP (Python SDK), OpenAI API tool calling, Streamlit. Developed with Claude Code, with generated code reviewed and tested.
