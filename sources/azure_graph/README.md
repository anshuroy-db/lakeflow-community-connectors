# Azure Graph API Connector for LakeflowConnect

A production-ready LakeflowConnect implementation for ingesting data from Microsoft Azure Graph API into Databricks.

## Overview

This connector provides read-only access to Microsoft 365 organizational data through the Microsoft Graph API, enabling data ingestion into Databricks for analytics, reporting, and data governance. It implements the LakeflowConnect interface and supports multiple resource types with snapshot-based ingestion.

### Supported Resources

- **Users** - Azure AD user accounts with properties like names, emails, job titles, departments
- **Groups** - Security and Microsoft 365 groups with membership information
- **Organization** - Organization-level metadata and tenant information
- **Directory Roles** - RBAC role definitions in Azure AD
- **Devices** - Azure AD registered devices with compliance and management status
- **Applications** - Registered applications in Azure AD
- **Service Principals** - Service principal objects and OAuth scopes

## Authentication

This connector uses **Service Principal (App-Only) authentication** with OAuth 2.0, which is the recommended approach for automated data ingestion.

### Prerequisites

1. **Azure Subscription** with admin access to Azure AD
2. **Registered Application** in Azure Active Directory
3. **API Permissions** granted to the registered app
4. **Client Credentials** (tenant ID, client ID, client secret)

### Setup Instructions

#### Step 1: Register an Application

