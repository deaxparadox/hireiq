-- Story 13 (reduced): capture rejection reason on status changes

alter table saved_companies add column if not exists rejection_reason text null;
alter table saved_companies add column if not exists rejection_reason_detail text null;
alter table saved_companies add column if not exists rejected_at timestamptz null;

create index if not exists idx_saved_companies_rejection_reason
  on saved_companies(rejection_reason)
  where rejection_reason is not null;

create index if not exists idx_saved_companies_rejected_at
  on saved_companies(rejected_at desc)
  where rejected_at is not null;

