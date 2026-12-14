-- One row per chat request from the Next.js app.
create table if not exists public.chat_logs (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  question text not null,
  answer text,
  tools_called text[] not null default '{}',
  tool_errors integer not null default 0,
  steps integer,
  latency_ms integer,
  input_tokens integer,
  output_tokens integer,
  estimated_cost_usd numeric(12, 6),
  model text,
  error text
);

create index if not exists chat_logs_created_at_idx on public.chat_logs (created_at desc);

-- Row Level Security on with no policies: the public anon key can neither read nor write.
-- Only the server (using the service role key) can insert logs and read stats.
alter table public.chat_logs enable row level security;
