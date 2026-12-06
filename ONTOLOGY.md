# Enterprise Ontology

A property-graph ontology (implemented in Neo4j, not OWL/RDF) for supply chain change impact.

## Entity types

| Type | Key | Properties | Source system |
|---|---|---|---|
| Supplier | `id` (SUP-###) | name, country, status (Active / Inactive) | Procurement |
| Component | `id` (CMP-####) | description, category, criticality, active_supplier_count, single_source | ERP |
| Product | `id` (PRD-###) | name, family | ERP |
| Factory | `id` (FAC-XXX) | name, country | MES |
| Process | `id` (FACTORY:Operation) | operation | MES |
| CustomerOrder | `id` (ORD-#####) | customer, quantity, due_date, status (Open / Shipped / Cancelled) | CRM |

## Relationships

```
(Supplier)-[:SUPPLIES {contract_id, lead_time_days, preferred}]->(Component)
(Component)-[:USED_IN {qty_per_unit}]->(Product)
(Product)-[:MADE_AT]->(Factory)
(Product)-[:GOES_THROUGH {step_no}]->(Process)-[:LOCATED_AT]->(Factory)
(CustomerOrder)-[:FOR_PRODUCT]->(Product)
```

## Business rules

1. **Unique identity:** every entity type has a uniqueness constraint on `id`.
2. **Single-source component:** a component with at most one ACTIVE supplier gets `single_source = true` (computed at load time).
3. **Blocked component:** when a supplier is disrupted, a component it supplies is blocked only if no other ACTIVE supplier supplies it. Components with an active alternative are reported as covered, not blocked.
4. **Order at risk:** an order is at risk only if its status is Open and its product uses a blocked (or changed) component. Shipped and Cancelled orders are excluded.
5. **Change impact:** a change to a component affects every product that uses it, regardless of alternative suppliers.

## Identifier resolution

Each source system refers to the same entities differently (for example `SUP-001`, `SUP001`, `S-1`, `sup 1`, or a supplier name with a typo). `pipeline/clean.py` resolves them to the canonical keys above using code normalisation and fuzzy name matching (rapidfuzz, threshold 85). Every decision is logged in `data/clean/resolution_log.csv`, and values that cannot be resolved are dropped and reported.
