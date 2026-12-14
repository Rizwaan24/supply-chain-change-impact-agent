'use client';

import { useState } from 'react';

import { ImpactChain } from '@/components/impact-chain';
import { hasError, impactFromParts, toolPayload, type ToolPart } from '@/lib/impact';

const TOOL_NAMES: Record<string, string> = {
  find_entity: 'Looked up entity',
  supplier_disruption_impact: 'Traced supplier disruption',
  component_change_impact: 'Traced component change',
  component_alternatives: 'Listed alternative suppliers',
  single_source_components: 'Checked single-source rule',
};

// The evidence behind one answer: impact chain plus every tool call, in the order they ran.
export function TracePanel({ parts, compact = false }: { parts: ToolPart[]; compact?: boolean }) {
  const impact = impactFromParts(parts);
  if (parts.length === 0) return null;

  return (
    <div className="space-y-7">
      {impact && (
        <section aria-label="Impact chain">
          <p className="mb-5 text-[14px] text-steel">
            {impact.kind === 'supplier_disruption' ? 'If ' : 'Changing '}
            <span className="font-mono text-[13px] text-paper">{impact.origin.id}</span>
            {impact.origin.label ? <span className="text-paper"> ({impact.origin.label})</span> : null}
            {impact.kind === 'supplier_disruption' ? ' stops delivering' : ''}
          </p>
          <ImpactChain mode="result" impact={impact} compact={compact} />
          {impact.coveredComponents > 0 && (
            <p className="mt-5 text-[13px] leading-relaxed text-steel">
              {impact.coveredComponents} other component{impact.coveredComponents === 1 ? ' is' : 's are'} covered by an
              active alternative supplier, so {impact.coveredComponents === 1 ? 'it is' : 'they are'} not counted.
            </p>
          )}
        </section>
      )}

      <section aria-label="Tool calls">
        <p className="mb-3 text-[14px] text-steel">
          {parts.length} graph quer{parts.length === 1 ? 'y' : 'ies'} through MCP
        </p>
        <ol className="space-y-2">
          {parts.map((p, i) => (
            <ToolStep key={p.toolCallId} part={p} step={i + 1} />
          ))}
        </ol>
      </section>
    </div>
  );
}

function ToolStep({ part, step }: { part: ToolPart; step: number }) {
  const [open, setOpen] = useState(false);
  const payload = part.state === 'output-available' ? toolPayload(part.output) : null;
  const failed = part.state === 'output-error' || hasError(payload);
  const running = part.state !== 'output-available' && part.state !== 'output-error';

  return (
    <li className="rounded-lg border border-rule bg-panel">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-start gap-3 px-3.5 py-3 text-left"
      >
        <span className="mt-[1px] w-4 shrink-0 text-[12px] tabular-nums text-steel">{step}</span>
        <span className="min-w-0 flex-1">
          <span className="block text-[14px] text-paper">{TOOL_NAMES[part.toolName] ?? part.toolName}</span>
          <span className="mt-0.5 block truncate font-mono text-[11.5px] text-steel">
            {part.toolName}({Object.values((part.input as Record<string, unknown>) ?? {}).map(String).join(', ')})
          </span>
        </span>
        <span className={`mt-[3px] shrink-0 text-[12px] ${failed ? 'text-amber' : 'text-steel'}`}>
          {running ? 'Running' : failed ? 'No match' : open ? 'Hide' : 'Show data'}
        </span>
      </button>
      {open && payload != null && (
        <pre className="max-h-80 overflow-auto border-t border-rule px-3.5 py-3 font-mono text-[11px] leading-relaxed text-paper/80">
          {JSON.stringify(payload, null, 2)}
        </pre>
      )}
      {part.state === 'output-error' && <p className="border-t border-rule px-3.5 py-2 text-[12px] text-amber">{part.errorText}</p>}
    </li>
  );
}
