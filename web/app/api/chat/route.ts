import {
  convertToModelMessages,
  createUIMessageStreamResponse,
  isStepCount,
  streamText,
  toUIMessageStream,
  type StepResult,
  type ToolSet,
  type UIMessage,
} from 'ai';
import { openai } from '@ai-sdk/openai';
import { createMCPClient, type MCPClient } from '@ai-sdk/mcp';

import { ALLOWED_TOOLS, SYSTEM_PROMPT } from '@/lib/prompt';
import { MAX_HISTORY_MESSAGES, rateLimit, validateRequest } from '@/lib/guardrails';
import { estimateCost, logChat } from '@/lib/logging';

export const maxDuration = 60;

const MODEL = process.env.OPENAI_MODEL ?? 'gpt-4.1-mini';

function errorResponse(message: string, status: number) {
  return Response.json({ error: message }, { status });
}

// Count tool calls that failed or came back with an "error" field from the graph.
function countToolErrors(steps: StepResult<ToolSet>[]): number {
  let errors = 0;
  for (const step of steps) {
    for (const part of step.content) {
      if (part.type === 'tool-error') errors += 1;
      if (part.type === 'tool-result' && /\\?"error\\?"\s*:/.test(JSON.stringify(part.output))) errors += 1;
    }
  }
  return errors;
}

export async function POST(req: Request) {
  const started = Date.now();
  const ip = req.headers.get('x-forwarded-for')?.split(',')[0]?.trim() || 'local';
  if (!rateLimit(ip)) return errorResponse('Too many questions in a minute. Please wait a moment and try again.', 429);

  const body = await req.json().catch(() => null);
  const check = validateRequest(body?.messages);
  if (!check.ok) return errorResponse(check.error, 400);
  const messages = (body.messages as UIMessage[]).slice(-MAX_HISTORY_MESSAGES);
  const question = check.question;

  // Connect to the MCP server. If it is down, fail clearly instead of letting the model guess.
  let mcp: MCPClient;
  let tools: ToolSet;
  try {
    mcp = await createMCPClient({
      transport: {
        type: 'http',
        url: process.env.MCP_SERVER_URL ?? 'http://localhost:8000/mcp',
        headers: process.env.MCP_AUTH_TOKEN ? { Authorization: `Bearer ${process.env.MCP_AUTH_TOKEN}` } : undefined,
        redirect: 'error',
      },
      protocolVersionDiscovery: false, // the Python MCP server uses the classic initialize handshake
      clientName: 'supply-chain-web',
    });
    const all = await mcp.tools();
    tools = Object.fromEntries(Object.entries(all).filter(([name]) => ALLOWED_TOOLS.includes(name)));
  } catch (err) {
    console.error('MCP connection failed:', err);
    await logChat({ question, latency_ms: Date.now() - started, model: MODEL, error: 'mcp_unavailable' });
    return errorResponse('The knowledge graph service is unavailable right now, so I cannot answer safely. Please try again shortly.', 503);
  }

  const result = streamText({
    model: openai(MODEL),
    system: SYSTEM_PROMPT,
    messages: await convertToModelMessages(messages),
    tools,
    stopWhen: isStepCount(6),
    maxOutputTokens: 1500,
    onEnd: async ({ text, steps, usage }) => {
      await mcp.close();
      await logChat({
        question,
        answer: text,
        tools_called: steps.flatMap((s) => s.toolCalls.map((c) => c.toolName)),
        tool_errors: countToolErrors(steps),
        steps: steps.length,
        latency_ms: Date.now() - started,
        input_tokens: usage.inputTokens,
        output_tokens: usage.outputTokens,
        estimated_cost_usd: estimateCost(usage.inputTokens, usage.outputTokens),
        model: MODEL,
      });
    },
    onError: async ({ error }) => {
      console.error('streamText error:', error);
      await mcp.close();
      await logChat({ question, latency_ms: Date.now() - started, model: MODEL, error: String(error).slice(0, 500) });
    },
  });

  return createUIMessageStreamResponse({
    stream: toUIMessageStream({
      stream: result.stream,
      onError: () => 'Something went wrong while answering. No partial answer should be relied on, please try again.',
    }),
  });
}
