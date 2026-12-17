-- Sheets Elegance: run once in Supabase SQL Editor.
-- Admin passwords are stored/verified by Supabase Auth, NOT in admin_users.
create extension if not exists pgcrypto;

create table if not exists public.admin_users (
 id uuid primary key references auth.users(id) on delete cascade,
 name varchar(150) not null, email varchar(255) not null unique,
 role varchar(20) not null default 'admin' check (role in ('owner','admin')),
 is_active boolean not null default true,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);

create table if not exists public.categories (
 id uuid primary key default gen_random_uuid(), name varchar(120) not null unique,
 slug varchar(150) not null unique, is_active boolean not null default true,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);

create table if not exists public.products (
 id uuid primary key default gen_random_uuid(),
 category_id uuid not null references public.categories(id) on delete restrict,
 product_name varchar(200) not null, slug varchar(220) not null unique,
 short_description varchar(500), full_description text, material varchar(150),
 care_instructions text, base_price numeric(12,2) not null check (base_price >= 0),
 sale_price numeric(12,2) check (sale_price is null or sale_price >= 0),
 attributes jsonb not null default '{}'::jsonb,
 best_seller boolean not null default false, new_arrival boolean not null default false,
 is_featured boolean not null default false,
 status varchar(20) not null default 'draft' check (status in ('draft','published','archived')),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index if not exists ix_products_category_id on public.products(category_id);

create table if not exists public.product_variants (
 id uuid primary key default gen_random_uuid(),
 product_id uuid not null references public.products(id) on delete cascade,
 variant_name varchar(120) not null, size_label varchar(80), color_name varchar(80),
 sku varchar(100) unique, price numeric(12,2), sale_price numeric(12,2),
 stock_quantity integer not null default 0 check (stock_quantity >= 0),
 low_stock_threshold integer not null default 5 check (low_stock_threshold >= 0),
 is_active boolean not null default true,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now(),
 check (price is null or price >= 0), check (sale_price is null or sale_price >= 0)
);
create index if not exists ix_product_variants_product_id on public.product_variants(product_id);

create table if not exists public.product_images (
 id uuid primary key default gen_random_uuid(),
 product_id uuid not null references public.products(id) on delete cascade,
 variant_id uuid references public.product_variants(id) on delete set null,
 r2_object_key varchar(500) not null unique, alt_text varchar(255),
 is_primary boolean not null default false, display_order integer not null default 0,
 created_at timestamptz not null default now()
);
create index if not exists ix_product_images_product_id on public.product_images(product_id);

create table if not exists public.customers (
 id uuid primary key default gen_random_uuid(), full_name varchar(150) not null,
 phone varchar(40) not null, phone_normalized varchar(40) not null unique,
 email varchar(255), total_orders integer not null default 0,
 total_spent numeric(12,2) not null default 0,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);

create table if not exists public.orders (
 id uuid primary key default gen_random_uuid(), order_number varchar(40) not null unique,
 customer_id uuid references public.customers(id) on delete set null,
 customer_name varchar(150) not null, customer_phone varchar(40) not null, customer_email varchar(255),
 delivery_address text not null, area varchar(120), city varchar(120) not null,
 province varchar(120), postal_code varchar(30), customer_note text,
 subtotal numeric(12,2) not null check (subtotal >= 0),
 discount_amount numeric(12,2) not null default 0 check (discount_amount >= 0),
 shipping_amount numeric(12,2) not null default 0 check (shipping_amount >= 0),
 total_amount numeric(12,2) not null check (total_amount >= 0),
 payment_method varchar(30) not null default 'cod' check (payment_method in ('cod','bank_transfer','other')),
 payment_status varchar(20) not null default 'pending' check (payment_status in ('pending','paid','failed','refunded')),
 order_status varchar(20) not null default 'pending' check (order_status in ('pending','confirmed','processing','shipped','delivered','cancelled')),
 courier_name varchar(120), tracking_number varchar(120),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index if not exists ix_orders_customer_id on public.orders(customer_id);

create table if not exists public.order_items (
 id uuid primary key default gen_random_uuid(),
 order_id uuid not null references public.orders(id) on delete cascade,
 product_id uuid references public.products(id) on delete set null,
 variant_id uuid references public.product_variants(id) on delete set null,
 product_name varchar(200) not null, variant_name varchar(120) not null, sku varchar(100),
 unit_price numeric(12,2) not null check (unit_price >= 0),
 quantity integer not null check (quantity > 0),
 line_total numeric(12,2) not null check (line_total >= 0),
 created_at timestamptz not null default now()
);
create index if not exists ix_order_items_order_id on public.order_items(order_id);

create table if not exists public.order_status_history (
 id uuid primary key default gen_random_uuid(),
 order_id uuid not null references public.orders(id) on delete cascade,
 old_status varchar(20), new_status varchar(20) not null, note text,
 changed_by uuid references public.admin_users(id) on delete set null,
 created_at timestamptz not null default now()
);
create index if not exists ix_order_status_history_order_id on public.order_status_history(order_id);

create table if not exists public.inventory_transactions (
 id uuid primary key default gen_random_uuid(),
 variant_id uuid not null references public.product_variants(id) on delete restrict,
 order_id uuid references public.orders(id) on delete set null,
 transaction_type varchar(30) not null check (transaction_type in ('initial_stock','order_placed','order_cancelled','restock','manual_adjustment')),
 quantity_change integer not null, quantity_before integer not null check (quantity_before >= 0),
 quantity_after integer not null check (quantity_after >= 0), reason text,
 changed_by uuid references public.admin_users(id) on delete set null,
 created_at timestamptz not null default now()
);
create index if not exists ix_inventory_transactions_variant_id on public.inventory_transactions(variant_id);

create table if not exists public.product_reviews (
 id uuid primary key default gen_random_uuid(),
 product_id uuid not null references public.products(id) on delete cascade,
 order_id uuid references public.orders(id) on delete set null,
 customer_name varchar(150) not null, rating integer not null check (rating between 1 and 5),
 title varchar(200), review_text text not null,
 is_verified_purchase boolean not null default false,
 moderation_status varchar(20) not null default 'pending' check (moderation_status in ('pending','approved','rejected')),
 created_at timestamptz not null default now()
);
create index if not exists ix_product_reviews_product_id on public.product_reviews(product_id);

create table if not exists public.contact_messages (
 id uuid primary key default gen_random_uuid(), customer_name varchar(150) not null,
 phone varchar(40), email varchar(255), subject varchar(200), message text not null,
 status varchar(20) not null default 'new' check (status in ('new','in_progress','resolved')),
 admin_notes text, created_at timestamptz not null default now()
);

insert into public.categories (name, slug) values
 ('Bed Sheets','bed-sheets'), ('Comforters','comforters'), ('Cushions','cushions'),
 ('Pillows','pillows'), ('Curtains','curtains'), ('Towels','towels'),
 ('Luxury Bedspreads','luxury-bedspreads'), ('Mattress Protectors','mattress-protectors')
on conflict (slug) do nothing;
