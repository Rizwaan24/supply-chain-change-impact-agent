"""Load the clean data into Neo4j following the ontology in ONTOLOGY.md.

WARNING: clears the target database first. Use a dedicated local instance.

Run: python -m kg.load
"""
import pandas as pd
from neo4j import GraphDatabase

import config

LABELS = ["Supplier", "Component", "Product", "Factory", "Process", "CustomerOrder"]

LOADS = [
    ("suppliers", "UNWIND $rows AS r MERGE (n:Supplier {id: r.id}) SET n.name = r.name, n.country = r.country, n.status = r.status"),
    ("components", "UNWIND $rows AS r MERGE (n:Component {id: r.id}) SET n.description = r.description, n.category = r.category, n.criticality = r.criticality"),
    ("products", "UNWIND $rows AS r MERGE (n:Product {id: r.id}) SET n.name = r.name, n.family = r.family"),
    ("factories", "UNWIND $rows AS r MERGE (n:Factory {id: r.id}) SET n.name = r.name, n.country = r.country"),
    ("supplies", """UNWIND $rows AS r MATCH (s:Supplier {id: r.supplier_id}), (c:Component {id: r.component_id})
                   MERGE (s)-[x:SUPPLIES]->(c) SET x.contract_id = r.contract_id, x.lead_time_days = r.lead_time_days, x.preferred = r.preferred"""),
    ("bom", """UNWIND $rows AS r MATCH (c:Component {id: r.component_id}), (p:Product {id: r.product_id})
              MERGE (c)-[x:USED_IN]->(p) SET x.qty_per_unit = r.qty_per_unit"""),
    ("routings", """UNWIND $rows AS r MATCH (p:Product {id: r.product_id}), (f:Factory {id: r.factory_id})
                   MERGE (pr:Process {id: r.factory_id + ':' + r.operation}) SET pr.operation = r.operation
                   MERGE (pr)-[:LOCATED_AT]->(f)
                   MERGE (p)-[:MADE_AT]->(f)
                   MERGE (p)-[g:GOES_THROUGH]->(pr) SET g.step_no = r.step_no"""),
    ("orders", """UNWIND $rows AS r MATCH (p:Product {id: r.product_id})
                 MERGE (o:CustomerOrder {id: r.id}) SET o.customer = r.customer, o.quantity = r.quantity, o.due_date = r.due_date, o.status = r.status
                 MERGE (o)-[:FOR_PRODUCT]->(p)"""),
]

# Business rule: a component is single-source if it has at most one ACTIVE supplier
RULES = [
    """MATCH (c:Component)
       OPTIONAL MATCH (s:Supplier {status: 'Active'})-[:SUPPLIES]->(c)
       WITH c, count(s) AS n
       SET c.active_supplier_count = n, c.single_source = n <= 1""",
]


def main():
    driver = GraphDatabase.driver(config.NEO4J_URI, auth=(config.NEO4J_USER, config.NEO4J_PASSWORD))
    with driver.session() as session:
        session.run("MATCH (n) DETACH DELETE n")
        for label in LABELS:
            session.run(f"CREATE CONSTRAINT {label.lower()}_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE")
        for name, query in LOADS:
            rows = pd.read_csv(config.DATA_CLEAN / f"{name}.csv").to_dict("records")
            session.run(query, rows=rows)
            print(f"Loaded {len(rows):>4} rows from {name}.csv")
        for rule in RULES:
            session.run(rule)
        counts = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(*) AS n ORDER BY label").data()
    driver.close()
    print("\nGraph contents:")
    for row in counts:
        print(f"  {row['label']:<14} {row['n']}")


if __name__ == "__main__":
    main()
