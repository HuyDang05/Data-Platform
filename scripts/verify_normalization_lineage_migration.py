"""Read-only verification for the normalization lineage corrective migration."""

from sqlalchemy import create_engine, text

from data_platform.foundation.infrastructure.configuration.settings import (
    EnvironmentConfiguration,
)


def main() -> None:
    settings = EnvironmentConfiguration()
    engine = create_engine(settings.operational_database_url())
    with engine.connect() as connection:
        observation_count = connection.execute(
            text(
                "select count(1) "
                "from layer2_processing.m04_validation_observations"
            )
        ).scalar_one()
        lineage_columns = connection.execute(
            text(
                "select column_name, is_nullable from information_schema.columns "
                "where table_schema = 'layer2_processing' "
                "and table_name = 'm04_validation_observations' "
                "and column_name in ('run_id', 'source_id', 'asset_id', 'severity') "
                "order by column_name"
            )
        ).all()
        lineage_index_count = connection.execute(
            text(
                "select count(1) from pg_indexes "
                "where schemaname = 'layer2_processing' "
                "and tablename = 'm04_validation_observations' "
                "and indexname in ("
                "'ix_m04_validation_observations_run_id', "
                "'ix_m04_validation_observations_source_id', "
                "'ix_m04_validation_observations_asset_id', "
                "'ix_m04_validation_observations_severity')"
            )
        ).scalar_one()
    engine.dispose()
    print(
        {
            "observation_count": observation_count,
            "lineage_columns": [tuple(row) for row in lineage_columns],
            "lineage_index_count": lineage_index_count,
        }
    )


if __name__ == "__main__":
    main()
