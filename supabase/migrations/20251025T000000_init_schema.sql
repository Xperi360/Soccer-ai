-- Supabase/Postgres schema per PRD (18.x) and architecture (19.x)
-- Safe re-runnable guards where possible

-- =========================
-- ENUM TYPES
-- =========================
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'location_code') THEN
    CREATE TYPE location_code AS ENUM ('APAPA_GRA', 'OTHER');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'unit_status') THEN
    CREATE TYPE unit_status AS ENUM ('OCCUPIED', 'VACANT');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'tenancy_type') THEN
    CREATE TYPE tenancy_type AS ENUM ('MONTHLY', 'YEARLY', 'FIXED');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'payment_method') THEN
    CREATE TYPE payment_method AS ENUM ('CASH', 'TRANSFER', 'CARD');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'payment_status') THEN
    CREATE TYPE payment_status AS ENUM ('PAID', 'FAILED');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'urgency') THEN
    CREATE TYPE urgency AS ENUM ('LOW', 'MEDIUM', 'HIGH');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'request_status') THEN
    CREATE TYPE request_status AS ENUM ('SUBMITTED', 'IN_PROGRESS', 'COMPLETED');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'violation_category') THEN
    CREATE TYPE violation_category AS ENUM ('RENT', 'SAFETY', 'NOISE', 'SUBLETTING', 'DAMAGE', 'ABSENCE');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'strike_level') THEN
    CREATE TYPE strike_level AS ENUM ('STRIKE_1', 'STRIKE_2', 'STRIKE_3');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'notice_type') THEN
    CREATE TYPE notice_type AS ENUM ('TL2', 'TL3', 'TL4');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'rule_scope') THEN
    CREATE TYPE rule_scope AS ENUM ('LAW_2011', 'BILL_2025');
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'message_channel') THEN
    CREATE TYPE message_channel AS ENUM ('SMS', 'WHATSAPP');
  END IF;
END $$;

