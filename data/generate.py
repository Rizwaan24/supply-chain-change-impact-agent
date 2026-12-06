"""Generate synthetic data for four simulated business systems.

Procurement, ERP, manufacturing (MES) and order management (CRM) each describe
the same suppliers, parts, products and plants in their own inconsistent way,
so the cleaning step has real identifier resolution to do.

Run: python -m data.generate
"""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

SEED = 42
RAW = Path(__file__).resolve().parent / "raw"

SUPPLIERS = [
    ("Acme Components", "UK"), ("Brightline Electronics", "DE"), ("Cobalt Metals", "PL"),
    ("Delta Polymers", "NL"), ("Eastgate Fasteners", "UK"), ("Fulcrum Bearings", "IT"),
    ("Granite Castings", "CZ"), ("Helix Semiconductors", "TW"), ("Ironbridge Forge", "UK"),
    ("Juno Sensors", "FR"), ("Kestrel Wiring", "ES"), ("Lumen Optics", "DE"),
]
INACTIVE = {7, 11}  # supplier numbers flagged inactive in procurement

FACTORIES = [
    ("FAC-BHM", "Birmingham Assembly Plant", "UK"),
    ("FAC-STR", "Stuttgart Electronics Works", "DE"),
    ("FAC-WRO", "Wroclaw Machining Centre", "PL"),
]
OPERATIONS = ["Machining", "Soldering", "Assembly", "Testing", "Painting", "Packaging"]
CATEGORIES = {
    "Electronics": ["Control PCB", "Capacitor bank", "MOSFET array"],
    "Mechanical": ["Shaft", "Gear set", "Bearing housing"],
    "Fastener": ["Hex bolt kit", "Rivet pack"],
    "Cable": ["Signal harness", "Power cable"],
    "Sensor": ["Encoder", "Temperature probe", "Proximity sensor"],
    "Casting": ["Aluminium housing", "Motor end cap"],
}
PRODUCTS = [
    ("Servo Drive SD-200", "Drives"), ("Motor Controller MC-10", "Drives"),
    ("PLC Module X5", "Automation"), ("Industrial Sensor Hub", "Automation"),
    ("Conveyor Gearbox G3", "Mechanical"), ("HMI Panel 7in", "Automation"),
    ("Power Supply PS-48", "Power"), ("Robot Joint Actuator", "Mechanical"),
    ("Safety Relay SR-2", "Power"), ("Edge Gateway EG-1", "Automation"),
]
CUSTOMERS = [
    "Northwind Automation", "Rhein Industrial", "Baltic Robotics",
    "Midlands Packaging", "Alpine Pharma Systems", "Orbis Aerospace",
]
N_COMPONENTS = 40
N_ORDERS = 60


def typo(s: str) -> str:
    """Swap two adjacent letters to simulate a manual data-entry error."""
    i = random.randint(1, len(s) - 3)
    return s[:i] + s[i + 1] + s[i] + s[i + 2:]


def supplier_code_variant(n):
    return random.choice([f"SUP-{n:03d}", f"SUP{n:03d}", f"S-{n}", f"sup {n}"])


def part_variant(n):
    return random.choice([f"CMP-{n:04d}", f"CMP{n:04d}", f"cmp-{n}", f"C{n}"])


def supplier_name_variant(name):
    return random.choice([f"{name} Ltd", f"{name.upper()} LIMITED", f"{name} Ltd.", typo(name), name.lower()])


def plant_variant(code):
    short = code.split("-")[1]
    return random.choice([code, short.lower(), f" {short} "])


