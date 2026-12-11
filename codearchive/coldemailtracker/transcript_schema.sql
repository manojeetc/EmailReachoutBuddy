-- Run in Supabase SQL Editor. No student data is included here.
create table if not exists public.academic_transcript_vault (
  id text primary key check (id = 'primary'),
  record jsonb not null check (jsonb_typeof(record) = 'object'),
  revision bigint not null default 1,
  updated_at timestamptz not null default now()
);
alter table public.academic_transcript_vault enable row level security;
revoke all on table public.academic_transcript_vault from public, anon, authenticated;
grant select, insert, update on table public.academic_transcript_vault to service_role;
