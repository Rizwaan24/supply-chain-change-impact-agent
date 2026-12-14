import { createClient, type SupabaseClient } from '@supabase/supabase-js';

export type ChatLog = {
  question: string;
  answer?: string;
  tools_called?: string[];
  tool_errors?: number;
  steps?: number;
  latency_ms: number;
  input_tokens?: number;
  output_tokens?: number;
  estimated_cost_usd?: number | null;
  model?: string;
  error?: string;
};

let client: SupabaseClient | null | undefined;

// Server-side only: uses the service role key, so it must never be imported by client components.
export function supabase(): SupabaseClient | null {
  if (client !== undefined) return client;
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  client = url && key ? createClient(url, key, { auth: { persistSession: false } }) : null;
  return client;
}

// Prices are read from env so they always match whatever the model costs today.
// If they are not set, cost is left empty rather than guessed.
export function estimateCost(inputTokens = 0, outputTokens = 0): number | null {
  const inPrice = Number(process.env.INPUT_COST_PER_MILLION_TOKENS);
  const outPrice = Number(process.env.OUTPUT_COST_PER_MILLION_TOKENS);
  if (!inPrice || !outPrice) return null;
  return (inputTokens * inPrice + outputTokens * outPrice) / 1_000_000;
}

export async function logChat(entry: ChatLog): Promise<void> {
  const db = supabase();
  if (!db) return; // logging is optional, the app works without Supabase
  const { error } = await db.from('chat_logs').insert(entry);
  if (error) console.error('Failed to log chat:', error.message);
}
