import type { UIMessage } from 'ai';

export const MAX_QUESTION_CHARS = 500;
export const MAX_HISTORY_MESSAGES = 10;
const RATE_LIMIT = Number(process.env.RATE_LIMIT_PER_MINUTE ?? 10);

// Simple fixed-window rate limit per IP. It is per server instance, so on Vercel it
// limits bursts rather than giving a global guarantee. A shared store (e.g. Upstash)
// would be the next step for a real deployment.
const hits = new Map<string, { count: number; windowStart: number }>();

export function rateLimit(ip: string): boolean {
  const now = Date.now();
  const entry = hits.get(ip);
  if (!entry || now - entry.windowStart > 60_000) {
    hits.set(ip, { count: 1, windowStart: now });
    return true;
  }
  entry.count += 1;
  return entry.count <= RATE_LIMIT;
}

export function latestUserText(messages: UIMessage[]): string {
  const last = [...messages].reverse().find((m) => m.role === 'user');
  return (last?.parts ?? [])
    .map((p) => (p.type === 'text' ? p.text : ''))
    .join(' ')
    .trim();
}

export function validateRequest(messages: unknown): { ok: true; question: string } | { ok: false; error: string } {
  if (!Array.isArray(messages) || messages.length === 0) {
    return { ok: false, error: 'No message received.' };
  }
  const question = latestUserText(messages as UIMessage[]);
  if (!question) return { ok: false, error: 'Please type a question.' };
  if (question.length > MAX_QUESTION_CHARS) {
    return { ok: false, error: `Please keep questions under ${MAX_QUESTION_CHARS} characters.` };
  }
  return { ok: true, question };
}
