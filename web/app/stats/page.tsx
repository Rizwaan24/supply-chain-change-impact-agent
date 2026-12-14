'use client';

import { useEffect, useState } from 'react';

type Stats = {
  configured: boolean;
  error?: string;
  sample_size?: number;
  questions_answered?: number;
  failed_requests?: number;
  median_latency_ms?: number | null;
  p95_latency_ms?: number | null;
  avg_input_tokens?: number | null;
  avg_output_tokens?: number | null;
  total_estimated_cost_usd?: number | null;
  tool_calls?: Record<string, number>;
  tool_error_rate?: number | null;
  recent?: { created_at: string; question: string; tools: string[] | null; latency_ms: number; error: string | null }[];
};

const fmtMs = (ms?: number | null) => (ms == null ? 'n/a' : ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`);

export default function StatsPage() {
  const [stats, setStats] = useState<Stats | null>(null);

  useEffect(() => {
    fetch('/api/stats')
      .then((r) => r.json())
      .then(setStats)
      .catch(() => setStats({ configured: true, error: 'Monitoring data could not be loaded. Check the server logs.' }));
  }, []);

  const tools = Object.entries(stats?.tool_calls ?? {}).sort((a, b) => b[1] - a[1]);
  const maxTool = Math.max(1, ...tools.map(([, n]) => n));

  return (
    <main className="mx-auto w-full max-w-[1240px] px-6 pb-24 md:px-10">
      <section className="pt-14 md:pt-20">
        <h1 className="display text-[48px] md:text-[80px]">Monitoring</h1>
        <p className="mt-5 max-w-[60ch] text-[17px] leading-relaxed text-steel">
          Every question is logged to Supabase with the tools it called, how long it took, the tokens it used and
          whether anything failed.
          {stats?.sample_size ? ` Based on the last ${stats.sample_size} requests.` : ''}
        </p>
      </section>

      {!stats && <p className="mt-12 text-steel">Loading</p>}

      {stats && !stats.configured && (
        <p className="mt-12 max-w-[60ch] border-l-2 border-cobalt pl-4 leading-relaxed">
          Logging is off. Add SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY to the environment and run the migration in
          web/supabase/migrations to turn it on.
        </p>
      )}

      {stats?.error && <p className="mt-12 border-l-2 border-amber pl-4">{stats.error}</p>}

      {stats?.configured && !stats.error && (
        <>
          <dl className="mt-14 grid grid-cols-2 gap-x-8 gap-y-10 border-t border-rule pt-10 md:grid-cols-4">
            <Metric label="Questions answered" value={String(stats.questions_answered ?? 0)} />
            <Metric label="Failed requests" value={String(stats.failed_requests ?? 0)} warn={(stats.failed_requests ?? 0) > 0} />
            <Metric label="Median response" value={fmtMs(stats.median_latency_ms)} note={`95th percentile ${fmtMs(stats.p95_latency_ms)}`} />
            <Metric
              label="Tool calls with no match"
              value={stats.tool_error_rate == null ? 'n/a' : `${Math.round(stats.tool_error_rate * 100)}%`}
            />
            <Metric label="Average input tokens" value={String(stats.avg_input_tokens ?? 'n/a')} />
            <Metric label="Average output tokens" value={String(stats.avg_output_tokens ?? 'n/a')} />
            <Metric
              label="Estimated API spend"
              value={stats.total_estimated_cost_usd == null ? 'Not set' : `$${stats.total_estimated_cost_usd.toFixed(3)}`}
              note={stats.total_estimated_cost_usd == null ? 'Add token prices to the environment' : undefined}
            />
          </dl>

          <div className="mt-16 grid gap-14 border-t border-rule pt-10 lg:grid-cols-[320px_minmax(0,1fr)]">
            <section>
              <h2 className="text-[15px] font-medium">Tools the agent used</h2>
              <ul className="mt-5 space-y-4">
                {tools.map(([tool, n]) => (
                  <li key={tool}>
                    <div className="flex justify-between gap-3 text-[13px]">
                      <span className="font-mono text-paper/85">{tool}</span>
                      <span className="tabular-nums text-steel">{n}</span>
                    </div>
                    <div className="mt-1.5 h-[3px] rounded-full bg-raised">
                      <div className="h-full rounded-full bg-cobalt" style={{ width: `${(n / maxTool) * 100}%` }} />
                    </div>
                  </li>
                ))}
                {tools.length === 0 && <li className="text-[14px] text-steel">No tool calls logged yet.</li>}
              </ul>
            </section>

            <section className="min-w-0">
              <h2 className="text-[15px] font-medium">Recent questions</h2>
              <ul className="mt-3 divide-y divide-rule">
                {(stats.recent ?? []).map((r) => (
                  <li key={r.created_at} className="grid gap-1 py-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:gap-6">
                    <div className="min-w-0">
                      <p className="text-[15px] text-paper/90">{r.question}</p>
                      <p className="mt-1 truncate font-mono text-[11.5px] text-steel">
                        {r.error ? <span className="text-amber">{r.error}</span> : (r.tools ?? []).join(', ') || 'no tools called'}
                      </p>
                    </div>
                    <span className="text-[13px] tabular-nums text-steel">{fmtMs(r.latency_ms)}</span>
                  </li>
                ))}
                {(stats.recent ?? []).length === 0 && <li className="py-4 text-[14px] text-steel">Nothing logged yet. Ask a question first.</li>}
              </ul>
            </section>
          </div>
        </>
      )}
    </main>
  );
}

function Metric({ label, value, note, warn }: { label: string; value: string; note?: string; warn?: boolean }) {
  return (
    <div>
      <dt className="text-[13px] text-steel">{label}</dt>
      <dd className={`display mt-2 text-[36px] tabular-nums md:text-[44px] ${warn ? 'text-amber' : ''}`}>{value}</dd>
      {note && <dd className="mt-1 text-[12px] text-steel">{note}</dd>}
    </div>
  );
}
