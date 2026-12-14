'use client';

import { useChat } from '@ai-sdk/react';
import type { UIMessage } from 'ai';
import { useEffect, useRef, useState } from 'react';
import ReactMarkdown from 'react-markdown';

import { ImpactChain } from '@/components/impact-chain';
import { TracePanel } from '@/components/trace-panel';
import { DATASET_TOTALS, type ToolPart } from '@/lib/impact';

const MAX_CHARS = 500;

const EXAMPLES = [
  { q: 'If Cobalt Metals stops delivering, which open customer orders are at risk?', kind: 'Supplier disruption' },
  { q: 'We are changing component CMP-0012. What products, factories and orders are affected?', kind: 'Component change' },
  { q: 'Which components are single-source?', kind: 'Supply risk' },
  { q: 'What are the alternative suppliers for CMP-0005?', kind: 'Alternatives' },
  { q: 'Which open orders depend on SUP-999?', kind: 'Unknown supplier' },
];

const toolParts = (m: UIMessage) => m.parts.filter((p): p is ToolPart => p.type === 'dynamic-tool');
const textOf = (m: UIMessage) => m.parts.map((p) => (p.type === 'text' ? p.text : '')).join('');

export default function AskPage() {
  const [input, setInput] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const { messages, sendMessage, status, error, stop, clearError } = useChat();
  const busy = status === 'submitted' || status === 'streaming';
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages.length, status]);

  function ask(text: string) {
    const q = text.trim();
    if (!q || busy || q.length > MAX_CHARS) return;
    clearError();
    setSelected(null);
    sendMessage({ text: q });
    setInput('');
  }

  const answers = messages.filter((m) => m.role === 'assistant');
  const shown = answers.find((m) => m.id === selected) ?? answers.at(-1);
  const box = <AskBox value={input} onChange={setInput} onSubmit={() => ask(input)} onStop={stop} busy={busy} />;

  if (messages.length === 0) {
    return (
      <main className="mx-auto w-full max-w-[1240px] px-6 pb-24 md:px-10">
        <section className="pt-14 md:pt-24">
          <h1 className="display max-w-[11ch] text-[52px] sm:text-[76px] md:text-[108px]">What does this change affect?</h1>
          <p className="mt-7 max-w-[54ch] text-[17px] leading-relaxed text-steel md:text-[19px]">
            Ask what happens if a supplier goes down or a part changes. An agent traces the answer through a knowledge
            graph built from four business systems, and shows every step it took.
          </p>
        </section>

        <section className="mt-16 md:mt-24" aria-label="What the knowledge graph contains">
          <ImpactChain mode="overview" totals={DATASET_TOTALS} />
          <p className="mt-8 text-[13px] text-steel">
            Synthetic data from simulated procurement, ERP, manufacturing and order systems. Independent portfolio project.
          </p>
        </section>

        <section className="mt-16 max-w-[880px]">{box}</section>

        <section className="mt-12 max-w-[880px]">
          <h2 className="mb-2 text-[14px] text-steel">Or start with one of these</h2>
          <ul className="divide-y divide-rule border-y border-rule">
            {EXAMPLES.map((e) => (
              <li key={e.q}>
                <button
                  onClick={() => ask(e.q)}
                  className="group flex w-full flex-col gap-1 py-4 text-left sm:flex-row sm:items-baseline sm:justify-between sm:gap-8"
                >
                  <span className="text-[17px] tracking-[-0.01em] text-paper/90 transition-colors group-hover:text-paper md:text-[18px]">
                    {e.q}
                  </span>
                  <span className="shrink-0 text-[13px] text-steel transition-colors group-hover:text-cobalt">{e.kind}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      </main>
    );
  }

  return (
    <>
      <main className="mx-auto grid w-full max-w-[1240px] flex-1 gap-12 px-6 md:px-10 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="pb-48 pt-10 md:pt-14">
          {messages.map((m) =>
            m.role === 'user' ? (
              <h2
                key={m.id}
                className="display mt-16 max-w-[24ch] text-[30px] first:mt-0 md:text-[42px]"
                style={{ lineHeight: 1.05, letterSpacing: '-0.035em' }}
              >
                {textOf(m)}
              </h2>
            ) : (
              <article key={m.id} className="mt-7">
                <div className="md">
                  <ReactMarkdown>{textOf(m)}</ReactMarkdown>
                </div>
                {toolParts(m).length > 0 && (
                  <>
                    <div className="mt-9 border-t border-rule pt-7 lg:hidden">
                      <TracePanel parts={toolParts(m)} compact />
                    </div>
                    {shown?.id !== m.id && (
                      <button
                        onClick={() => setSelected(m.id)}
                        className="mt-5 hidden text-[13px] text-steel underline decoration-rule underline-offset-4 hover:text-paper lg:inline"
                      >
                        Show the evidence for this answer
                      </button>
                    )}
                  </>
                )}
              </article>
            ),
          )}

          {busy && <Working message={messages.at(-1)} />}

          {error && (
            <div role="alert" className="mt-8 max-w-[68ch] border-l-2 border-amber pl-4 text-[15px] leading-relaxed">
              {readableError(error)}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <aside className="hidden lg:block" aria-label="Evidence">
          <div className="sticky top-16 max-h-[calc(100vh-4rem)] overflow-y-auto border-l border-rule pb-48 pl-8 pt-14">
            {shown && toolParts(shown).length > 0 ? (
              <TracePanel key={shown.id} parts={toolParts(shown)} compact />
            ) : (
              <p className="max-w-[32ch] text-[14px] leading-relaxed text-steel">
                The graph queries behind each answer appear here: what was looked up, and what came back.
              </p>
            )}
          </div>
        </aside>
      </main>

      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-10">
        <div className="mx-auto max-w-[1240px] px-6 md:px-10">
          <div className="pointer-events-auto bg-gradient-to-t from-ink from-60% to-transparent pb-6 pt-10 lg:mr-[428px]">{box}</div>
        </div>
      </div>
    </>
  );
}

function Working({ message }: { message?: UIMessage }) {
  const running = message?.role === 'assistant' ? toolParts(message).filter((p) => p.state !== 'output-available').at(-1) : undefined;
  return (
    <p className="mt-8 flex items-center gap-3 text-[14px] text-steel" aria-live="polite">
      <span className="relative flex h-2 w-2">
        <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-cobalt opacity-60 motion-reduce:animate-none" />
        <span className="relative inline-flex h-2 w-2 rounded-full bg-cobalt" />
      </span>
      {running ? `Querying the graph: ${running.toolName}` : 'Working through the graph'}
    </p>
  );
}

function AskBox(props: {
  value: string;
  onChange: (v: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  busy: boolean;
}) {
  const near = props.value.length > MAX_CHARS - 100;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        props.onSubmit();
      }}
      className="group flex items-center gap-2 rounded-2xl border border-rule bg-panel p-2 transition-colors focus-within:border-cobalt"
    >
      <label htmlFor="ask" className="sr-only">
        Your question
      </label>
      <input
        id="ask"
        className="min-w-0 flex-1 bg-transparent px-3 py-3 text-[17px] text-paper outline-none placeholder:text-steel/70"
        value={props.value}
        maxLength={MAX_CHARS}
        placeholder="Ask about a supplier, component, product or order"
        onChange={(e) => props.onChange(e.currentTarget.value)}
        disabled={props.busy}
        autoComplete="off"
      />
      {near && <span className="shrink-0 text-[12px] tabular-nums text-steel">{MAX_CHARS - props.value.length} left</span>}
      {props.busy ? (
        <button type="button" onClick={props.onStop} className="shrink-0 rounded-xl border border-rule px-5 py-3 text-[15px] text-paper hover:bg-raised">
          Stop
        </button>
      ) : (
        <button
          type="submit"
          disabled={!props.value.trim()}
          className="shrink-0 rounded-xl bg-paper px-5 py-3 text-[15px] font-medium text-ink transition-opacity disabled:opacity-25"
        >
          Ask
        </button>
      )}
    </form>
  );
}

function readableError(error: Error): string {
  try {
    const parsed = JSON.parse(error.message);
    if (parsed?.error) return parsed.error;
  } catch {
    /* not JSON */
  }
  return error.message || 'The request failed. Try asking again.';
}
