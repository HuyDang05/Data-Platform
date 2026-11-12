import json
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parents[3]


def test_problem_schema_and_openapi_are_machine_readable() -> None:
    contracts = ROOT / "specs/004-l5-m01-management-gateway/contracts"
    schema = json.loads((contracts / "management-problem-v1.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    document = yaml.safe_load((contracts / "openapi-management-gateway-v1.yaml").read_text())
    assert document["openapi"] == "3.1.0"
    assert len(document["paths"]) >= 10


def test_frontend_reads_have_typed_response_contracts() -> None:
    document = yaml.safe_load(
        (
            ROOT
            / "specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml"
        ).read_text()
    )
    paths = document["paths"]
    expected = {
        "/api/management/v1/dashboard": "DashboardSummary",
        "/api/management/v1/connectors": "ConnectorPage",
        "/api/management/v1/connectors/{connector_key}": "ConnectorDefinition",
    }
    for path, schema_name in expected.items():
        response = paths[path]["get"]["responses"]["200"]["content"]["application/json"]
        assert response["schema"]["$ref"] == f"#/components/schemas/{schema_name}"

    detail_parameters = paths["/api/management/v1/connectors/{connector_key}"]["get"]["parameters"]
    assert detail_parameters == [
        {
            "name": "connector_key",
            "in": "path",
            "required": True,
            "schema": {"type": "string"},
        }
    ]


def test_source_create_is_a_secret_safe_discriminated_union() -> None:
    document = yaml.safe_load(
        (
            ROOT
            / "specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml"
        ).read_text()
    )
    schemas = document["components"]["schemas"]
    request = schemas["SourceCreateRequest"]
    assert request["discriminator"]["propertyName"] == "connector_key"
    assert set(request["discriminator"]["mapping"]) == {"mongodb", "google-drive"}
    assert request["oneOf"] == [
        {"$ref": "#/components/schemas/MongoDBSourceCreateRequest"},
        {"$ref": "#/components/schemas/GoogleDriveSourceCreateRequest"},
    ]
    drive = schemas["GoogleDriveSourceCreateRequest"]
    assert "business_owner_id" in drive["required"]
    assert drive["properties"]["connector_key"] == {"type": "string", "const": "google-drive"}
    assert drive["properties"]["endpoint"]["$ref"].endswith("GoogleDriveEndpointInput")
    assert drive["properties"]["scope"]["$ref"].endswith("GoogleDriveScopeInput")
    assert schemas["GoogleServiceAccountCredentialInput"]["properties"]["service_account_json"][
        "writeOnly"
    ]
    assert "credential" not in schemas["Source"]["properties"]
    assert schemas["Source"]["properties"]["credential_receipt"] == {
        "$ref": "#/components/schemas/CredentialReceipt"
    }
    assert set(schemas["CredentialReceipt"]["properties"]) == {
        "reference_id",
        "credential_type",
        "masked_identifier",
        "created_at",
    }