1. Go to [Azure Portal](https://portal.azure.com)
2. Navigate to **Azure Active Directory** → **App registrations**
3. Click **New registration**
4. Enter a name (e.g., `LakeflowGraphConnector`)
5. Accept default settings and click **Register**

#### Step 2: Retrieve Credentials

1. On the app's **Overview** page, copy:
   - **Application (client) ID** → `client_id`
   - **Directory (tenant) ID** → `tenant_id`

2. Go to **Certificates & secrets**
3. Under **Client secrets**, click **New client secret**
4. Enter a description and set expiration (e.g., 24 months)
5. Click **Add** and copy the secret value → `client_secret`

#### Step 3: Grant API Permissions

1. Go to **API permissions**
2. Click **Add a permission** → **Microsoft Graph**
3. Select **Application permissions**
4. Add these permissions:
   - `User.Read.All` - Read all users
   - `Group.Read.All` - Read all groups
   - `Organization.Read.All` - Read organization information
   - `Device.Read.All` - Read all devices
   - `Application.Read.All` - Read all applications
   - `Directory.Read.All` - Read directory data

5. Click **Grant admin consent for [Your Tenant]**

#### Step 4: Configure the Connector

Edit `configs/dev_config.json`:

```json
{
  "tenant_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "client_id": "xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
  "client_secret": "your-secret-value-here"
}
```

## Installation

### Option 1: Using the CLI Tool

```bash
# Generate deployable file
python tools/scripts/merge_python_source.py azure_graph

# The generated file will be available for deployment to Databricks
```

### Option 2: Direct Python Installation

```bash
# Install dependencies
pip install requests pyspark

# Copy the connector to your environment
cp sources/azure_graph/azure_graph.py /path/to/your/project/
```

## Usage

### Example: Read All Users

```python
from azure_graph import LakeflowConnect

# Initialize connector
options = {
    "tenant_id": "your-tenant-id",
    "client_id": "your-client-id",
    "client_secret": "your-client-secret"
}

connector = LakeflowConnect(options)

# List available tables
tables = connector.list_tables()
print(tables)
# Output: ['users', 'groups', 'organization', 'directory_roles', 'devices', 'applications', 'service_principals']

# Get schema for users table
schema = connector.get_table_schema("users", {})
print(schema)

# Get metadata
metadata = connector.read_table_metadata("users", {})
print(metadata)
# Output: {'primary_keys': ['id'], 'ingestion_type': 'snapshot'}

# Read users data
records_iter, next_offset = connector.read_table("users", None, {})
for record in records_iter:
    print(record)
    break  # Print first record only
```

### Example: Databricks Integration

```python
from azure_graph import LakeflowConnect
from pyspark.sql import SparkSession

spark = SparkSession.builder.appName("AzureGraphIngest").getOrCreate()

# Initialize connector
options = {
    "tenant_id": "your-tenant-id",
    "client_id": "your-client-id",
    "client_secret": "your-client-secret"
}

connector = LakeflowConnect(options)

# Get schema
schema = connector.get_table_schema("users", {})

# Read data
records_iter, next_offset = connector.read_table("users", None, {})

# Create DataFrame
records_list = list(records_iter)
df = spark.createDataFrame(records_list, schema=schema)

# Write to Delta Lake
df.write.format("delta").mode("overwrite").option("mergeSchema", "true").save("/mnt/data/users")

print(f"Loaded {df.count()} users")
```

## Schema Reference

### Users Table

| Column | Type | Description |
|--------|------|-------------|
| id | string | Unique user identifier (primary key) |
| userPrincipalName | string | User's principal name (email format) |
| displayName | string | User's display name |
| mail | string | Primary email address |
| jobTitle | string | User's job title |
| department | string | Department name |
| officeLocation | string | Physical office location |
| mobilePhone | string | Mobile phone number |
| businessPhones | array<string> | Business phone numbers |
| createdDateTime | string | ISO 8601 timestamp of account creation |
| accountEnabled | boolean | Whether account is enabled |

### Groups Table

| Column | Type | Description |
|--------|------|-------------|
| id | string | Unique group identifier (primary key) |
| displayName | string | Group display name |
| description | string | Group description |
| mail | string | Group email address |
| mailEnabled | boolean | Whether group has email enabled |
| securityEnabled | boolean | Whether group is security-enabled |
| groupTypes | array<string> | Type of group (e.g., "unified", "dynamicDistributionList") |
| createdDateTime | string | ISO 8601 timestamp of group creation |
| visibility | string | Group visibility (public, private, hidden) |

### Organization Table

| Column | Type | Description |
|--------|------|-------------|
| id | string | Organization identifier (primary key) |
| displayName | string | Organization display name |
| technicalNotificationMails | array<string> | Technical notification email addresses |
| businessPhones | array<string> | Organization business phone numbers |
| city | string | City where organization is located |
| country | string | Country/region |
| verifiedDomains | array<struct> | Verified domains for the organization |
| createdDateTime | string | ISO 8601 timestamp of organization creation |

### Devices Table

| Column | Type | Description |
|--------|------|-------------|
| id | string | Unique device identifier (primary key) |
| displayName | string | Device display name |
| deviceId | string | Azure AD device ID |
| operatingSystem | string | Device OS (Windows, iOS, macOS, Android) |
| operatingSystemVersion | string | OS version |
| isCompliant | boolean | Whether device is compliant with policies |
| isManaged | boolean | Whether device is managed |
| trustType | string | Device trust type (AzureAD, ServerAD, Workplace) |

See `azure_graph_api_doc.md` for complete schema documentation.

## Data Ingestion Patterns

### Snapshot Ingestion

All resources are ingested as **snapshots** - the entire dataset is read on each run:

```python
# First run
records_iter, next_offset = connector.read_table("users", None, {})
users_batch_1 = list(records_iter)  # Gets first 100 users

# For continuation (if needed)
if next_offset:
    records_iter, next_offset = connector.read_table("users", next_offset, {})
    users_batch_2 = list(records_iter)  # Gets next 100 users
```

### Pagination

The connector implements automatic pagination using Microsoft Graph's `@odata.nextLink`:

```python
offset = None
all_users = []

while True:
    records_iter, offset = connector.read_table("users", offset, {})
    batch = list(records_iter)
    all_users.extend(batch)
    
    if not offset:
        break  # No more pages

print(f"Total users: {len(all_users)}")
```

## Performance Considerations

### Rate Limiting

Microsoft Graph API enforces rate limits:
- **Default API**: 2,000 requests per 60 seconds
- **Mail API**: 2,000 requests per 60 seconds  
- **Drive API**: 25 requests per 1 second
- **Teams API**: 1,200 requests per 1 minute

The connector implements exponential backoff when rate-limited (HTTP 429).

### Optimization Tips

1. **Batch Size**: The connector fetches 100 records per request (Graph API limit)
2. **Selective Columns**: Use `$select` parameter to fetch only needed columns
3. **Schedule Off-Peak**: Run ingestion during low-traffic hours
4. **Token Caching**: Tokens are cached for their 1-hour lifetime (automatic)

## Testing

### Unit Tests

Run the test suite:

```bash
pytest sources/azure_graph/test/test_azure_graph_lakeflow_connect.py -v
```

Tests include:
- Authentication and token management
- Table discovery
- Schema validation
- Metadata retrieval
- Data reading and pagination

### Integration Tests

To run against live Graph API (requires valid credentials):

```bash
# First, configure dev_config.json with real credentials
pytest sources/azure_graph/test/test_azure_graph_lakeflow_connect.py::TestAzureGraphConnectorIntegration -v
```

### Manual Testing

```python
from azure_graph import LakeflowConnect

# Load config
import json
with open("configs/dev_config.json") as f:
    config = json.load(f)

# Create connector
connector = LakeflowConnect(config)

# Test each table
for table in connector.list_tables():
    print(f"\n=== Testing {table} ===")
    schema = connector.get_table_schema(table, {})
    print(f"Schema: {len(schema.fields)} fields")
    
    metadata = connector.read_table_metadata(table, {})
    print(f"Metadata: {metadata}")
    
    records_iter, _ = connector.read_table(table, None, {})
    first_record = next(records_iter, None)
    if first_record:
        print(f"Sample: {first_record}")
```

## Troubleshooting

### Authentication Errors

**Error**: `Authentication request failed`

**Solution**:
- Verify credentials in `dev_config.json`
- Ensure app registration exists in Azure AD
- Check that client secret is valid (not expired)

### Permission Errors

**Error**: `Insufficient privileges to complete the operation`

**Solution**:
- Go to Azure Portal → App registrations → API permissions
- Click "Grant admin consent for [Tenant]"
- Wait a few minutes for permissions to propagate

### Rate Limiting

**Error**: `429 Too Many Requests`

**Solution**:
- The connector automatically retries with backoff
- Check Graph API quota: https://learn.microsoft.com/en-us/graph/throttling
- Reduce ingestion frequency or implement pagination with delays

### Empty Results

**Error**: Getting empty result sets despite valid credentials

**Solution**:
- Verify the resource exists in your tenant
- Check that the app has correct permissions
- Use Graph Explorer to test: https://developer.microsoft.com/graph/graph-explorer

## Advanced Configuration

### Custom Table Options

Some methods accept `table_options` for customization:

```python
# Example: With future extensions for filtering or custom behavior
table_options = {
    "custom_param": "value"
}

schema = connector.get_table_schema("users", table_options)
metadata = connector.read_table_metadata("users", table_options)
records_iter, offset = connector.read_table("users", None, table_options)
```

### Token Refresh Strategy

The connector automatically manages OAuth 2.0 tokens:
- Tokens are cached for their lifetime (typically 1 hour)
- Automatic refresh occurs before expiration
- Failed refreshes trigger exponential backoff retry

## Limitations

1. **Read-Only**: This connector supports read operations only. Write operations are not implemented.
2. **Snapshot Ingestion**: All resources use snapshot ingestion (full read). Incremental CDC is not currently supported.
3. **API Availability**: Depends on Microsoft Graph API availability and permissions granted.
4. **Data Retention**: No historical data is maintained; only current state is available.

## Future Enhancements

Potential features for future versions:
- **Incremental Ingestion**: CDC support for users/groups using audit logs
- **Message/Event Ingestion**: Email messages and calendar events (append-only)
- **Drive Data**: SharePoint/OneDrive file inventory
- **Custom Filtering**: Per-table filter expressions via table_options
- **Batch Writes**: Test/validation support for write-back testing

## Contributing

To contribute improvements:

1. Follow the implementation guidelines in `prompts/implement_connector.md`
2. Run the test suite: `pytest -v`
3. Generate documentation: See `prompts/create_connector_documentation.md`
4. Submit a pull request with your changes

## Support & Documentation

- **API Docs**: [Microsoft Graph REST API Reference](https://learn.microsoft.com/en-us/graph/api/overview)
- **Graph Explorer**: [Interactive API Testing](https://developer.microsoft.com/graph/graph-explorer)
- **Authentication Guide**: [Microsoft Graph Authentication](https://learn.microsoft.com/en-us/graph/auth-overview)
- **Connector Docs**: See `azure_graph_api_doc.md` for detailed API documentation

## License

This connector is part of the LakeflowConnect project and follows the same license as the main repository.

## Changelog

### Version 1.0.0 (Initial Release)

- ✅ Core LakeflowConnect implementation
- ✅ Support for 7 primary resource types
- ✅ Service Principal authentication with token caching
- ✅ Automatic pagination handling
- ✅ Rate limit handling with exponential backoff
- ✅ Comprehensive schema definitions
- ✅ Unit and integration tests
- ✅ Production-ready error handling
