# Multi-tenant SaaS Missed Call Recovery Platform

## 1. System architecture diagram (textual)

```
Twilio Call/SMS Webhooks
        |
        v
FastAPI Gateway (Auth, Tenant Resolver, Webhooks)
        |
        v
PostgreSQL (business_id multi-tenant tables)
        |
        +--> AI Orchestrator (state machine, deterministic prompts)
        |
        +--> Booking Engine -> Google Calendar API (primary)
        |                      -> Calendly API (optional)
        |
        +--> Review Automation -> SMS + Review Link
        |
        +--> Billing -> Stripe Subscriptions + Webhooks
        |
        +--> Admin Dashboard API -> Business Owners
        |
        +--> Platform Admin API -> Internal Operations
        |
        +--> Observability -> Logs, Metrics, Traces
```

**Data flow (high level)**
1. Twilio sends call-event webhook for each call. The system marks missed calls and triggers SMS recovery within 60 seconds.
2. SMS responses are handled by the AI orchestrator state machine (≤4 messages) using per-business config.
3. On qualification, booking engine writes appointments to Google Calendar (or Calendly).
4. Revenue attribution and review requests are logged per business.
5. Admin dashboards read from tenant-scoped data.

## 2. Database schema (SQL)

```sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE businesses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    twilio_number TEXT UNIQUE NOT NULL,
    timezone TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    config JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE business_users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_id UUID NOT NULL REFERENCES businesses(id),
    email TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'owner',
    hashed_password TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (business_id, email)
);

CREATE TABLE leads (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_id UUID NOT NULL REFERENCES businesses(id),
    phone_number TEXT NOT NULL,
    call_sid TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'initial',
    status TEXT NOT NULL DEFAULT 'new',
    recovered_revenue_cents INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    lead_id UUID NOT NULL REFERENCES leads(id),
    direction TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE appointments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    lead_id UUID NOT NULL REFERENCES leads(id),
    business_id UUID NOT NULL REFERENCES businesses(id),
    provider TEXT NOT NULL,
    provider_event_id TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    start_time TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE subscriptions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_id UUID NOT NULL REFERENCES businesses(id),
    stripe_customer_id TEXT NOT NULL,
    stripe_subscription_id TEXT NOT NULL,
    status TEXT NOT NULL,
    current_period_end TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    business_id UUID,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 3. Twilio webhook handlers (missed call detection)

- **Call events**: `/webhooks/twilio/call-event` checks `CallStatus` for missed statuses and sends a recovery SMS.
- **SMS responses**: `/webhooks/twilio/sms` logs inbound SMS, advances AI state, and continues the qualification flow.

## 4. AI conversation orchestration logic

- Deterministic state machine with stages: `initial → qualify_1 → qualify_2 → qualify_3 → confirm`.
- Each prompt is per-business config and kept under 160 characters.
- State is stored in `leads.stage`, messages stored in `messages`.

## 5. Booking engine logic

- Parses user intent into a `BookingRequest`.
- Books to **Google Calendar** (default) using OAuth tokens stored per business.
- Optional Calendly booking when `booking_provider=calendly`.

## 6. Review automation workflow

- Triggered after booking completion or via admin endpoint.
- Sends SMS with dynamic review link using per-business template.

## 7. Admin dashboard API endpoints

- `POST /api/admin/review-request` → send review request.
- `GET /api/admin/metrics` → recovered revenue and appointment metrics.

## 8. Platform admin endpoints

- `GET /api/platform/businesses` → list businesses.
- `POST /api/platform/businesses` → create business.

## 9. Stripe billing integration

- `POST /webhooks/stripe` validates signatures and processes subscription events.
- `subscriptions` table stores Stripe IDs for billing attribution.

## 10. Deployment checklist

- [ ] Provision PostgreSQL with backups and monitoring.
- [ ] Set environment variables for secrets (Twilio, Stripe, Google).
- [ ] Configure Twilio webhooks for call-event and SMS endpoints.
- [ ] Register Google OAuth credentials and store tokens per business.
- [ ] Configure Stripe webhook secret and product/price IDs.
- [ ] Enable logging (structured JSON), metrics, and tracing.
- [ ] Set up background workers for retries and async tasks.
- [ ] Harden API auth (JWT / session) for admin access.
- [ ] Run database migrations on deploy.
- [ ] Validate SMS prompt lengths and compliance.
