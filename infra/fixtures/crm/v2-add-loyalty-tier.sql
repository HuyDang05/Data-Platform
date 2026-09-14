-- Deterministic F001 drift from CRM fixture v1 to v2.
-- Safe to rerun: PostgreSQL accepts IF NOT EXISTS for ADD COLUMN.
ALTER TABLE public.customer
    ADD COLUMN IF NOT EXISTS loyalty_tier text;

