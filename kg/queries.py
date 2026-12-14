"""Read-only, parameterised graph queries. These are the only way the agent touches the graph."""
import re
from functools import lru_cache

from neo4j import GraphDatabase

import config


@lru_cache
def _driver():
    # Short timeouts so a tool fails fast with an error instead of hanging if Neo4j is down
    return GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD),
                                connection_timeout=5, connection_acquisition_timeout=10,
                                max_transaction_retry_time=5)


def _read(query: str, **params) -> list[dict]:
    with _driver().session() as session:
        return session.execute_read(lambda tx: [r.data() for r in tx.run(query, **params)])


def _norm_id(value: str, prefix: str, width: int) -> str:
    digits = re.findall(r"\d+", str(value))
    return f"{prefix}-{int(''.join(digits)):0{width}d}" if digits else str(value).strip().upper()


def find_entity(text: str) -> dict:
    rows = _read(
        """MATCH (n) WHERE n:Supplier OR n:Component OR n:Product OR n:Factory OR n:CustomerOrder
           WITH n, toLower(coalesce(n.name, n.description, n.customer, '')) AS label
           WHERE toLower(n.id) CONTAINS toLower($t) OR label CONTAINS toLower($t)
           RETURN labels(n)[0] AS type, n.id AS id, coalesce(n.name, n.description, n.customer) AS label
           ORDER BY type, id LIMIT 15""", t=text.strip())
    return {"query": text, "matches": rows} if rows else {"query": text, "matches": [], "error": "No matching entity found in the graph."}


def _downstream(component_ids: list[str]) -> list[dict]:
    if not component_ids:
        return []
    return _read(
        """MATCH (c:Component)-[:USED_IN]->(p:Product) WHERE c.id IN $cids
           OPTIONAL MATCH (p)-[:MADE_AT]->(f:Factory)
           OPTIONAL MATCH (p)-[:GOES_THROUGH]->(pr:Process)
           OPTIONAL MATCH (o:CustomerOrder)-[:FOR_PRODUCT]->(p) WHERE o.status = 'Open'
           RETURN p.id AS product_id, p.name AS product_name,
                  collect(DISTINCT c.id) AS via_components,
                  collect(DISTINCT f.id) AS factories,
                  collect(DISTINCT pr.id) AS processes,
                  collect(DISTINCT CASE WHEN o IS NULL THEN NULL ELSE
                      {order_id: o.id, customer: o.customer, due_date: o.due_date, quantity: o.quantity} END) AS open_orders
           ORDER BY product_id""", cids=component_ids)


def _summarise(products: list[dict], start: str) -> dict:
    evidence, orders = [], {}
    for p in products:
        for c in p["via_components"]:
            for o in p["open_orders"] or [None]:
                tail = f" <-FOR_PRODUCT- {o['order_id']}" if o else ""
                evidence.append(f"{start}{c} -USED_IN-> {p['product_id']}{tail}")
        for o in p["open_orders"]:
            orders[o["order_id"]] = {**o, "product_id": p["product_id"]}
    return {
        "affected_products": [{k: p[k] for k in ("product_id", "product_name", "via_components")} for p in products],
        "affected_factories": sorted({f for p in products for f in p["factories"]}),
        "affected_processes": sorted({pr for p in products for pr in p["processes"]}),
        "open_orders_at_risk": sorted(orders.values(), key=lambda o: o["order_id"]),
        "evidence_paths": evidence[:60],
    }


def supplier_disruption_impact(supplier_id: str) -> dict:
    sid = _norm_id(supplier_id, "SUP", 3)
    rows = _read(
        """MATCH (s:Supplier {id: $sid})
           OPTIONAL MATCH (s)-[:SUPPLIES]->(c:Component)
           OPTIONAL MATCH (alt:Supplier)-[:SUPPLIES]->(c) WHERE alt.id <> $sid AND alt.status = 'Active'
           RETURN s.id AS supplier_id, s.name AS supplier_name, s.status AS supplier_status,
                  c.id AS component_id, c.description AS description, collect(alt.id) AS active_alternatives""", sid=sid)
    if not rows:
        return {"supplier_id": sid, "error": f"Supplier {sid} not found in the graph."}
    supplied = [r for r in rows if r["component_id"]]
    blocked = [r for r in supplied if not r["active_alternatives"]]
    covered = [r for r in supplied if r["active_alternatives"]]
    result = {
        "supplier": {k: rows[0][k] for k in ("supplier_id", "supplier_name", "supplier_status")},
        "components_supplied": len(supplied),
        "components_without_active_alternative": [{"component_id": r["component_id"], "description": r["description"]} for r in blocked],
        "components_covered_by_alternative_supplier": [{"component_id": r["component_id"], "alternatives": r["active_alternatives"]} for r in covered],
        **_summarise(_downstream([r["component_id"] for r in blocked]), f"{sid} -SUPPLIES-> "),
        "rule": "Only components with no other ACTIVE supplier are treated as blocked. Only Open orders are counted.",
    }
    return result


def component_change_impact(component_id: str) -> dict:
    cid = _norm_id(component_id, "CMP", 4)
    rows = _read(
        """MATCH (c:Component {id: $cid})
           OPTIONAL MATCH (s:Supplier)-[x:SUPPLIES]->(c)
           RETURN c.id AS component_id, c.description AS description, c.criticality AS criticality,
                  c.single_source AS single_source,
                  collect(CASE WHEN s IS NULL THEN NULL ELSE {supplier_id: s.id, status: s.status, preferred: x.preferred} END) AS suppliers""",
        cid=cid)
    if not rows:
        return {"component_id": cid, "error": f"Component {cid} not found in the graph."}
    return {"component": rows[0], **_summarise(_downstream([cid]), ""),
            "rule": "Every product using this component is affected by a change to it. Only Open orders are counted."}


def component_alternatives(component_id: str) -> dict:
    cid = _norm_id(component_id, "CMP", 4)
    rows = _read(
        """MATCH (c:Component {id: $cid})
           OPTIONAL MATCH (s:Supplier)-[x:SUPPLIES]->(c)
           RETURN c.id AS component_id, s.id AS supplier_id, s.name AS supplier_name, s.status AS status,
                  x.preferred AS preferred, x.lead_time_days AS lead_time_days ORDER BY supplier_id""", cid=cid)
    if not rows:
        return {"component_id": cid, "error": f"Component {cid} not found in the graph."}
    return {"component_id": cid, "suppliers": [r for r in rows if r["supplier_id"]]}


def single_source_components() -> dict:
    rows = _read(
        """MATCH (c:Component {single_source: true})
           OPTIONAL MATCH (c)-[:USED_IN]->(p:Product)
           RETURN c.id AS component_id, c.description AS description, c.criticality AS criticality,
                  c.active_supplier_count AS active_suppliers, collect(p.id) AS used_in_products
           ORDER BY component_id""")
    return {"count": len(rows), "components": rows,
            "rule": "A component is single-source when it has at most one ACTIVE supplier."}
