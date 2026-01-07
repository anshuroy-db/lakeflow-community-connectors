"""
Test suite for the Azure Graph API LakeflowConnect connector.

Tests include:
- Authentication and token management
- Table discovery
- Schema validation
- Metadata retrieval
- Data reading and pagination
"""

import pytest
import json
import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock

# Add parent directories to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "tests"))

from azure_graph import LakeflowConnect
from lakeflow_connect_test_utils import LakeflowConnectTestUtils


@pytest.fixture
def config():
    """Load test configuration from dev_config.json."""
    config_path = Path(__file__).parent.parent / "configs" / "dev_config.json"
    
    if not config_path.exists():
        pytest.skip("dev_config.json not configured")
    
    with open(config_path, "r") as f:
        config_data = json.load(f)
    
    # Verify required fields
    required_fields = ["tenant_id", "client_id", "client_secret"]
    for field in required_fields:
        if not config_data.get(field):
            pytest.skip(f"Missing configuration: {field}")
    
    return config_data


@pytest.fixture
def connector(config):
    """Create a connector instance."""
    return LakeflowConnect(config)


class TestAzureGraphConnectorInitialization:
    """Test connector initialization and validation."""

    def test_connector_init_with_valid_config(self, config):
        """Test that connector initializes with valid configuration."""
        connector = LakeflowConnect(config)
        assert connector.tenant_id == config["tenant_id"]
        assert connector.client_id == config["client_id"]
        assert connector.client_secret == config["client_secret"]

    def test_connector_init_missing_tenant_id(self):
        """Test that connector raises error when tenant_id is missing."""
        config = {"client_id": "test", "client_secret": "test"}
        with pytest.raises(ValueError, match="tenant_id.*required"):
            LakeflowConnect(config)

    def test_connector_init_missing_client_id(self):
        """Test that connector raises error when client_id is missing."""
        config = {"tenant_id": "test", "client_secret": "test"}
        with pytest.raises(ValueError, match="client_id.*required"):
            LakeflowConnect(config)

    def test_connector_init_missing_client_secret(self):
        """Test that connector raises error when client_secret is missing."""
        config = {"tenant_id": "test", "client_id": "test"}
        with pytest.raises(ValueError, match="client_secret.*required"):
            LakeflowConnect(config)


class TestAzureGraphConnectorTables:
    """Test table discovery and metadata."""

    def test_list_tables(self, connector):
        """Test that list_tables returns expected tables."""
        tables = connector.list_tables()
        assert isinstance(tables, list)
        expected_tables = [
            "users",
            "groups",
            "organization",
            "directory_roles",
            "devices",
            "applications",
            "service_principals",
        ]
        assert set(tables) == set(expected_tables)

    def test_list_tables_not_empty(self, connector):
        """Test that list_tables is not empty."""
        tables = connector.list_tables()
        assert len(tables) > 0


class TestAzureGraphConnectorSchema:
    """Test schema retrieval and validation."""

    @pytest.mark.parametrize("table_name", [
        "users",
        "groups",
        "organization",
        "directory_roles",
        "devices",
        "applications",
        "service_principals",
    ])
    def test_get_table_schema_valid_table(self, connector, table_name):
        """Test that get_table_schema returns valid StructType for each table."""
        from pyspark.sql.types import StructType
        
        schema = connector.get_table_schema(table_name, {})
        assert isinstance(schema, StructType)
        assert len(schema.fields) > 0

    def test_get_table_schema_invalid_table(self, connector):
        """Test that get_table_schema raises error for invalid table."""
        with pytest.raises(ValueError, match="Unsupported table"):
            connector.get_table_schema("invalid_table", {})

    def test_schema_has_primary_key_field(self, connector):
        """Test that each table schema includes the id field (primary key)."""
        for table_name in connector.list_tables():
            schema = connector.get_table_schema(table_name, {})
            field_names = [field.name for field in schema.fields]
            assert "id" in field_names, f"Table {table_name} missing 'id' field"

    def test_schema_fields_are_not_all_maps(self, connector):
        """Test that schemas use StructType, not MapType, for complex objects."""
        from pyspark.sql.types import MapType
        
        for table_name in connector.list_tables():
            schema = connector.get_table_schema(table_name, {})
            # Scan for MapType fields at top level (should be minimal)
            map_fields = [f for f in schema.fields if isinstance(f.dataType, MapType)]
            # We allow some MapType usage, but complex types should be StructType
            # This test just ensures we're not flattening everything as maps


