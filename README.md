# Military PRD — Data Model & Architecture

This repository defines the initial Supabase/Postgres schema and baseline architecture per PRD sections 18–19.

## Database (Supabase / Postgres)
- Enums and tables implemented for: `properties`, `units`, `tenants`, `leases`, `payments`, `maintenance_requests`, `work_orders`, `violations`, `strikes`, `notices`, `compliance_rules`, `messages`, `audit_log`.
- All tables have UUID primary keys and timestamps where specified.
- Foreign keys connect core relations; `tenants.user_id` is constrained to `auth.users` when permissions allow.
- Indexes added for common query paths (FKs, composite keys).
- Row Level Security (RLS) is enabled on all tables with read policies:
  - Authenticated users can read catalog tables (`properties`, `units`, `compliance_rules`, `audit_log`).
  - Tenants (by `auth.uid()`) can read their related rows (`tenants`, `leases`, `payments`, `messages`, `violations`, `strikes`, `notices`, relevant `maintenance_requests`).
  - Mutation policies are intentionally omitted; writes are expected via Edge Functions running with the service role.

### Apply migrations locally
You can use either Supabase CLI or any Postgres tool. With Supabase CLI:

```bash
# Install: https://supabase.com/docs/guides/cli
supabase start  # starts local stack
supabase db reset  # applies migrations from supabase/migrations
```

To run against a remote project:
```bash
supabase link --project-ref <ref>
supabase db push
```

## Architecture
- UI generation uses Lovable/Base-44.
- Supabase services used: Auth, PostgreSQL (RLS), Storage, Edge Functions.
- Legal PDFs are stored in Supabase Storage and never deleted once created.
- All conditional business logic is implemented inside Supabase Edge Functions.
- Termii is the only messaging API for MVP; no other backends are integrated.

## Notes
- The `work_orders.status` column is text; if you have a defined enum, introduce it in a follow-up migration.
- Ensure the `pgcrypto` or `uuid-ossp` extension is available for `gen_random_uuid()` (Supabase images include it by default).