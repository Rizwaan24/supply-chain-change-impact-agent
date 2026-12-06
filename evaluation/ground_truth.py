"""Expected answers computed independently with Pandas from the clean CSVs.

This deliberately does NOT reuse the Cypher queries, so the evaluation checks
the whole chain (data -> graph -> MCP tools -> agent) against a separate implementation.
"""
import pandas as pd

import config


def load() -> dict[str, pd.DataFrame]:
    return {n: pd.read_csv(config.DATA_CLEAN / f"{n}.csv")
            for n in ("suppliers", "components", "supplies", "bom", "orders")}


def supplier_impact(sid: str, d: dict) -> tuple[set, set]:
    sup = d["supplies"].merge(d["suppliers"][["id", "status"]], left_on="supplier_id", right_on="id")
    comps = set(sup.loc[sup.supplier_id == sid, "component_id"])
    blocked = {c for c in comps
               if sup[(sup.component_id == c) & (sup.supplier_id != sid) & (sup.status == "Active")].empty}
    products = set(d["bom"].loc[d["bom"].component_id.isin(blocked), "product_id"])
    o = d["orders"]
    return products, set(o.loc[o.product_id.isin(products) & (o.status == "Open"), "id"])


def component_impact(cid: str, d: dict) -> tuple[set, set]:
    products = set(d["bom"].loc[d["bom"].component_id == cid, "product_id"])
    o = d["orders"]
    return products, set(o.loc[o.product_id.isin(products) & (o.status == "Open"), "id"])
