# RescueJah Pharmacy

A separate Flet + Python pharmacy application. It reuses the existing RescueJah Supabase project but stores Pharmacy data only in the `pharmacy_*` tables. It does not connect to or modify the Django Savings user table or Savings transactions.

## Project files

This release intentionally uses root-level Python modules so imports match the repository layout:

- `main.py` — Flet entry point and role routing
- `auth.py` — Supabase Auth for Pharmacy accounts only
- `db.py` — isolated Supabase client factory (no shared cached Auth session)
- `pharmacy.py` — catalogue, order, prescription, diagnostic and admin data services
- `screens.py` — customer, pharmacist and admin screens
- `ai.py` — optional general health information assistant
- `schema.sql` — original Pharmacy schema for reference; do not rerun it on the already configured project
- `migrations/001_secure_order_checkout.sql` — additive secure checkout and prescription-review hardening migration
- `render.yaml` — Render web service definition

## Important: existing Supabase project

Use the same Supabase project already containing the eight `pharmacy_*` tables and the private `pharmacy-prescriptions` Storage bucket. Do not create a new Supabase project. Do not run `schema.sql` again. The Savings application uses Django authentication and its existing tables; Pharmacy uses Supabase Auth and `pharmacy_profiles`. These identities are intentionally independent.

### One-time database migration

1. Open the existing Supabase project.
2. Open SQL Editor and create a new query.
3. Paste and run `migrations/001_secure_order_checkout.sql` once.
4. Confirm it completes successfully. This adds `pharmacy_create_order()` for atomic stock-checked checkout and tightens prescription review updates.

The migration assumes the Pharmacy tables and helper functions already exist. It does not modify `savings_*` tables.

## Environment variables

Set these in Render (do not commit a real `.env` file):

- `SUPABASE_URL` — URL of the existing Supabase project
- `SUPABASE_ANON_KEY` — that project's anon/public key
- `APP_NAME` — `RescueJah Pharmacy`
- `OPENAI_API_KEY` — optional; only needed for the general information assistant
- `OPENAI_MODEL` — optional; defaults to `gpt-4.1-mini`

Never put the Supabase service-role key in this application or in GitHub.

## Local run

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
cp .env.example .env
# Fill the local .env with your existing Supabase URL and anon key.
python main.py
```

## Render deployment

- Build command: `pip install -r requirements.txt`
- Start command: `python main.py`
- The app binds to Render's `PORT` environment variable.

## Current feature scope

Included: Pharmacy customer signup/sign-in, role-based routing, active product catalogue/search, cart, secure RPC checkout with stock decrement, customer order history, diagnostic service listing, prescription storage service, pharmacist review queue, basic admin overview, and optional general health information responses.

Known limitations to complete before public launch:

- Browser-based prescription file selection needs a Flet upload/FilePicker flow; the current service validates and uploads a server-accessible file path. Do not treat the text field as a finished mobile upload control.
- Payment collection is not enabled. Orders remain `unpaid`; no order should be marked paid without verified Paystack server-side verification and webhook handling.
- Diagnostic booking UI, delivery workflow, customer notifications, returns/refunds, and detailed audit logs are not yet complete.
- Prescription review must be performed by a properly registered pharmacist. This app is not authorization to dispense medicines.
- The pharmacist screen shows the stored object path but does not yet expose a signed-document viewing workflow; implement that before clinical use.
- Role assignment must be performed by a trusted administrator in Supabase after credential verification. Never let users select privileged roles during signup.
- Test RLS with separate customer, pharmacist, staff and admin accounts before any real patient data is used.

## Regulatory and privacy readiness

Before accepting real prescriptions or dispensing medicines, obtain all applicable Nigerian Pharmacy Council approvals, premises registration and superintendent pharmacist oversight; verify product registration and prescription-only status; and implement Nigeria Data Protection Act obligations for health and identity data. Use synthetic test data until the system has passed security and operational review.
