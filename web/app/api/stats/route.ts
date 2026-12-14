import { connection } from 'next/server';

import { supabase } from '@/lib/logging';

export async function GET() {
  // Wait for a real request so the stats are never prerendered at build time.
  await connection();
  const db = supabase();
  if (!db) return Response.json({ configured: false });

  const { data, error } = await db
    .from('chat_logs')
    .select('created_at, question, tools_called, tool_errors, latency_ms, input_tokens, output_tokens, estimated_cost_usd, error')
    .order('created_at', { ascending: false })
    .limit(500);
  if (error) return Response.json({ configured: true, error: error.message }, { status: 500 });

  const rows = data ?? [];
  const ok = rows.filter((r) => !r.error);
  const latencies = ok.map((r) => r.latency_ms).filter(Boolean).sort((a, b) => a - b);
  const pct = (p: number) => (latencies.length ? latencies[Math.min(latencies.length - 1, Math.floor(p * latencies.length))] : null);
  const sum = (xs: (number | null)[]) => xs.reduce<number>((a, b) => a + (b ?? 0), 0);

  const toolCounts: Record<string, number> = {};
  for (const r of ok) for (const t of r.tools_called ?? []) toolCounts[t] = (toolCounts[t] ?? 0) + 1;
  const totalToolCalls = sum(Object.values(toolCounts));
  const costs = ok.map((r) => r.estimated_cost_usd).filter((c): c is number => c !== null);

  return Response.json({
    configured: true,
    sample_size: rows.length,
    questions_answered: ok.length,
    failed_requests: rows.length - ok.length,
    median_latency_ms: pct(0.5),
    p95_latency_ms: pct(0.95),
    avg_input_tokens: ok.length ? Math.round(sum(ok.map((r) => r.input_tokens)) / ok.length) : null,
    avg_output_tokens: ok.length ? Math.round(sum(ok.map((r) => r.output_tokens)) / ok.length) : null,
    total_estimated_cost_usd: costs.length ? Number(sum(costs).toFixed(4)) : null,
    tool_calls: toolCounts,
    tool_error_rate: totalToolCalls ? Number((sum(ok.map((r) => r.tool_errors)) / totalToolCalls).toFixed(3)) : null,
    recent: rows.slice(0, 15).map((r) => ({
      created_at: r.created_at,
      question: r.question,
      tools: r.tools_called,
      latency_ms: r.latency_ms,
      error: r.error,
    })),
  });
}
