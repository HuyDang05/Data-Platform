"""Repeatable business-shaped data used by the local management-console demo."""

from __future__ import annotations

from sqlalchemy import Engine, text

_DDL = (
    """
    CREATE TABLE IF NOT EXISTS public.demo_customers (
        customer_id UUID PRIMARY KEY,
        full_name VARCHAR(120) NOT NULL,
        email VARCHAR(255) NOT NULL UNIQUE,
        created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS public.demo_orders (
        order_id UUID PRIMARY KEY,
        customer_id UUID NOT NULL
            REFERENCES public.demo_customers(customer_id) ON DELETE RESTRICT,
        order_status VARCHAR(30) NOT NULL,
        ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS public.demo_order_items (
        order_item_id UUID PRIMARY KEY,
        order_id UUID NOT NULL
            REFERENCES public.demo_orders(order_id) ON DELETE CASCADE,
        product_name VARCHAR(160) NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0)
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_demo_orders_customer_id
        ON public.demo_orders(customer_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_demo_order_items_order_id
        ON public.demo_order_items(order_id)
    """,
)

_SEED_DML = (
    """
    INSERT INTO public.demo_customers (customer_id, full_name, email)
    VALUES
        ('10000000-0000-4000-8000-000000000001', 'Nguyen Minh Anh', 'minhanh@example.com'),
        ('10000000-0000-4000-8000-000000000002', 'Tran Hoang Nam', 'hoangnam@example.com'),
        ('10000000-0000-4000-8000-000000000003', 'Le Thu Ha', 'thuha@example.com')
    ON CONFLICT (customer_id) DO NOTHING
    """,
    """
    INSERT INTO public.demo_orders (order_id, customer_id, order_status)
    VALUES
        ('20000000-0000-4000-8000-000000000001',
         '10000000-0000-4000-8000-000000000001', 'COMPLETED'),
        ('20000000-0000-4000-8000-000000000002',
         '10000000-0000-4000-8000-000000000002', 'PROCESSING'),
        ('20000000-0000-4000-8000-000000000003',
         '10000000-0000-4000-8000-000000000003', 'NEW')
    ON CONFLICT (order_id) DO NOTHING
    """,
    """
    INSERT INTO public.demo_order_items (order_item_id, order_id, product_name, quantity)
    VALUES
        ('30000000-0000-4000-8000-000000000001',
         '20000000-0000-4000-8000-000000000001', 'Enterprise Analytics License', 1),
        ('30000000-0000-4000-8000-000000000002',
         '20000000-0000-4000-8000-000000000001', 'Data Connector Package', 2),
        ('30000000-0000-4000-8000-000000000003',
         '20000000-0000-4000-8000-000000000002', 'Operations Dashboard', 1),
        ('30000000-0000-4000-8000-000000000004',
         '20000000-0000-4000-8000-000000000003', 'Metadata Catalog Module', 1)
    ON CONFLICT (order_item_id) DO NOTHING
    """,
)

_COUNT_QUERIES = {
    "demo_customers": "SELECT count(*) FROM public.demo_customers",
    "demo_orders": "SELECT count(*) FROM public.demo_orders",
    "demo_order_items": "SELECT count(*) FROM public.demo_order_items",
}


def prepare_demo_business_data(engine: Engine) -> dict[str, int]:
    """Create and seed three small related tables without duplicating rows."""
    with engine.begin() as connection:
        for statement in (*_DDL, *_SEED_DML):
            connection.execute(text(statement))
        counts = {
            table: int(connection.execute(text(query)).scalar_one())
            for table, query in _COUNT_QUERIES.items()
        }
    return counts