def main():
    random.seed(SEED)
    RAW.mkdir(parents=True, exist_ok=True)

    # Procurement: supplier master
    pd.DataFrame([
        {"supplier_code": f"SUP-{i:03d}", "legal_name": f"{name} Ltd", "country": country,
         "status": "Inactive" if i in INACTIVE else "Active"}
        for i, (name, country) in enumerate(SUPPLIERS, 1)
    ]).to_csv(RAW / "procurement_suppliers.csv", index=False)

    # Which suppliers can supply each component (about 40% dual-sourced)
    comp_suppliers = {}
    for c in range(1, N_COMPONENTS + 1):
        primary = random.randint(1, len(SUPPLIERS))
        sups = [primary]
        if random.random() < 0.4:
            sups.append(random.choice([s for s in range(1, len(SUPPLIERS) + 1) if s != primary]))
        comp_suppliers[c] = sups

    # Procurement: contracts, using messy supplier and part references
    contracts, k = [], 1
    for c, sups in comp_suppliers.items():
        for s in sups:
            contracts.append({"contract_id": f"CT-{k:04d}", "supplier_ref": supplier_code_variant(s),
                              "part_ref": part_variant(c), "lead_time_days": random.randint(7, 60)})
            k += 1
    # One junk row that should fail resolution and be logged
    contracts.append({"contract_id": f"CT-{k:04d}", "supplier_ref": "SUP-0??", "part_ref": "TBC", "lead_time_days": ""})
    random.shuffle(contracts)
    pd.DataFrame(contracts).to_csv(RAW / "procurement_contracts.csv", index=False)

    # ERP: component master, preferred vendor stored as free-text name
    rows = []
    for c, sups in comp_suppliers.items():
        cat = random.choice(list(CATEGORIES))
        rows.append({"part_no": f"CMP-{c:04d}", "description": f"{random.choice(CATEGORIES[cat])} type {c}",
                     "category": cat, "criticality": random.choice(["High", "Medium", "Low"]),
                     "preferred_vendor": supplier_name_variant(SUPPLIERS[sups[0] - 1][0])})
    pd.DataFrame(rows).to_csv(RAW / "erp_components.csv", index=False)

    # ERP: products and bill of materials
    pd.DataFrame([{"product_code": f"PRD-{i:03d}", "name": n, "family": f}
                  for i, (n, f) in enumerate(PRODUCTS, 1)]).to_csv(RAW / "erp_products.csv", index=False)
    bom, used = [], set()
    for p in range(1, len(PRODUCTS) + 1):
        for c in random.sample(range(1, N_COMPONENTS + 1), random.randint(6, 9)):
            bom.append((p, c)); used.add(c)
    for c in set(range(1, N_COMPONENTS + 1)) - used:
        bom.append((random.randint(1, len(PRODUCTS)), c))
    pd.DataFrame([{"product_code": f"PRD-{p:03d}", "part_no": part_variant(c), "qty_per_unit": random.randint(1, 8)}
                  for p, c in bom]).to_csv(RAW / "erp_bom.csv", index=False)

    # MES: plants and routings (product, plant, operation)
    pd.DataFrame([{"plant_code": c, "site_name": n, "country": cc} for c, n, cc in FACTORIES]
                 ).to_csv(RAW / "mes_plants.csv", index=False)
    routings = []
    for p in range(1, len(PRODUCTS) + 1):
        for code, _, _ in random.sample(FACTORIES, random.randint(1, 2)):
            ops = sorted(random.sample(OPERATIONS, random.randint(3, 4)), key=OPERATIONS.index)
            for step, op in enumerate(ops, 1):
                routings.append({"item": random.choice([f"PRD-{p:03d}", f"P{p}", f"PRD{p:03d}"]),
                                 "plant": plant_variant(code),
                                 "operation": random.choice([op, op.upper(), f" {op.lower()}"]),
                                 "step_no": step})
    pd.DataFrame(routings).to_csv(RAW / "mes_routings.csv", index=False)

    # CRM: customer orders, product referenced by code variant or by name
    start = date(2026, 12, 1)
    orders = []
    for i in range(N_ORDERS):
        p = random.randint(1, len(PRODUCTS))
        orders.append({
            "order_ref": f"ORD-{10001 + i}", "customer": random.choice(CUSTOMERS),
            "product": random.choice([f"PRD-{p:03d}", f"prd {p}", f"PRD{p:03d}", PRODUCTS[p - 1][0]]),
            "quantity": random.randint(5, 200),
            "due_date": (start + timedelta(days=random.randint(5, 90))).isoformat(),
            "status": random.choices(["Open", "Shipped", "Cancelled"], weights=[70, 20, 10])[0],
        })
    pd.DataFrame(orders).to_csv(RAW / "crm_orders.csv", index=False)
    print(f"Wrote raw data for 4 systems to {RAW}")


if __name__ == "__main__":
    main()
