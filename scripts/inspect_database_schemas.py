"""Print a safe, read-only inventory of schemas in the configured operational database."""

from sqlalchemy import create_engine, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration


SYSTEM_SCHEMAS = {"information_schema", "pg_catalog", "pg_toast"}
APPLICATION_SCHEMAS = {"platform_core", "layer1_integration", "layer2_processing", "public"}


def main() -> None:
    settings = EnvironmentConfiguration()
    engine = create_engine(settings.operational_database_url())
    statement = text(
        """
        SELECT schemata.schema_name, COUNT(tables.table_name) AS table_count
        FROM information_schema.schemata AS schemata
        LEFT JOIN information_schema.tables AS tables
          ON tables.table_schema = schemata.schema_name
         AND tables.table_type = 'BASE TABLE'
        GROUP BY schemata.schema_name
        ORDER BY schemata.schema_name
        """
    )
    with engine.connect() as connection:
        rows = connection.execute(statement).all()
    engine.dispose()

    for schema_name, table_count in rows:
        if schema_name in SYSTEM_SCHEMAS or schema_name.startswith("pg_"):
            owner = "postgresql-system"
        elif schema_name in APPLICATION_SCHEMAS:
            owner = "data-platform"
        else:
            owner = "supabase-or-extension"
        print(f"{schema_name}\t{table_count}\t{owner}")


if __name__ == "__main__":
    main()