-- =========================
-- TABLES
-- =========================
CREATE TABLE IF NOT EXISTS properties (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  address text,
  location_code location_code NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS units (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  property_id uuid NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
  unit_code text NOT NULL,
  bedrooms int,
  status unit_status NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE(property_id, unit_code)
);

-- tenants.user_id references auth.users in Supabase
CREATE TABLE IF NOT EXISTS tenants (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL,
  unit_id uuid NOT NULL REFERENCES units(id) ON DELETE RESTRICT,
  tenancy_type tenancy_type NOT NULL,
  start_date date NOT NULL,
  end_date date,
  non_retainable boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS leases (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  rent_amount_ngn numeric NOT NULL,
  pdf_url text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  amount_ngn numeric NOT NULL,
  method payment_method NOT NULL,
  status payment_status NOT NULL,
  receipt_pdf_url text,
  period_year int NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS maintenance_requests (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE SET NULL,
  unit_id uuid NOT NULL REFERENCES units(id) ON DELETE CASCADE,
  title text NOT NULL,
  description text,
  urgency urgency NOT NULL,
  status request_status NOT NULL,
  media_urls text[] DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS work_orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  request_id uuid NOT NULL REFERENCES maintenance_requests(id) ON DELETE CASCADE,
  artisan_name text,
  phone text,
  est_cost numeric,
  due_date date,
  status text,
  invoice_url text
);

CREATE TABLE IF NOT EXISTS violations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  category violation_category NOT NULL,
  description text,
  evidence_urls text[] DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS strikes (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  violation_id uuid REFERENCES violations(id) ON DELETE SET NULL,
  level strike_level NOT NULL,
  notice_pdf_url text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS notices (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
  type notice_type NOT NULL,
  quit_date date,
  proof_urls text[] DEFAULT '{}',
  pdf_url text NOT NULL,
  served_at timestamptz
);

CREATE TABLE IF NOT EXISTS compliance_rules (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL,
  value jsonb NOT NULL,
  scope rule_scope NOT NULL,
  lock_ui_boolean boolean NOT NULL,
  effective_date date NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id uuid REFERENCES tenants(id) ON DELETE SET NULL,
  channel message_channel NOT NULL,
  template_key text NOT NULL,
  payload_json jsonb NOT NULL,
  sent_at timestamptz,
  batch_id uuid
);

CREATE TABLE IF NOT EXISTS audit_log (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_id uuid NOT NULL,
  action text NOT NULL,
  entity text NOT NULL,
  entity_id uuid,
  meta_json jsonb DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- =========================
-- FOREIGN KEYS TO auth.users
-- =========================
-- Add a formal FK to auth.users if desired (requires Supabase extension privileges)
DO $$ BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    WHERE t.relname = 'tenants' AND c.conname = 'tenants_user_id_fkey'
  ) THEN
    ALTER TABLE tenants
    ADD CONSTRAINT tenants_user_id_fkey
    FOREIGN KEY (user_id) REFERENCES auth.users (id) ON DELETE RESTRICT;
  END IF;
EXCEPTION WHEN others THEN
  -- Ignore if lacking permission in local dev; keep user_id as uuid
  NULL;
END $$;

-- =========================
-- INDEXES
-- =========================
CREATE INDEX IF NOT EXISTS idx_units_property ON units(property_id);
CREATE INDEX IF NOT EXISTS idx_tenants_unit ON tenants(unit_id);
CREATE INDEX IF NOT EXISTS idx_leases_tenant ON leases(tenant_id);
CREATE INDEX IF NOT EXISTS idx_payments_tenant_year ON payments(tenant_id, period_year);
CREATE INDEX IF NOT EXISTS idx_requests_unit ON maintenance_requests(unit_id);
CREATE INDEX IF NOT EXISTS idx_requests_tenant ON maintenance_requests(tenant_id);
CREATE INDEX IF NOT EXISTS idx_work_orders_request ON work_orders(request_id);
CREATE INDEX IF NOT EXISTS idx_violations_tenant ON violations(tenant_id);
CREATE INDEX IF NOT EXISTS idx_strikes_tenant ON strikes(tenant_id);
CREATE INDEX IF NOT EXISTS idx_notices_tenant ON notices(tenant_id);
CREATE INDEX IF NOT EXISTS idx_messages_tenant ON messages(tenant_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_entity ON audit_log(entity, entity_id);

-- =========================
-- RLS: Enable and basic policies
-- NOTE: Tune per app needs; start permissive for service role
-- =========================
ALTER TABLE properties ENABLE ROW LEVEL SECURITY;
ALTER TABLE units ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE leases ENABLE ROW LEVEL SECURITY;
ALTER TABLE payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE maintenance_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE work_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE violations ENABLE ROW LEVEL SECURITY;
ALTER TABLE strikes ENABLE ROW LEVEL SECURITY;
ALTER TABLE notices ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance_rules ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log ENABLE ROW LEVEL SECURITY;

-- Simple baseline policies: allow service role, and tenant-owned reads
-- Service role bypass via auth.uid() IS NULL is unreliable; use 'service_role' check in Supabase runtime
-- Here we create permissive policies; restrict later as needed

-- properties: read for all authenticated
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'properties' AND policyname = 'properties_read_all_auth') THEN
    CREATE POLICY properties_read_all_auth ON properties FOR SELECT TO authenticated USING (true);
  END IF;
END $$;

-- units: read for all authenticated
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'units' AND policyname = 'units_read_all_auth') THEN
    CREATE POLICY units_read_all_auth ON units FOR SELECT TO authenticated USING (true);
  END IF;
END $$;

-- tenants: tenant can read their row (via user_id)
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public' AND tablename = 'tenants' AND policyname = 'tenants_read_self') THEN
    CREATE POLICY tenants_read_self ON tenants FOR SELECT TO authenticated USING (user_id = auth.uid());
  END IF;
END $$;

-- leases/payments/messages/violations/strikes/notices linked to tenant; read if tenant matches current user
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'leases_read_by_tenant') THEN
    CREATE POLICY leases_read_by_tenant ON leases FOR SELECT TO authenticated USING (
      EXISTS (SELECT 1 FROM tenants t WHERE t.id = leases.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'payments_read_by_tenant') THEN
    CREATE POLICY payments_read_by_tenant ON payments FOR SELECT TO authenticated USING (
      EXISTS (SELECT 1 FROM tenants t WHERE t.id = payments.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'messages_read_by_tenant') THEN
    CREATE POLICY messages_read_by_tenant ON messages FOR SELECT TO authenticated USING (
      tenant_id IS NULL OR EXISTS (SELECT 1 FROM tenants t WHERE t.id = messages.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'violations_read_by_tenant') THEN
    CREATE POLICY violations_read_by_tenant ON violations FOR SELECT TO authenticated USING (
      EXISTS (SELECT 1 FROM tenants t WHERE t.id = violations.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'strikes_read_by_tenant') THEN
    CREATE POLICY strikes_read_by_tenant ON strikes FOR SELECT TO authenticated USING (
      EXISTS (SELECT 1 FROM tenants t WHERE t.id = strikes.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'notices_read_by_tenant') THEN
    CREATE POLICY notices_read_by_tenant ON notices FOR SELECT TO authenticated USING (
      EXISTS (SELECT 1 FROM tenants t WHERE t.id = notices.tenant_id AND t.user_id = auth.uid())
    );
  END IF;
END $$;

-- maintenance: tenant can read requests for their unit or own tenant row
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'requests_read_by_tenant') THEN
    CREATE POLICY requests_read_by_tenant ON maintenance_requests FOR SELECT TO authenticated USING (
      EXISTS (
        SELECT 1 FROM tenants t
        WHERE t.user_id = auth.uid() AND (t.id = maintenance_requests.tenant_id OR t.unit_id = maintenance_requests.unit_id)
      )
    );
  END IF;
END $$;

-- audit_log/compliance_rules: read for authenticated
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'audit_read_all_auth') THEN
    CREATE POLICY audit_read_all_auth ON audit_log FOR SELECT TO authenticated USING (true);
  END IF;
END $$;

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE policyname = 'rules_read_all_auth') THEN
    CREATE POLICY rules_read_all_auth ON compliance_rules FOR SELECT TO authenticated USING (true);
  END IF;
END $$;

-- NOTE: Insert/Update/Delete policies intentionally omitted here; expected via Edge Functions with service role
