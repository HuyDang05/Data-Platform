"""Print secret-free L1-M03 migration facts for checkpoint evidence."""

from sqlalchemy import create_engine, text

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration


def main() -> None:
    engine = create_engine(EnvironmentConfiguration().operational_database_url())
    with engine.connect() as connection:
        head = connection.execute(
            text("SELECT version_num FROM layer1_integration.alembic_version_layer1")
        ).scalar_one_or_none()
        m03_tables = tuple(
            connection.execute(
                text(
                    "SELECT tablename FROM pg_catalog.pg_tables "
                    "WHERE schemaname = 'layer1_integration' "
                    "AND tablename LIKE 'm03_%' ORDER BY tablename"
                )
            ).scalars()
        )
        m01_count = connection.execute(
            text(
                "SELECT count(*) FROM pg_catalog.pg_tables "
                "WHERE schemaname = 'layer1_integration' AND tablename LIKE 'm01_%'"
            )
        ).scalar_one()
    engine.dispose()
    print(f"head={head}")
    print(f"m01_count={m01_count}")
    print(f"m03_count={len(m03_tables)}")
    print(",".join(m03_tables))


if __name__ == "__main__":
    main()
