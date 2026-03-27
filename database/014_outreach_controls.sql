-- Story 12: Outreach control and compliance tables

-- 1) Global company blacklist (remove from recommendation surfaces)
create table if not exists company_blacklist (
  id uuid primary key default gen_random_uuid(),
  company_id uuid not null references companies(id) on delete cascade,
  reason text,
  source text default 'manual',
  created_at timestamptz not null default now(),
  unique (company_id)
);

create index if not exists idx_company_blacklist_company_id
  on company_blacklist(company_id);

-- 2) Suppression list for hashed recipient emails (unsubscribe + compliance)
create table if not exists suppression_list (
  id uuid primary key default gen_random_uuid(),
  email_hash text not null unique,
  reason text,
  source text default 'system',
  created_at timestamptz not null default now()
);

create index if not exists idx_suppression_list_email_hash
  on suppression_list(email_hash);

-- 3) Outreach activity ledger for throttling logic
create table if not exists outreach_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete cascade,
  company_id uuid references companies(id) on delete set null,
  contact_id uuid references company_contacts(id) on delete set null,
  channel text not null default 'email',
  created_at timestamptz not null default now()
);

create index if not exists idx_outreach_log_user_company_created
  on outreach_log(user_id, company_id, created_at desc);

create index if not exists idx_outreach_log_user_contact_created
  on outreach_log(user_id, contact_id, created_at desc);

