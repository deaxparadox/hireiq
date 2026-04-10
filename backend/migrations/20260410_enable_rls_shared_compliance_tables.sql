-- Harden shared/compliance tables discovered during live release-gate verification.
-- Date: 2026-04-10
--
-- Tables covered:
--   - company_contacts
--   - outreach_log
--   - suppression_list
--   - company_blacklist
--
-- Important:
-- Backend code now uses the explicit service-role client for these tables.
-- This migration removes the drifted public-read policy on company_contacts
-- and restricts all four tables to service-role-only access.

begin;

alter table if exists public.company_contacts enable row level security;
alter table if exists public.outreach_log enable row level security;
alter table if exists public.suppression_list enable row level security;
alter table if exists public.company_blacklist enable row level security;

drop policy if exists "Anyone can read company contacts" on public.company_contacts;
drop policy if exists "Authenticated users can insert contacts" on public.company_contacts;
drop policy if exists "Service role can manage contacts" on public.company_contacts;
drop policy if exists "service_role_company_contacts_all" on public.company_contacts;
create policy "service_role_company_contacts_all"
on public.company_contacts
for all
to public
using (auth.role() = 'service_role')
with check (auth.role() = 'service_role');

drop policy if exists "service_role_outreach_log_all" on public.outreach_log;
create policy "service_role_outreach_log_all"
on public.outreach_log
for all
to public
using (auth.role() = 'service_role')
with check (auth.role() = 'service_role');

drop policy if exists "service_role_suppression_list_all" on public.suppression_list;
create policy "service_role_suppression_list_all"
on public.suppression_list
for all
to public
using (auth.role() = 'service_role')
with check (auth.role() = 'service_role');

drop policy if exists "service_role_company_blacklist_all" on public.company_blacklist;
create policy "service_role_company_blacklist_all"
on public.company_blacklist
for all
to public
using (auth.role() = 'service_role')
with check (auth.role() = 'service_role');

commit;
