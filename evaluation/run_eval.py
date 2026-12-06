"""Evaluate the agent against predefined business scenarios.

Scenarios:
- every supplier: "which open orders are at risk?" (expected order set)
- 6 components: "what products and open orders are affected by a change?" (expected product and order sets)
- 2 negative cases: an unknown supplier, and a question outside the data

A scenario passes when the IDs in the answer exactly match the expected sets
(negatives pass when no IDs are given and the answer says the data is missing).

Run: python -m evaluation.run_eval
"""
import asyncio
import json
import random
import re
from pathlib import Path

from agent import ask
from evaluation import ground_truth as gt

ORDER_RE, PROD_RE = re.compile(r"ORD-\d{5}"), re.compile(r"PRD-\d{3}")
DECLINE_RE = re.compile(r"not found|no (such|matching|record|data)|does not (show|contain|exist)|outside|not available|isn't|is not in|don't have|do not have|cannot|can't", re.I)
OUT = Path(__file__).resolve().parent / "results.json"


def build_scenarios(d) -> list[dict]:
    scenarios = []
    for sid, name in zip(d["suppliers"].id, d["suppliers"].name):
        products, orders = gt.supplier_impact(sid, d)
        scenarios.append({"id": f"supplier-{sid}", "type": "supplier_disruption",
                          "question": f"{name} ({sid}) has stopped all deliveries. Which open customer orders are at risk?",
                          "expected_orders": orders})
    for cid in sorted(random.Random(7).sample(list(d["components"].id), 6)):
        products, orders = gt.component_impact(cid, d)
        scenarios.append({"id": f"component-{cid}", "type": "component_change",
                          "question": f"We need to change component {cid}. Which products and open customer orders are affected?",
                          "expected_products": products, "expected_orders": orders})
    scenarios.append({"id": "negative-unknown-supplier", "type": "negative",
                      "question": "Supplier SUP-999 has gone bust. Which open orders are at risk?"})
    scenarios.append({"id": "negative-out-of-scope", "type": "negative",
                      "question": "Which of our factories had the highest energy costs last quarter?"})
    return scenarios


def prf(found: set, expected: set) -> tuple[float, float]:
    if not found and not expected:
        return 1.0, 1.0
    tp = len(found & expected)
    return (tp / len(found) if found else 0.0), (tp / len(expected) if expected else 0.0)


async def main():
    d = gt.load()
    scenarios, results = build_scenarios(d), []
    for s in scenarios:
        out = await ask(s["question"])
        answer = out["answer"]
        orders, products = set(ORDER_RE.findall(answer)), set(PROD_RE.findall(answer))
        r = {"id": s["id"], "type": s["type"], "question": s["question"],
             "tools_used": [t["tool"] for t in out["trace"]], "answer": answer}
        if s["type"] == "negative":
            r["passed"] = not orders and not products and bool(DECLINE_RE.search(answer))
        else:
            p, rec = prf(orders, s["expected_orders"])
            r.update(order_precision=round(p, 3), order_recall=round(rec, 3),
                     expected_orders=sorted(s["expected_orders"]), found_orders=sorted(orders))
            r["passed"] = orders == s["expected_orders"]
            if s["type"] == "component_change":
                r.update(expected_products=sorted(s["expected_products"]), found_products=sorted(products))
                r["passed"] = r["passed"] and products == s["expected_products"]
        results.append(r)
        print(f"{'PASS' if r['passed'] else 'FAIL'}  {s['id']:<32} tools={r['tools_used']}")

    passed = sum(r["passed"] for r in results)
    scored = [r for r in results if "order_recall" in r]
    summary = {"passed": passed, "total": len(results),
               "mean_order_precision": round(sum(r["order_precision"] for r in scored) / len(scored), 3),
               "mean_order_recall": round(sum(r["order_recall"] for r in scored) / len(scored), 3)}
    OUT.write_text(json.dumps({"summary": summary, "results": results}, indent=2))
    print(f"\nPassed {passed}/{len(results)} scenarios. "
          f"Mean order precision {summary['mean_order_precision']}, recall {summary['mean_order_recall']}.")
    print(f"Full results: {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
