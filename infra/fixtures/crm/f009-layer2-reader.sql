-- F009 additive least-privilege reader. Does not replace crm_metadata_reader.
-- Safe to rerun. Password is copied from the CRM fixture owner for local demo only;
-- production-like wiring uses DATA_PLATFORM_LAYER2_SOURCE_PASSWORD_FILE.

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

    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'layer2_customer_reader') THEN
        CREATE ROLE layer2_customer_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
            NOINHERIT NOREPLICATION NOBYPASSRLS;
    END IF;

    EXECUTE format(
        'ALTER ROLE layer2_customer_reader WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE '
        'NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD %L',
        credential_verifier
    );
END
$$;

REVOKE ALL ON SCHEMA public FROM layer2_customer_reader;
REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM layer2_customer_reader;
GRANT USAGE ON SCHEMA public TO layer2_customer_reader;
GRANT SELECT ON public.customer TO layer2_customer_reader;
