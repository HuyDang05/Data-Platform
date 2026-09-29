-- F009 gold public.customer overlay (10 rows). Synthetic only. Safe to rerun.
-- Covers NFC, whitespace, optional value states, one required-name quarantine.
-- Does not grant extra privileges and does not touch public.audit_log.

INSERT INTO public.customer (id, name, email, profile, created_at)
VALUES
    (
        1,
        'Clean Customer',
        'clean@example.com',
        '{"phone": "+84901234567", "birth_date": "1990-01-15"}'::jsonb,
        TIMESTAMPTZ '2020-01-15 08:00:00+00'
    ),
    (
        2,
        '  Nguyễn  Văn   A  ',
        'nguyen.a@example.com',
        '{"phone": "+84901112222", "birth_date": "1988-05-01"}'::jsonb,
        TIMESTAMPTZ '2020-02-01 08:00:00+00'
    ),
    (
        3,
        U&'Caf\0065\0301 Dupont',
        'cafe@example.com',
        '{"phone": "+84903334444"}'::jsonb,
        TIMESTAMPTZ '2020-03-01 08:00:00+00'
    ),
    (
        4,
        'Email Casing',
        '  User@EXAMPLE.COM  ',
        '{"phone": "+84905556666"}'::jsonb,
        TIMESTAMPTZ '2020-04-01 08:00:00+00'
    ),
    (
        5,
        'Null Email',
        NULL,
        '{"phone": "+84907778888"}'::jsonb,
        TIMESTAMPTZ '2020-05-01 08:00:00+00'
    ),
    (
        6,
        'Phone Formatted',
        'phone.ok@example.com',
        '{"phone": "090-123-4567", "birth_date": "1992-12-31"}'::jsonb,
        TIMESTAMPTZ '2020-06-01 08:00:00+00'
    ),
    (
        7,
        'Phone Unknown',
        'phone.bad@example.com',
        '{"phone": "00-11-22"}'::jsonb,
        TIMESTAMPTZ '2020-07-01 08:00:00+00'
    ),
    (
        8,
        'Invalid Email',
        'not-an-email',
        '{"phone": "+84909990000"}'::jsonb,
        TIMESTAMPTZ '2020-08-01 08:00:00+00'
    ),
    (
        9,
        '   ',
        'blank.name@example.com',
        '{"phone": "+84901230000"}'::jsonb,
        TIMESTAMPTZ '2020-09-01 08:00:00+00'
    ),
    (
        10,
        'Invalid Birth Date',
        'birth@example.com',
        '{"phone": "+84901239999", "birth_date": "32-13-99"}'::jsonb,
        TIMESTAMPTZ '2020-10-01 08:00:00+00'
    )
ON CONFLICT (id) DO UPDATE
SET
    name = EXCLUDED.name,
    email = EXCLUDED.email,
    profile = EXCLUDED.profile,
    created_at = EXCLUDED.created_at;
