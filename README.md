# RescueJah Pharmacy — Flet + Python

A separate pharmacy platform built with one Flet application. Python handles the UI and application/business logic; Supabase provides managed PostgreSQL, Auth and private Storage.

## Important scope note
This is a working foundation, not a production-authorized online pharmacy. Payment collection, prescription file upload, full role administration, inventory-safe checkout, diagnostic result release, delivery tracking, audit trails, and production RLS policies must be completed and security-tested before real customer/patient use.

## Architecture
- `main.py`: Flet application entry point
- `app/services/`: Python services for Supabase Auth, pharmacy operations and AI
- `app/ui/`: Flet screens and theme
- `schema.sql`: starter database schema
- `render.yaml`: one Render web service

No FastAPI or separate API server is used.

## Run locally
1. Install Python 3.12+.
2. Create a virtual environment.
3. Install dependencies: `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and fill in Supabase values.
5. Run: `flet run main.py`

For web mode: `python main.py`

## Supabase setup
1. Create a NEW Supabase project named `rescuejah-pharmacy`. Do not reuse the RescueJah savings database.
2. Open SQL Editor and run `schema.sql`.
3. In Authentication settings, configure email confirmation and allowed redirect URLs.
4. Create a private Storage bucket named `prescriptions` only after adding secure storage policies.
5. Copy Project URL and anon/public key into environment variables. Never place the service-role key in the client app.

## Render
Create one Web Service from this repository:
- Build: `pip install -r requirements.txt`
- Start: `python main.py` (the app binds to Render's `PORT` environment variable)
- Add variables from `.env.example`.
Use Render's secret environment variable fields. Never commit `.env`.

## Role assignment
New accounts are customers by default. Do not allow users to self-select pharmacist/admin roles. Set privileged roles only through a controlled administrative process after verifying staff credentials.

## Production checklist
- Add restrictive RLS policies for each role and test with separate customer/pharmacist/admin accounts.
- Implement private prescription upload/download using signed URLs and verified MIME/size limits.
- Implement Paystack initialization, server-side verification and signed webhook handling with idempotency. Never mark an order paid from a browser return URL alone.
- Implement atomic stock reservation and transaction-safe checkout.
- Add password recovery, account deactivation, audit logging and staff permissions.
- Add secure diagnostic result upload/release.
- Add delivery dispatch and notification integrations.
- Obtain applicable Nigerian Pharmacy Council approvals, premises registration and superintendent pharmacist oversight before dispensing medicines online.
- Apply Nigeria Data Protection Act requirements for health and identity data.
- Validate medicine registration and prescription-only status; pharmacist review is mandatory where required.
