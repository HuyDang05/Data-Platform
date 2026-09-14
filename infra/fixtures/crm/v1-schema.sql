-- Synthetic CRM fixture v1. Safe to rerun: it owns only these public objects.
DROP VIEW IF EXISTS public.customer_order_summary;
DROP TABLE IF EXISTS public.order_item;
DROP TABLE IF EXISTS public.orders;
DROP TABLE IF EXISTS public.product;
DROP TABLE IF EXISTS public.customer;
DROP TABLE IF EXISTS public.audit_log;

CREATE TABLE public.customer (
    id bigint PRIMARY KEY,
    name text NOT NULL,
    email text,
    profile jsonb,
    created_at timestamp with time zone NOT NULL DEFAULT now()
);
COMMENT ON TABLE public.customer IS 'Synthetic CRM customers';
COMMENT ON COLUMN public.customer.email IS 'Synthetic contact address';

CREATE TABLE public.product (
    id uuid PRIMARY KEY,
    sku text NOT NULL UNIQUE,
    price numeric(12, 2) NOT NULL,
    active boolean NOT NULL DEFAULT true
);

CREATE TABLE public.audit_log (
    id bigint PRIMARY KEY,
    event jsonb NOT NULL
);

CREATE TABLE public.orders (
    id bigint NOT NULL,
    tenant_code text NOT NULL,
    customer_id bigint NOT NULL REFERENCES public.customer(id),
    audit_id bigint REFERENCES public.audit_log(id),
    ordered_at timestamp with time zone NOT NULL DEFAULT now(),
    PRIMARY KEY (id, tenant_code)
);

CREATE TABLE public.order_item (
    order_id bigint NOT NULL,
    tenant_code text NOT NULL,
    line_number integer NOT NULL,
    product_id uuid NOT NULL REFERENCES public.product(id),
    quantity integer NOT NULL,
    unit_price numeric(12, 2) NOT NULL,
    PRIMARY KEY (order_id, tenant_code, line_number),
    FOREIGN KEY (order_id, tenant_code) REFERENCES public.orders(id, tenant_code)
);

CREATE VIEW public.customer_order_summary AS
SELECT
    customer_id,
    count(*) AS order_count,
    sum(0::numeric) AS total_value
FROM public.orders
GROUP BY customer_id;

COMMENT ON VIEW public.customer_order_summary IS 'Synthetic aggregate without a primary key';

DO $$
DECLARE
    credential_verifier text;
BEGIN
    SELECT rolpassword
    INTO credential_verifier
    FROM pg_authid
    WHERE rolname = current_user;

    IF credential_verifier IS NULL THEN
        RAISE EXCEPTION 'CRM fixture owner has no reusable credential verifier';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crm_metadata_reader') THEN
        CREATE ROLE crm_metadata_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    EXECUTE format(
        'ALTER ROLE crm_metadata_reader WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
        'NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD %L',
        credential_verifier
    );
END
$$;

REVOKE ALL ON SCHEMA public FROM crm_metadata_reader;
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM crm_metadata_reader;
GRANT USAGE ON SCHEMA public TO crm_metadata_reader;
GRANT SELECT ON public.customer, public.product, public.orders, public.order_item,
    public.audit_log, public.customer_order_summary TO crm_metadata_reader;
