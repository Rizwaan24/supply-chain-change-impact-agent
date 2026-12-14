import { STAGES, type Impact, type StageKey } from '@/lib/impact';

const MAX_IDS = 6;

type Props =
  | { mode: 'overview'; totals: Record<StageKey, number> }
  | { mode: 'result'; impact: Impact; compact?: boolean };

/*
  The signature element: the supplier → component → product → factory → order chain.
  Overview mode shows what is in the graph. Result mode fills each stage with the IDs
  the agent's tool call actually returned, with at-risk orders in amber.
*/
export function ImpactChain(props: Props) {
  const compact = props.mode === 'result' && props.compact;

  return (
    <div className="relative">
      {/* connecting line (horizontal on wide screens, vertical on narrow) */}
      <div aria-hidden className={`absolute bg-rule ${compact ? 'left-[5px] top-2 bottom-2 w-px' : 'left-[5px] top-2 bottom-2 w-px md:left-0 md:right-0 md:top-[5px] md:bottom-auto md:h-px md:w-auto'}`}>
        {props.mode === 'overview' && (
          <span className="signal absolute top-1/2 hidden h-[3px] w-16 -translate-y-1/2 rounded-full bg-gradient-to-r from-transparent via-cobalt to-transparent md:block" />
        )}
      </div>

      <ol className={`relative grid gap-6 ${compact ? 'grid-cols-1' : 'grid-cols-1 md:grid-cols-5 md:gap-4'}`}>
        {STAGES.map((stage, i) => {
          const isOrder = stage.key === 'order';
          const ids = props.mode === 'result' ? props.impact.stages[stage.key] : [];
          const count = props.mode === 'result' ? ids.length : props.totals[stage.key];
          const active = props.mode === 'result' && count > 0;
          const dot = active ? (isOrder ? 'bg-amber' : 'bg-cobalt') : 'bg-rule';
          const numberColour =
            props.mode === 'overview' ? 'text-paper' : !active ? 'text-steel/60' : isOrder ? 'text-amber' : 'text-paper';

          return (
            <li
              key={stage.key}
              className={`relative pl-7 ${compact ? '' : 'md:pl-0 md:pt-7'} ${props.mode === 'result' ? 'fill-in' : ''}`}
              style={props.mode === 'result' ? { animationDelay: `${i * 90}ms` } : undefined}
            >
              <span aria-hidden className={`absolute left-0 top-[1px] h-[11px] w-[11px] rounded-full ring-4 ring-ink ${dot} ${compact ? '' : 'md:top-0'}`} />
              <p className="text-[13px] text-steel">{count === 1 ? stage.label : stage.plural}</p>
              <p className={`display mt-1 tabular-nums ${compact ? 'text-[30px]' : 'text-[44px] md:text-[56px]'} ${numberColour}`}>
                {count}
              </p>
              {props.mode === 'result' && ids.length > 0 && (
                <ul className="mt-2 flex flex-wrap gap-1.5">
                  {ids.slice(0, MAX_IDS).map((id) => (
                    <li
                      key={id}
                      className={`rounded-md px-1.5 py-0.5 font-mono text-[11.5px] ${isOrder ? 'bg-amber-dim text-amber' : 'bg-raised text-paper/85'}`}
                    >
                      {id}
                    </li>
                  ))}
                  {ids.length > MAX_IDS && (
                    <li className="px-1 py-0.5 text-[12px] text-steel">and {ids.length - MAX_IDS} more</li>
                  )}
                </ul>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
