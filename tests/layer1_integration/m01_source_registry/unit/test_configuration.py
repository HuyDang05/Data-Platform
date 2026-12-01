import pytest

from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    CredentialBinding,
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import (
    GoogleDriveEndpoint,
    McpServerEndpoint,
    MongoDBEndpoint,
    PostgreSQLEndpoint,
    RestOpenApiEndpoint,
    S3Endpoint,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    CredentialType,
    SourceType,
    TlsMode,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.policies import (
    validate_configuration,
)
from data_platform.layer1_integration.m01_source_registry.domain.scopes import (
    GoogleDriveScope,
    McpServerScope,
    MongoDBScope,
    PostgreSQLScope,
    RestOpenApiScope,
    S3Scope,
)

from .helpers import uuid7


@pytest.mark.parametrize(
    ("source_type", "endpoint", "scope", "credential"),
    [
        (
            SourceType.POSTGRESQL,
            PostgreSQLEndpoint("db", 5432, "crm", TlsMode.VERIFY_FULL),
            PostgreSQLScope(("public",)),
            CredentialType.USERNAME_PASSWORD,
        ),
        (
            SourceType.MONGODB,
            MongoDBEndpoint("catalog", TlsMode.VERIFY_FULL, srv_host="mongo.example"),
            MongoDBScope("catalog"),
            CredentialType.X509_CLIENT_CERT,
        ),
        (
            SourceType.S3_COMPATIBLE,
            S3Endpoint("https://s3.example", "ap-southeast-1", "landing", "PATH"),
            S3Scope("landing"),
            CredentialType.ACCESS_KEY_SECRET,
        ),
        (
            SourceType.GOOGLE_DRIVE,
            GoogleDriveEndpoint(shared_drive_id="drive-1"),
            GoogleDriveScope(
                ("folder-1",),
                ("application/pdf",),
                True,
                recursive=True,
                include_shortcuts=False,
                max_depth=20,
            ),
            CredentialType.SERVICE_ACCOUNT,
        ),
        (
            SourceType.REST_OPENAPI,
            RestOpenApiEndpoint("https://api.example", openapi_url="https://api.example/openapi"),
            RestOpenApiScope(("GET",), ("listCustomers",)),
            CredentialType.BEARER_TOKEN,
        ),
        (
            SourceType.MCP_SERVER,
            McpServerEndpoint("https://mcp.example"),
            McpServerScope(("urn:data:*",), ("search",), ()),
            CredentialType.OAUTH2,
        ),
    ],
)
def test_all_six_configurations_validate(
    source_type: SourceType,
    endpoint: object,
    scope: object,
    credential: CredentialType,
) -> None:
    config = SourceConfiguration(
        source_type,
        endpoint,  # type: ignore[arg-type]
        scope,  # type: ignore[arg-type]
        CredentialBinding(uuid7(9), credential, "rev-1"),
    )
    validate_configuration(config)


def test_incompatible_credential_is_rejected() -> None:
    with pytest.raises(SourceRegistryError, match="incompatible"):
        SourceConfiguration(
            SourceType.S3_COMPATIBLE,
            S3Endpoint("https://s3.example", "region", "bucket", "PATH"),
            S3Scope("bucket"),
            CredentialBinding(uuid7(9), CredentialType.HTTP_BASIC, "rev-1"),
        )


def test_cross_type_scope_is_rejected() -> None:
    config = SourceConfiguration(
        SourceType.POSTGRESQL,
        PostgreSQLEndpoint("db", 5432, "crm", TlsMode.VERIFY_FULL),
        MongoDBScope("crm"),
        CredentialBinding(uuid7(9), CredentialType.USERNAME_PASSWORD, "rev-1"),
    )
    with pytest.raises(SourceRegistryError, match="match source type"):
        validate_configuration(config)
