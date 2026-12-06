"""Clean, normalise and resolve identifiers across the four source systems.

Resolution is rule-based (code normalisation) plus fuzzy name matching with
rapidfuzz. Every resolution decision is written to resolution_log.csv.

Run: python -m pipeline.clean
"""
import re

import pandas as pd
from rapidfuzz import fuzz, process

import config

RAW, CLEAN = config.DATA_RAW, config.DATA_CLEAN
FUZZY_THRESHOLD = 85
SUFFIX = re.compile(r"\b(ltd|limited|plc|gmbh|inc)\b\.?", re.I)
log: list[dict] = []


def strip_suffix(name: str) -> str:
    return re.sub(r"\s+", " ", SUFFIX.sub("", str(name))).strip()


def norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", strip_suffix(name).lower())


def resolve_code(raw, prefix, width, valid, entity):
    digits = re.findall(r"\d+", str(raw))
    cid = f"{prefix}-{int(''.join(digits)):0{width}d}" if digits else None
    if cid in valid:
        method = "exact" if str(raw) == cid else "code_normalised"
    else:
        cid, method = None, "unresolved"
    log.append({"entity": entity, "raw_value": raw, "resolved_id": cid, "method": method, "score": None})
    return cid


def resolve_name(raw, index: dict, entity):
    match = process.extractOne(norm_name(raw), list(index), scorer=fuzz.ratio)
    if match and match[1] >= FUZZY_THRESHOLD:
        cid, method, score = index[match[0]], ("exact_name" if match[1] == 100 else "fuzzy_name"), round(match[1], 1)
    else:
        cid, method, score = None, "unresolved", round(match[1], 1) if match else None
    log.append({"entity": entity, "raw_value": raw, "resolved_id": cid, "method": method, "score": score})
    return cid


def resolve_product(raw, valid, name_index):
    if re.fullmatch(r"\s*(prd|p)[\s-]*\d+\s*", str(raw), re.I):
        return resolve_code(raw, "PRD", 3, valid, "product")
    return resolve_name(raw, name_index, "product_name")


def resolve_plant(raw, valid):
    code = str(raw).strip().upper()
    code = code if code.startswith("FAC-") else f"FAC-{code}"
    cid = code if code in valid else None
    method = "exact" if cid == raw else ("code_normalised" if cid else "unresolved")
    log.append({"entity": "factory", "raw_value": raw, "resolved_id": cid, "method": method, "score": None})
    return cid


def main():
    CLEAN.mkdir(parents=True, exist_ok=True)
    read = lambda name: pd.read_csv(RAW / f"{name}.csv", dtype=str, keep_default_na=False)

    # Suppliers (procurement master)
    s = read("procurement_suppliers")
    suppliers = pd.DataFrame({"id": s.supplier_code.str.strip().str.upper(), "name": s.legal_name.map(strip_suffix),
                              "country": s.country.str.strip(), "status": s.status.str.strip().str.title()})
    valid_sup = set(suppliers.id)
    sup_names = {norm_name(n): i for n, i in zip(suppliers.name, suppliers.id)}

    # Components (ERP master)
    c = read("erp_components")
    components = pd.DataFrame({"id": [resolve_code(v, "CMP", 4, {v.strip().upper()}, "component") for v in c.part_no],
                               "description": c.description, "category": c.category, "criticality": c.criticality})
    valid_comp = set(components.id)

    # Supply relationships (procurement contracts)
    rows = []
    for r in read("procurement_contracts").itertuples():
        sid = resolve_code(r.supplier_ref, "SUP", 3, valid_sup, "supplier")
        cid = resolve_code(r.part_ref, "CMP", 4, valid_comp, "component")
        if sid and cid:
            rows.append({"supplier_id": sid, "component_id": cid, "contract_id": r.contract_id,
                         "lead_time_days": int(r.lead_time_days)})
    supplies = pd.DataFrame(rows).drop_duplicates(["supplier_id", "component_id"])
    supplies["preferred"] = False

    # Preferred vendor (ERP free text) matched to procurement suppliers by fuzzy name
    for cid, vendor in zip(components.id, c.preferred_vendor):
        sid = resolve_name(vendor, sup_names, "supplier_name")
        mask = (supplies.supplier_id == sid) & (supplies.component_id == cid)
        if sid and mask.any():
            supplies.loc[mask, "preferred"] = True

    # Products and bill of materials (ERP)
    p = read("erp_products")
    products = pd.DataFrame({"id": p.product_code.str.strip().str.upper(), "name": p.name, "family": p.family})
    valid_prod = set(products.id)
    prod_names = {norm_name(n): i for n, i in zip(products.name, products.id)}
    b = read("erp_bom")
    bom = pd.DataFrame({"product_id": [resolve_product(v, valid_prod, prod_names) for v in b.product_code],
                        "component_id": [resolve_code(v, "CMP", 4, valid_comp, "component") for v in b.part_no],
                        "qty_per_unit": b.qty_per_unit.astype(int)}).dropna().drop_duplicates(["product_id", "component_id"])

    # Factories and routings (MES)
    f = read("mes_plants")
    factories = pd.DataFrame({"id": f.plant_code.str.strip().str.upper(), "name": f.site_name, "country": f.country})
    valid_fac = set(factories.id)
    m = read("mes_routings")
    routings = pd.DataFrame({"product_id": [resolve_product(v, valid_prod, prod_names) for v in m["item"]],
                             "factory_id": [resolve_plant(v, valid_fac) for v in m.plant],
                             "operation": m.operation.str.strip().str.title(),
                             "step_no": m.step_no.astype(int)}).dropna()

    # Customer orders (CRM)
    o = read("crm_orders")
    orders = pd.DataFrame({"id": o.order_ref.str.strip().str.upper(), "customer": o.customer.str.strip(),
                           "product_id": [resolve_product(v, valid_prod, prod_names) for v in o["product"]],
                           "quantity": o.quantity.astype(int), "due_date": o.due_date,
                           "status": o.status.str.strip().str.title()}).dropna(subset=["product_id"])

    for name, df in {"suppliers": suppliers, "components": components, "supplies": supplies, "products": products,
                     "bom": bom, "factories": factories, "routings": routings, "orders": orders}.items():
        df.to_csv(CLEAN / f"{name}.csv", index=False)
    report = pd.DataFrame(log)
    report.to_csv(CLEAN / "resolution_log.csv", index=False)

    print("Resolution summary (method counts):")
    print(report.groupby("method").size().to_string())
    unresolved = report[report.method == "unresolved"]
    if len(unresolved):
        print("\nUnresolved values (dropped):")
        print(unresolved[["entity", "raw_value", "score"]].to_string(index=False))
    print(f"\nClean data written to {CLEAN}")


if __name__ == "__main__":
    main()
