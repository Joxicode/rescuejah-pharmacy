create extension if not exists pgcrypto;

create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default '',
  phone text,
  role text not null default 'customer' check (role in ('customer','pharmacist','staff','admin')),
  created_at timestamptz not null default now()
);

create table if not exists public.categories (
  id uuid primary key default gen_random_uuid(),
  name text not null unique,
  created_at timestamptz not null default now()
);

create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  category_id uuid references public.categories(id),
  name text not null,
  description text,
  sku text unique,
  price numeric(12,2) not null check (price >= 0),
  stock_quantity integer not null default 0 check (stock_quantity >= 0),
  requires_prescription boolean not null default false,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid not null references public.profiles(id),
  total_amount numeric(12,2) not null default 0,
  delivery_address text not null,
  notes text,
  status text not null default 'pending',
  payment_status text not null default 'unpaid',
  payment_reference text unique,
  created_at timestamptz not null default now()
);

create table if not exists public.order_items (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  product_id uuid not null references public.products(id),
  quantity integer not null check (quantity > 0),
  unit_price numeric(12,2) not null
);

create table if not exists public.prescriptions (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid not null references public.profiles(id),
  private_object_path text not null,
  review_status text not null default 'pending',
  reviewed_by uuid references public.profiles(id),
  review_notes text,
  created_at timestamptz not null default now()
);

create table if not exists public.diagnostic_services (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  description text,
  price numeric(12,2) not null default 0,
  provider_type text not null default 'partner',
  is_active boolean not null default true
);

create table if not exists public.diagnostic_bookings (
  id uuid primary key default gen_random_uuid(),
  customer_id uuid not null references public.profiles(id),
  service_id uuid not null references public.diagnostic_services(id),
  preferred_date date not null,
  location text not null,
  notes text,
  status text not null default 'requested',
  created_at timestamptz not null default now()
);

-- Enable RLS. Add restrictive policies before using any table with real data.
alter table public.profiles enable row level security;
alter table public.categories enable row level security;
alter table public.products enable row level security;
alter table public.orders enable row level security;
alter table public.order_items enable row level security;
alter table public.prescriptions enable row level security;
alter table public.diagnostic_services enable row level security;
alter table public.diagnostic_bookings enable row level security;

-- Starter customer policies. Admin/pharmacist policies must be added and tested
-- before enabling staff workflows. Never expose prescription files publicly.
create policy "profiles_select_own" on public.profiles for select to authenticated using (auth.uid() = id);
create policy "profiles_insert_own" on public.profiles for insert to authenticated with check (auth.uid() = id);
create policy "profiles_update_own" on public.profiles for update to authenticated using (auth.uid() = id);
create policy "products_read_active" on public.products for select to authenticated using (is_active = true);
create policy "categories_read" on public.categories for select to authenticated using (true);
create policy "diagnostics_read_active" on public.diagnostic_services for select to authenticated using (is_active = true);
create policy "orders_read_own" on public.orders for select to authenticated using (auth.uid() = customer_id);
create policy "orders_insert_own" on public.orders for insert to authenticated with check (auth.uid() = customer_id);
create policy "order_items_read_own" on public.order_items for select to authenticated using (
  exists (select 1 from public.orders o where o.id = order_id and o.customer_id = auth.uid())
);
create policy "prescriptions_read_own" on public.prescriptions for select to authenticated using (auth.uid() = customer_id);
create policy "prescriptions_insert_own" on public.prescriptions for insert to authenticated with check (auth.uid() = customer_id);
create policy "diagnostic_bookings_read_own" on public.diagnostic_bookings for select to authenticated using (auth.uid() = customer_id);
create policy "diagnostic_bookings_insert_own" on public.diagnostic_bookings for insert to authenticated with check (auth.uid() = customer_id);

-- Explicit Data API grants; RLS policies above still restrict row access.
grant usage on schema public to anon, authenticated;
grant select on public.categories, public.diagnostic_services to anon, authenticated;
grant select, insert, update on public.profiles to authenticated;
grant select on public.products to authenticated;
grant select, insert on public.orders to authenticated;
grant select, insert on public.order_items to authenticated;
grant select, insert on public.prescriptions to authenticated;
grant select, insert on public.diagnostic_bookings to authenticated;
