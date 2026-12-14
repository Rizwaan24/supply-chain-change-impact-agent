import type { DynamicToolUIPart } from 'ai';

export type ToolPart = DynamicToolUIPart;

export type StageKey = 'supplier' | 'component' | 'product' | 'factory' | 'order';

export type Impact = {
  kind: 'supplier_disruption' | 'component_change';
  origin: { id: string; label?: string };
  stages: Record<StageKey, string[]>;
  coveredComponents: number; // components that have an active alternative supplier
};

export const STAGES: { key: StageKey; label: string; plural: string }[] = [
  { key: 'supplier', label: 'Supplier', plural: 'Suppliers' },
  { key: 'component', label: 'Component', plural: 'Components' },
  { key: 'product', label: 'Product', plural: 'Products' },
  { key: 'factory', label: 'Factory', plural: 'Factories' },
  { key: 'order', label: 'Open order', plural: 'Open orders' },
];

// Size of the synthetic dataset (fixed seed in data/generate.py). Shown on the empty screen.
export const DATASET_TOTALS: Record<StageKey, number> = {
  supplier: 12,
  component: 40,
  product: 10,
  factory: 3,
  order: 42,
};

// MCP tools return { content: [{ type: 'text', text: '<json>' }] }. Pull the JSON back out.
export function toolPayload(output: unknown): unknown {
  const content = (output as { content?: { type: string; text?: string }[] } | undefined)?.content;
  const text = content?.find((c) => c.type === 'text')?.text;
  if (!text) return output;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

type Any = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

// Turn the most recent impact tool result in a message into the five-stage chain.
export function impactFromParts(parts: ToolPart[]): Impact | null {
  for (const part of [...parts].reverse()) {
    if (part.state !== 'output-available') continue;
    const p = toolPayload(part.output) as Any;
    if (!p || typeof p !== 'object' || !Array.isArray(p.affected_products)) continue;

    const products = p.affected_products.map((x: Any) => x.product_id);
    const factories: string[] = p.affected_factories ?? [];
    const orders = (p.open_orders_at_risk ?? []).map((o: Any) => o.order_id);

    if (part.toolName === 'supplier_disruption_impact' && p.supplier) {
      return {
        kind: 'supplier_disruption',
        origin: { id: p.supplier.supplier_id, label: p.supplier.supplier_name },
        stages: {
          supplier: [p.supplier.supplier_id],
          component: (p.components_without_active_alternative ?? []).map((c: Any) => c.component_id),
          product: products,
          factory: factories,
          order: orders,
        },
        coveredComponents: (p.components_covered_by_alternative_supplier ?? []).length,
      };
    }
    if (part.toolName === 'component_change_impact' && p.component) {
      return {
        kind: 'component_change',
        origin: { id: p.component.component_id, label: p.component.description },
        stages: {
          supplier: (p.component.suppliers ?? []).map((s: Any) => s.supplier_id),
          component: [p.component.component_id],
          product: products,
          factory: factories,
          order: orders,
        },
        coveredComponents: 0,
      };
    }
  }
  return null;
}

export function hasError(payload: unknown): boolean {
  return !!payload && typeof payload === 'object' && 'error' in (payload as object);
}