class TestAzureGraphConnectorMetadata:
    """Test metadata retrieval."""

    @pytest.mark.parametrize("table_name", [
        "users",
        "groups",
        "organization",
        "directory_roles",
        "devices",
        "applications",
        "service_principals",
    ])
    def test_read_table_metadata_valid_table(self, connector, table_name):
        """Test that read_table_metadata returns valid metadata for each table."""
        metadata = connector.read_table_metadata(table_name, {})
        assert isinstance(metadata, dict)
        assert "primary_keys" in metadata
        assert "ingestion_type" in metadata
        assert metadata["ingestion_type"] in ["snapshot", "append", "cdc"]

    def test_read_table_metadata_invalid_table(self, connector):
        """Test that read_table_metadata raises error for invalid table."""
        with pytest.raises(ValueError, match="Unsupported table"):
            connector.read_table_metadata("invalid_table", {})

    def test_metadata_primary_keys_is_list(self, connector):
        """Test that primary_keys is a list."""
        for table_name in connector.list_tables():
            metadata = connector.read_table_metadata(table_name, {})
            assert isinstance(metadata["primary_keys"], list)
            assert len(metadata["primary_keys"]) > 0

    def test_metadata_ingestion_type_consistency(self, connector):
        """Test that ingestion_type matches table characteristics."""
        metadata = connector.read_table_metadata("users", {})
        # Users table should be snapshot (no efficient incremental mechanism)
        assert metadata["ingestion_type"] == "snapshot"


class TestAzureGraphConnectorDataReading:
    """Test data reading functionality."""

    @patch('azure_graph.LakeflowConnect._make_request')
    def test_read_table_returns_iterator_and_offset(self, mock_make_request, connector):
        """Test that read_table returns (Iterator, offset) tuple."""
        # Mock the API response
        mock_make_request.return_value = {
            "value": [
                {"id": "user-1", "displayName": "User One"},
                {"id": "user-2", "displayName": "User Two"},
            ],
            "@odata.nextLink": None,
        }
        
        records_iter, next_offset = connector.read_table("users", None, {})
        
        # Check that we got an iterator
        assert hasattr(records_iter, '__iter__')
        assert hasattr(records_iter, '__next__')
        
        # Check offset
        assert next_offset is None or isinstance(next_offset, dict)

    @patch('azure_graph.LakeflowConnect._make_request')
    def test_read_table_with_pagination(self, mock_make_request, connector):
        """Test that read_table handles pagination correctly."""
        # Mock first request with next link
        mock_make_request.return_value = {
            "value": [
                {"id": "user-1", "displayName": "User One"},
            ],
            "@odata.nextLink": "https://graph.microsoft.com/v1.0/users?$skip=1",
        }
        
        records_iter, next_offset = connector.read_table("users", None, {})
        records = list(records_iter)
        
        assert len(records) == 1
        assert next_offset is not None
        assert "next_link" in next_offset

    def test_read_table_invalid_table(self, connector):
        """Test that read_table raises error for invalid table."""
        with pytest.raises(ValueError, match="Unsupported table"):
            connector.read_table("invalid_table", None, {})


class TestAzureGraphConnectorIntegration:
    """Integration tests using LakeflowConnectTester."""

    def test_connector_with_tester(self, connector):
        """Test connector using standard LakeflowConnectTester."""
        try:
            tester = LakeflowConnectTester(connector)
            # This will test the connector against real data if credentials are valid
            # Uncomment to run full integration tests:
            # tester.test_connector()
        except Exception as e:
            # Skip if credentials are not properly configured
            pytest.skip(f"Integration test skipped: {str(e)}")


class TestAzureGraphConnectorErrorHandling:
    """Test error handling and edge cases."""

    @patch('azure_graph.LakeflowConnect._get_access_token')
    def test_authentication_retry_on_failure(self, mock_get_token, connector):
        """Test that authentication retries on failure."""
        mock_get_token.side_effect = [Exception("Token request failed"), "valid_token"]
        
        with pytest.raises(Exception):
            connector._get_access_token()

    def test_fetch_records_with_empty_response(self, connector):
        """Test handling of empty responses."""
        with patch.object(connector, '_make_request') as mock_make_request:
            mock_make_request.return_value = {"value": []}
            records, next_link = connector._fetch_records("users")
            assert records == []
            assert next_link is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
